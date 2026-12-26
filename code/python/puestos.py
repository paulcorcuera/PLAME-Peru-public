"""PLAME | Validar el CSV y conservar una fila por puesto del mes."""

import csv
from contextlib import contextmanager
from hashlib import sha256
from io import StringIO
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryFile

import numpy as np
import pandas as pd


# El identificador se lee como texto. «01» y «1» son códigos distintos.
CLAVES = ["uuid_trabajador", "uuid_empresa"]
CATEGORIAS = [
    "sexo", "rango_edad", "nivel_educativo", "tipo_contrato", "regimen_laboral",
    "regimen_salud", "regimen_pension", "grupo_ocupacion", "sector_economico",
    "tamano_empresa", "departamento",
]
COLUMNAS = ["fecha_procesamiento", *CLAVES, "mes", *CATEGORIAS, "remuneracion"]
SIN_PAGO = {"", "NA", "N/A", "NULL", "SIN INFORMACIÓN", "NO DETERMINADO"}
RAIZ = Path(__file__).resolve().parents[2]


def comprobar(condicion, mensaje):
    if not condicion:
        raise ValueError(mensaje)


def leer_registro(nombre):
    with (RAIZ / "spec" / nombre).open(encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


@contextmanager
def fuente(archivo, mes, incidencias):
    """Seis líneas publicadas contienen dos fragmentos. Nunca alterar el original."""
    if not incidencias:
        yield archivo
        return

    # Copia temporal solo en los cinco meses afectados. Las posiciones se
    # refieren a bytes del CSV verificado antes de convertirlo a texto.
    (RAIZ / "work").mkdir(exist_ok=True)
    with archivo.open("rb") as original, TemporaryFile(dir=RAIZ / "work") as copia:
        for caso in sorted(incidencias, key=lambda x: int(x["primer_byte"])):
            inicio = int(caso["primer_byte"])
            while original.tell() < inicio:
                bloque = original.read(min(8 * 1024**2, inicio - original.tell()))
                comprobar(bloque, f"{mes}: archivo truncado antes de la incidencia")
                copia.write(bloque)

            linea = original.readline()
            comprobar(sha256(linea).hexdigest() == caso["sha256_linea"],
                      f"{mes}: cambió la línea {caso['fila_csv']}. Revisar la incidencia.")
            fila = next(csv.reader([linea.decode("utf-8")], delimiter=";"))
            comprobar(len(fila) == int(caso["campos_origen"]), f"{mes}: revisar los campos")
            n = int(caso["campos_conservados"])
            fila = fila[:n] + [""] * (len(COLUMNAS) - n)
            if n < 4:  # Agosto 2024. El mes se conoce por el nombre del archivo.
                fila[3] = str(mes)
            # Algunas ocupaciones incluyen un punto y coma entre comillas.
            buffer = StringIO()
            csv.writer(buffer, delimiter=";", lineterminator="\n").writerow(fila)
            copia.write(buffer.getvalue().encode("utf-8"))
        copyfileobj(original, copia, length=8 * 1024**2)
        copia.seek(0)
        yield copia


def leer_puestos(archivo, mes, incidencias=()):
    """Leer los campos nominales sin ajustar remuneraciones ni imputar faltantes."""
    with fuente(archivo, mes, incidencias) as entrada:
        cabecera = pd.read_csv(entrada, sep=";", encoding="utf-8-sig", nrows=0)
        nombres = [c.strip().lower().replace("ñ", "n") for c in cabecera.columns]
        nombres = ["grupo_ocupacion" if c == "tipo_ocupacion" else c for c in nombres]
        comprobar(nombres == COLUMNAS, f"{mes}: cambió la cabecera del MTPE")
        if hasattr(entrada, "seek"):
            entrada.seek(0)
        tipos = {col: "category" if col in CATEGORIAS else "str" for col in COLUMNAS}
        datos = pd.read_csv(entrada, sep=";", encoding="utf-8-sig", keep_default_na=False,
                            header=0, names=COLUMNAS, dtype=tipos, index_col=False)
    comprobar(len(datos) > 0 and datos.mes.eq(str(mes)).all(), f"{mes}: período incorrecto")
    datos["fila_csv"] = np.arange(2, len(datos) + 2, dtype=np.int32)
    datos["mes"] = mes
    for clave in CLAVES:
        datos[clave] = datos[clave].str.strip()
    fecha = pd.to_datetime(datos.pop("fecha_procesamiento"), format="%Y%m%d", errors="raise")
    comprobar(fecha.notna().all(), f"{mes}: falta la fecha de revisión")
    datos["fecha_revision"] = fecha

    # Los ceros cuentan como pagos. El MTPE ya limitó los montos en el percentil 99.
    texto = datos.remuneracion.str.strip()
    ausente = texto.str.upper().isin(SIN_PAGO)
    monto = texto.mask(ausente).str.replace(",", ".", regex=False).astype("float64")
    comprobar((ausente | (np.isfinite(monto) & monto.ge(0))).all(),
              f"{mes}: remuneración fuera de rango")
    datos["remuneracion"] = monto
    return datos


def marcar_enlaces(datos):
    """Mantener el universo de puestos y marcar qué filas pueden enlazarse."""
    incompleto = datos.uuid_trabajador.eq("") | datos.uuid_empresa.eq("")
    repetido = datos.duplicated(CLAVES, keep=False) & ~incompleto
    datos["uuid_incompleto"] = incompleto.astype("int8")
    datos["uuid_repetido"] = repetido.astype("int8")
    datos["elegible"] = (~incompleto & ~repetido).astype("int8")

    # Un trabajador con un solo puesto puede identificarse aun sin remuneración.
    # Si tiene varios y falta algún pago, su modalidad principal queda incierta.
    persona = datos.uuid_trabajador
    varios = persona.duplicated(keep=False)
    duda = incompleto | repetido | (varios & datos.remuneracion.isna())
    datos["principal_incierto"] = persona.isin(persona[duda]).astype("int8")

    # Mayor pago observado. En empate, menor código textual de empresa y luego fila.
    principal = ~varios & persona.ne("")
    candidatos = datos.loc[varios & persona.ne(""), [*CLAVES, "remuneracion", "fila_csv"]]
    orden = candidatos.sort_values(
        ["uuid_trabajador", "remuneracion", "uuid_empresa", "fila_csv"],
        ascending=[True, False, True, True], na_position="last"
    )
    principal.loc[orden.drop_duplicates("uuid_trabajador").index] = True
    datos["principal"] = principal.astype("int8")
    comprobar(principal.sum() == persona[persona.ne("")].nunique(), "Revisar puestos principales")
    return datos[["mes", "fila_csv", "fecha_revision", *CLAVES, *CATEGORIAS, "remuneracion",
                  "uuid_incompleto", "uuid_repetido", "elegible", "principal", "principal_incierto"]]


def guardar_tabla(datos, destino):
    """El archivo definitivo aparece solo cuando se terminó de escribir."""
    temporal = destino.with_suffix(".csv.part")
    datos.to_csv(temporal, index=False, encoding="utf-8", date_format="%Y-%m-%d",
                 chunksize=50000, lineterminator="\n")
    temporal.replace(destino)


def preparar_mes(archivo, mes, destino, control, incidencias):
    comprobar(archivo.stat().st_size == int(control["bytes"]), f"{mes}: tamaño incorrecto")
    comprobar(len(incidencias) == int(control["irregulares"]), f"{mes}: revisar incidencias")
    datos = leer_puestos(archivo, mes, incidencias)
    comprobar(len(datos) == int(control["puestos"]), f"{mes}: cambió el número de registros")
    comprobar(datos.remuneracion.count() == int(control["salarios_validos"]),
              f"{mes}: cambió el número de pagos informados")
    guardar_tabla(marcar_enlaces(datos), destino)
