"""Ejecutar los maestros en una copia temporal, sin red ni cambios en los CSV originales."""

import argparse
import csv
import os
from hashlib import sha256
from itertools import islice
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import pandas as pd

from comparar import comparar as comparar_archivo


RAIZ = Path(__file__).resolve().parents[1]
PARES = ["uuid_trabajador", "uuid_empresa"]
CABECERA = (
    "FECHA_PROCESAMIENTO;UUID_TRABAJADOR;UUID_EMPRESA;MES;SEXO;RANGO_EDAD;"
    "NIVEL_EDUCATIVO;TIPO_CONTRATO;REGIMEN_LABORAL;REGIMEN_SALUD;REGIMEN_PENSION;"
    "GRUPO_OCUPACION;SECTOR_ECONOMICO;TAMAÑO_EMPRESA;DEPARTAMENTO;REMUNERACION\n"
).encode()


def leer_especificacion(nombre):
    with (RAIZ / "spec" / nombre).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def puestos_ficticios(mes):
    # Dos códigos textuales distintos, empates, claves vacías y un par repetido.
    puestos = [
        ("01", "2", "100,25"), ("01", "10", "100.25"), ("1", "3", "0"),
        ("03", "2", ""), ("03", "4", "120"), ("04", "3", "NA"),
        ("05", "2", "200"), ("05", "2", "300"), ("06", "", "45"), ("", "1", "12"),
    ]
    if mes % 100 == 2:
        puestos += [("07", "7", "125"), ("08", "7", "125"), ("08", "8", "10")]
    else:
        puestos += [("07", "8", "250"), ("08", "8", "250")]
    return [
        f"20260722;{p};{e};{mes};F;25;TÉCNICO;FIJO;GENERAL;S;A;B;COMERCIO;1-10;LIMA;{r}\n".encode()
        for p, e, r in puestos
    ]


def muestra(mes, originales, limite, casos):
    if originales is None:
        filas = puestos_ficticios(mes)
        # Ejercitar una fila corta y otra con columnas adicionales.
        defectos = []
        if mes % 100 == 3:
            defectos = [(b"20260722;09;otro;dato;extra\n", 2),
                        (filas[0].replace(b";01;", b";11;").rstrip() + b";x;y;z\n", 15)]
        return CABECERA, filas, defectos

    with (originales / f"{mes}.csv").open("rb") as f:
        cabecera = f.readline()
        filas = list(islice(f, limite))
        defectos = []
        for caso in casos:
            if int(caso["mes"]) != mes:
                continue
            f.seek(int(caso["primer_byte"]))
            linea = f.readline()
            assert sha256(linea).hexdigest() == caso["sha256_linea"]
            defectos.append((linea, int(caso["campos_conservados"])))
        return cabecera, filas, defectos


def crear_prueba(raiz, anio, originales, limite):
    """El inventario temporal contiene únicamente archivos locales de prueba."""
    shutil.copytree(RAIZ / "code", raiz / "code", ignore=shutil.ignore_patterns("__pycache__"))
    (raiz / "spec").mkdir()
    (raiz / "work").mkdir()
    crudos = raiz / "data" / "raw"
    crudos.mkdir(parents=True)
    casos = leer_especificacion("incidencias.csv")
    fuentes, controles, incidencias = [], [], []
    for m in range(1, 13):
        mes = 100 * anio + m
        cabecera, filas, defectos = muestra(mes, originales, limite, casos)
        pagos = sum(f.split(b";")[-1].strip() not in (b"", b"NA") for f in filas)
        archivo = crudos / f"{mes}.csv"
        with archivo.open("wb") as f:
            f.write(cabecera)
            f.writelines(filas)
            for n, (linea, conservar) in enumerate(defectos, start=len(filas) + 2):
                inicio = f.tell()
                f.write(linea)
                columnas = next(csv.reader([linea.decode()], delimiter=";"))
                incidencias.append([mes, n, inicio, f.tell() - 1, len(columnas),
                                    conservar, "", "", sha256(linea).hexdigest()])
        fuentes.append([mes, "", archivo.name, sha256(archivo.read_bytes()).hexdigest(), ""])
        controles.append([mes, archivo.stat().st_size, len(filas) + len(defectos), pagos,
                          len(defectos)])
    for nombre, registros in [("sources.csv", fuentes), ("controles.csv", controles),
                              ("incidencias.csv", incidencias)]:
        with (raiz / "spec" / nombre).open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(leer_especificacion(nombre)[0].keys())
            writer.writerows(registros)


def ejecutar(raiz, anio, stata):
    rango = [str(100 * anio + 1), str(100 * anio + 12)]
    subprocess.run([sys.executable, "code/python/0_master.py", *rango, "--no-download"],
                   cwd=raiz, check=True)
    if stata:
        # Forzar que el descargador use el intérprete actual. No instalar nada.
        modo = "/e" if os.name == "nt" else "-b"
        entorno = dict(os.environ, YARPUY_PYTHON=sys.executable, STATATMP=str(raiz / "work"))
        subprocess.run([stata, modo, "do", "code/stata/0_master.do", *rango, "local"],
                       cwd=raiz, env=entorno, check=True)
        bitacora = (raiz / "0_master.log").read_text(encoding="utf-8", errors="replace")
        if "PLAME_OK " + " ".join(rango) not in bitacora:
            raise RuntimeError(bitacora[-2000:])


def verificar(raiz, anio, comparar, ficticios):
    nombres = [f"puestos_{anio}{mes:02}" for mes in range(1, 13)] + [f"febrero_{anio}"]
    with (raiz / "spec/controles.csv").open(encoding="utf-8") as f:
        controles = {f"puestos_{r['mes']}": (int(r["puestos"]), int(r["salarios_validos"]))
                     for r in csv.DictReader(f)}
    for nombre in nombres:
        if comparar:
            comparar_archivo(raiz, nombre, bloque=3 if ficticios else 5000, control=controles.get(nombre))
            if not ficticios:
                continue
        mensual = nombre.startswith("puestos")
        numericas = (["mes", "fila_csv", "remuneracion", "uuid_incompleto", "uuid_repetido",
                      "elegible", "principal", "principal_incierto"] if mensual else
                     ["anio", "pago_anual", "meses_pagados", "febrero", "primero_anual",
                      "primero_febrero", "empate_anual", "empate_febrero"])
        tabla = pd.read_csv(raiz / f"output/python/{nombre}.csv", dtype="str", keep_default_na=False)
        for col in numericas:
            tabla[col] = pd.to_numeric(tabla[col])
        claves = ["mes", "fila_csv"] if mensual else ["anio", *PARES]
        assert len(tabla) and not tabla.duplicated(claves).any()
        if mensual:
            assert (len(tabla), tabla.remuneracion.count()) == controles[nombre]
        if not ficticios:
            continue
        if mensual:
            assert tabla.loc[tabla.uuid_trabajador.eq("01") & tabla.principal.eq(1),
                             "uuid_empresa"].item() == "10"
            assert tabla.principal_incierto[:10].tolist() == [0, 0, 0, 1, 1, 0, 1, 1, 1, 1]
            assert tabla.elegible[:10].tolist() == [1, 1, 1, 1, 1, 1, 0, 0, 0, 0]
            assert tabla.principal[:10].tolist() == [0, 1, 1, 0, 1, 1, 0, 1, 1, 0]
            assert tabla.remuneracion.iloc[2] == 0 and pd.isna(tabla.remuneracion.iloc[3])
            if nombre.endswith("03"):
                assert tabla.remuneracion.tail(2).isna().all()
                assert tabla.uuid_incompleto.tail(2).tolist() == [1, 0]
        else:
            seleccion = tabla.set_index("uuid_trabajador")
            assert seleccion.index.tolist() == ["01", "03", "07", "08", "08"]
            assert tabla.empate_anual.tolist() == [1, 0, 0, 0, 0]
            assert tabla.primero_anual.tolist() == [1, 1, 0, 0, 1]
            assert tabla.primero_febrero.tolist() == [1, 1, 1, 1, 0]
            assert tabla.pago_anual.tolist() == [1203, 1440, 125, 125, 2760]
    if comparar and ficticios:
        probar_desorden(raiz, anio)
    print(f"Verificados los doce meses y febrero de {anio}.", flush=True)


def probar_desorden(raiz, anio):
    """Alterar solo las copias ficticias para comprobar reordenamiento y detección de errores."""
    for nombre in (f"puestos_{anio}03", f"febrero_{anio}"):
        ruta = raiz / f"output/python/{nombre}.csv"
        original = ruta.read_bytes()
        datos = pd.read_csv(ruta, dtype="str", keep_default_na=False)
        monto = "remuneracion" if "mes" in datos else "pago_anual"
        try:
            datos.iloc[::-1].to_csv(ruta, index=False)
            n, error = comparar_archivo(raiz, nombre, bloque=3)
            assert n == len(datos) and error == 0
            cercano = datos.copy()
            cercano.loc[0, monto] = str(float(datos.loc[0, monto]) + 1e-9)
            cercano.to_csv(ruta, index=False)
            _, error = comparar_archivo(raiz, nombre, bloque=3)
            assert 0 < error <= 1e-8
            for campo, valor in [(monto, "99999"), ("uuid_trabajador", "1"), (monto, "")]:
                alterado = datos.copy()
                alterado.loc[0, campo] = valor
                alterado.to_csv(ruta, index=False)
                exigir_diferencia(raiz, nombre)
            # La clave repetida está en otro bloque.
            repetido = pd.concat([datos.iloc[:-1], datos.iloc[:1]], ignore_index=True)
            repetido.to_csv(ruta, index=False)
            exigir_diferencia(raiz, nombre)
        finally:
            ruta.write_bytes(original)


def exigir_diferencia(raiz, nombre):
    try:
        comparar_archivo(raiz, nombre, bloque=3)
    except ValueError:
        return
    raise AssertionError(f"No se detectó una alteración de {nombre}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stata", help="Ruta al ejecutable de Stata para comparar ambos resultados")
    parser.add_argument("--originales", type=Path, help="Carpeta de CSV del MTPE para una muestra")
    parser.add_argument("--anio", type=int, default=2024, choices=range(2020, 2026))
    parser.add_argument("--filas", type=int, default=1000, metavar="N")
    args = parser.parse_args()
    if not 1 <= args.filas <= 100000:
        parser.error("Elija entre 1 y 100 000 filas por mes.")
    (RAIZ / "work").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=RAIZ / "work") as tmp:
        raiz = Path(tmp)
        crear_prueba(raiz, args.anio, args.originales, args.filas)
        ejecutar(raiz, args.anio, args.stata)
        verificar(raiz, args.anio, bool(args.stata), args.originales is None)


if __name__ == "__main__":
    main()
