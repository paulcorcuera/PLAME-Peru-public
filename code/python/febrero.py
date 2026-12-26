"""PLAME | ¿Quién tenía en febrero su empleo principal de todo el año?"""

from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np
import pandas as pd

from puestos import CLAVES, RAIZ, comprobar, guardar_tabla


# Repartir por trabajador para no cargar a la vez los doce padrones completos.
def separar_pagos(carpeta, anio, trabajo):
    columnas = [*CLAVES, "remuneracion", "elegible"]
    for mes in range(1, 13):
        archivo = carpeta / f"puestos_{anio}{mes:02}.csv"
        bloques = pd.read_csv(archivo, usecols=columnas, chunksize=300_000,
                              dtype={k: "str" for k in CLAVES}, keep_default_na=False,
                              na_values={"remuneracion": [""]}, float_precision="round_trip")
        with bloques:
            for datos in bloques:
                validos = datos.elegible.eq(1) & datos.remuneracion.ge(0)
                pagos = datos.loc[validos, [*CLAVES, "remuneracion"]].copy()
                pagos["mes"] = mes
                # El último dígito del código solo distribuye la carga de memoria.
                # Cada trabajador conserva juntos todos sus empleadores y meses.
                grupo = pagos.uuid_trabajador.str[-1].where(
                    pagos.uuid_trabajador.str[-1].isin(list("0123456789")), "otros")
                for sufijo, parte in pagos.groupby(grupo):
                    parte.to_csv(trabajo / f"grupo_{sufijo}.csv", mode="a",
                                 header=False, index=False, lineterminator="\n")


def elegir_empleador(pagos, anio):
    """El mayor pago de febrero sirve como contraste, nunca como reemplazo."""
    comprobar(not pagos.duplicated([*CLAVES, "mes"]).any(), "Par duplicado en pagos válidos")
    # Evitar empates artificiales por redondeos de coma flotante en la suma.
    # Se conservan las diferencias monetarias hasta 1/10000 de céntimo.
    pagos["unidades"] = np.floor(pagos.remuneracion * 1_000_000 + 0.5).astype("int64")
    pagos["febrero"] = pagos.remuneracion.where(pagos.mes.eq(2))
    pares = pagos.groupby(CLAVES, sort=False, as_index=False).agg(
        total=("unidades", "sum"), meses_pagados=("remuneracion", "size"),
        febrero=("febrero", "max"))
    pares = pares.loc[pares.total.gt(0)].copy()
    pares["pago_anual"] = pares.pop("total") / 1_000_000

    # Todos los empleadores compiten por el primer lugar del año.
    # Los empates se resuelven por el menor código textual de empresa.
    pares.sort_values(["uuid_trabajador", "pago_anual", "uuid_empresa"],
                      ascending=[True, False, True], inplace=True)
    grupos = pares.groupby("uuid_trabajador", sort=False)
    pares["primero_anual"] = grupos.cumcount().eq(0)
    pares["empate_anual"] = pares.pago_anual.eq(grupos.pago_anual.transform("max")).groupby(
        pares.uuid_trabajador).transform("sum").gt(1)

    # Si el ganador del año no tuvo pago positivo en febrero, no entra en la
    # muestra anual. La selección alternativa se conserva con su propia marca.
    pares = pares.loc[pares.febrero.gt(0)].copy()
    pares.sort_values(["uuid_trabajador", "febrero", "uuid_empresa"],
                      ascending=[True, False, True], inplace=True)
    grupos = pares.groupby("uuid_trabajador", sort=False)
    pares["primero_febrero"] = grupos.cumcount().eq(0)
    pares["empate_febrero"] = pares.febrero.eq(grupos.febrero.transform("max")).groupby(
        pares.uuid_trabajador).transform("sum").gt(1)

    banderas = ["primero_anual", "primero_febrero", "empate_anual", "empate_febrero"]
    seleccion = pares.loc[pares.primero_anual | pares.primero_febrero].copy()
    seleccion[banderas] = seleccion[banderas].astype("int8")
    seleccion["anio"] = anio
    return seleccion[["anio", *CLAVES, "pago_anual", "meses_pagados", "febrero", *banderas]]


def preparar_febrero(carpeta, anio):
    (RAIZ / "work").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=RAIZ / "work") as tmp:
        trabajo = Path(tmp)
        separar_pagos(carpeta, anio, trabajo)
        partes = []
        for archivo in sorted(trabajo.glob("grupo_*.csv")):
            pagos = pd.read_csv(archivo, names=[*CLAVES, "remuneracion", "mes"],
                                dtype={k: "str" for k in CLAVES}, keep_default_na=False,
                                float_precision="round_trip")
            partes.append(elegir_empleador(pagos, anio))
        comprobar(partes, f"{anio}: no hay pagos válidos")
        resultado = pd.concat(partes, ignore_index=True).sort_values(CLAVES)
        comprobar(not resultado.empty, f"{anio}: no hay pagos positivos de febrero")
        guardar_tabla(resultado, carpeta / f"febrero_{anio}.csv")
