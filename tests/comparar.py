"""Comparar, sin volver a procesar los originales, todas las filas de Stata y Python."""

import argparse
from contextlib import closing
import csv
from itertools import zip_longest
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


RAIZ = Path(__file__).resolve().parents[1]
PARES = ["uuid_trabajador", "uuid_empresa"]
TEXTOS = [
    "fecha_revision", *PARES, "sexo", "rango_edad", "nivel_educativo",
    "tipo_contrato", "regimen_laboral", "regimen_salud", "regimen_pension", "grupo_ocupacion",
    "sector_economico", "tamano_empresa", "departamento",
]
PUESTOS = ["mes", "fila_csv", *TEXTOS, "remuneracion", "uuid_incompleto",
           "uuid_repetido", "elegible", "principal", "principal_incierto"]
FEBRERO = ["anio", *PARES, "pago_anual", "meses_pagados", "febrero", "primero_anual",
           "primero_febrero", "empate_anual", "empate_febrero"]
MONTOS = {"remuneracion", "pago_anual", "febrero"}
TOLERANCIA = 1e-8


class Reordenar(Exception):
    """Una entrada no está ordenada por clave o las claves no coinciden."""


def leer(archivo, columnas, fecha, bloque):
    """Preservar los identificadores como texto y distinguir montos faltantes de ceros."""
    if archivo.suffix == ".dta":
        lector = pd.read_stata(archivo, chunksize=bloque, convert_categoricals=False)
    else:
        tipos = {c: "str" if c in TEXTOS else "float64" if c in MONTOS else "int64"
                 for c in columnas}
        lector = pd.read_csv(archivo, chunksize=bloque, encoding="utf-8-sig", dtype=tipos,
                             keep_default_na=False, na_values={"remuneracion": [""]},
                             float_precision="round_trip")
    with lector:
        for datos in lector:
            if len(datos.columns) != len(columnas) or set(datos.columns) != set(columnas):
                raise ValueError(f"Columnas incorrectas en {archivo.name}")
            if not datos[columnas[0]].eq(fecha).all():
                raise ValueError(f"Período incorrecto en {archivo.name}")
            if columnas == FEBRERO and datos[PARES].eq("").any().any():
                raise ValueError(f"Clave vacía en {archivo.name}")
            for campo in columnas:
                valores = datos[campo]
                if campo in MONTOS:
                    if np.isinf(valores).any() or valores.lt(0).any():
                        raise ValueError(f"{archivo.name}, monto inválido en {campo}")
                if campo != "remuneracion" and valores.isna().any():
                    raise ValueError(f"{archivo.name}, faltante en {campo}")
            yield datos[columnas].reset_index(drop=True)


def ordenar(conexion, tabla, datos, columnas, claves, bloque):
    """Solo para archivos desordenados. SQLite mantiene el índice único en disco."""
    campos = ", ".join(columnas)
    indice = ", ".join(claves)
    with closing(conexion.cursor()) as consulta:
        consulta.execute(f"CREATE TABLE {tabla} ({campos}, PRIMARY KEY ({indice})) WITHOUT ROWID")
        insertar = f"INSERT INTO {tabla} VALUES (" + ",".join("?" for _ in columnas) + ")"
        try:
            for parte in datos:
                consulta.executemany(insertar, parte.itertuples(index=False, name=None))
        except sqlite3.IntegrityError as error:
            raise ValueError(f"Clave repetida en {tabla}") from error
        consulta.execute(f"SELECT * FROM {tabla} ORDER BY {indice}")
        while filas := consulta.fetchmany(bloque):
            yield pd.DataFrame.from_records(filas, columns=columnas)


def cotejar(python, stata, columnas, control, ordenado=False):
    """Comparar cada campo, deteniéndose ante la primera diferencia."""
    total = pagos = 0
    maxima = 0.0
    ultima = None
    for a, b in zip_longest(python, stata):
        if a is None or b is None or len(a) != len(b):
            raise ValueError("Distinto número de filas")
        if not len(a):
            continue
        if columnas == PUESTOS:
            # La cabecera del original cuenta como primera línea.
            esperado = np.arange(total + 2, total + len(a) + 2)
            en_orden = a.fila_csv.eq(esperado).all() and b.fila_csv.eq(esperado).all()
            pagos += int(a.remuneracion.notna().sum())
        else:
            indice = pd.MultiIndex.from_frame(a[PARES])
            en_orden = (indice.is_monotonic_increasing and indice.is_unique
                        and (ultima is None or ultima < indice[0])
                        and a[PARES].equals(b[PARES]))
            ultima = indice[-1]
        if not en_orden:
            if ordenado:
                raise ValueError("Claves distintas, incompletas o repetidas")
            raise Reordenar

        for campo in columnas:
            if campo in MONTOS:
                x = a[campo].to_numpy(dtype="float64", na_value=np.nan)
                y = b[campo].to_numpy(dtype="float64", na_value=np.nan)
                coincide = np.isclose(x, y, atol=TOLERANCIA, rtol=0, equal_nan=True)
                diferencia = np.abs(x - y)
                maxima = max(maxima, float(np.max(diferencia, where=~np.isnan(diferencia), initial=0)))
            else:
                coincide = a[campo].eq(b[campo]).to_numpy()
            if not coincide.all():
                fila = total + int(np.flatnonzero(~coincide)[0]) + 1
                raise ValueError(f"Diferencia en {campo}, registro {fila} en orden de clave")
        total += len(a)

    if total == 0:
        raise ValueError("Archivo vacío")
    if control is not None and (total, pagos) != control:
        raise ValueError(f"Se esperaban {control[0]} puestos y {control[1]} pagos informados")
    return total, maxima


def comparar(raiz, nombre, bloque=50000, control=None):
    fecha = int(nombre.split("_")[1])
    mensual = nombre.startswith("puestos_")
    columnas = PUESTOS if mensual else FEBRERO
    claves = ["mes", "fila_csv"] if mensual else ["anio", *PARES]
    csv_py = raiz / "output" / "python" / (nombre + ".csv")
    dta_st = raiz / "output" / "stata" / (nombre + ".dta")

    def ejecutar(db=None):
        with closing(leer(csv_py, columnas, fecha, bloque)) as a, \
             closing(leer(dta_st, columnas, fecha, bloque)) as b:
            if db is None:
                return cotejar(a, b, columnas, control)
            with closing(ordenar(db, "python", a, columnas, claves, bloque)) as izquierda, \
                 closing(ordenar(db, "stata", b, columnas, claves, bloque)) as derecha:
                return cotejar(izquierda, derecha, columnas, control, ordenado=True)

    try:
        return ejecutar()
    except Reordenar:
        print(f"{nombre} | Comprobando las claves con un índice temporal", flush=True)
        (raiz / "work").mkdir(exist_ok=True)
        with TemporaryDirectory(dir=raiz / "work") as tmp:
            with closing(sqlite3.connect(Path(tmp) / "indice.db")) as db:
                db.execute("PRAGMA cache_size = -32768")
                return ejecutar(db)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desde", type=int, nargs="?", help="Primer mes, AAAAMM")
    parser.add_argument("hasta", type=int, nargs="?", help="Último mes, AAAAMM")
    parser.add_argument("--febrero", type=int, choices=range(2020, 2026),
                        help="Comparar únicamente la selección de febrero de un año")
    parser.add_argument("--bloque", type=int, default=50000, help="Filas por bloque")
    args = parser.parse_args()
    if args.bloque < 1:
        parser.error("El tamaño de bloque debe ser positivo")
    if args.febrero is not None and args.desde is not None:
        parser.error("Elija un período mensual o --febrero")
    with (RAIZ / "spec/controles.csv").open(encoding="utf-8-sig") as f:
        controles = {int(r["mes"]): (int(r["puestos"]), int(r["salarios_validos"]))
                     for r in csv.DictReader(f)}
    if args.febrero is not None:
        archivos = [(f"febrero_{args.febrero}", None)]
    else:
        desde = args.desde if args.desde is not None else 202001
        hasta = args.hasta if args.hasta is not None else (desde if args.desde is not None else 202512)
        meses = [a * 100 + m for a in range(2020, 2026) for m in range(1, 13)
                 if desde <= a * 100 + m <= hasta]
        if not meses or meses[0] != desde or meses[-1] != hasta:
            parser.error("Indique un intervalo válido entre 202001 y 202512")
        archivos = [(f"puestos_{m}", controles[m]) for m in meses]
        for anio in range(2020, 2026):
            if anio * 100 + 1 in meses and anio * 100 + 12 in meses:
                archivos.append((f"febrero_{anio}", None))
    for nombre, control in archivos:
        try:
            total, maxima = comparar(RAIZ, nombre, args.bloque, control)
        except (OSError, ValueError, sqlite3.Error) as error:
            parser.exit(1, f"{nombre} | {error}\n")
        print(f"{nombre} | {total} filas | Diferencia monetaria máxima {maxima:.3g}", flush=True)
    print(f"Verificados {len(archivos)} pares de archivos.")


if __name__ == "__main__":
    main()
