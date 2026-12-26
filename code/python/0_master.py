"""PLAME | Descargar y preparar registros de puestos del MTPE, en soles nominales."""

import argparse
import subprocess
import sys

from febrero import preparar_febrero
from puestos import RAIZ, comprobar, leer_registro, preparar_mes


# 0. Configuración. Ejecute desde la raíz del repositorio.
PRIMER_MES = 202001
ULTIMO_MES = 202512
ORIGINALES = RAIZ / "data" / "raw"
SALIDA = RAIZ / "output" / "python"


def main():
    opciones = argparse.ArgumentParser(description=__doc__)
    opciones.add_argument("desde", type=int, nargs="?", default=PRIMER_MES)
    opciones.add_argument("hasta", type=int, nargs="?", default=ULTIMO_MES)
    opciones.add_argument("--no-download", action="store_true", help="Exigir originales locales")
    args = opciones.parse_args()
    meses = [100 * a + m for a in range(2020, 2026) for m in range(1, 13)
             if args.desde <= 100 * a + m <= args.hasta]
    if not meses or meses[0] != args.desde or meses[-1] != args.hasta:
        opciones.error("Indique un intervalo válido entre 202001 y 202512.")

    # 1. El descargador también verifica la huella SHA-256 de los CSV locales.
    fuentes = leer_registro("sources.csv")
    controles = {int(fila["mes"]): fila for fila in leer_registro("controles.csv")}
    incidencias = leer_registro("incidencias.csv")
    disponibles = [int(f["year"]) for f in fuentes if args.desde <= int(f["year"]) <= args.hasta]
    comprobar(disponibles == meses, "Revisar meses en spec/sources.csv")
    if args.no_download:
        for mes in meses:
            comprobar((ORIGINALES / f"{mes}.csv").is_file(), f"Falta el original de {mes}")
    subprocess.run([sys.executable, str(RAIZ / "code/download/fetch.py"),
                    str(args.desde), str(args.hasta)], cwd=RAIZ, check=True)

    # 2. Conservar todos los puestos y marcar los vínculos identificables.
    SALIDA.mkdir(parents=True, exist_ok=True)
    for mes in meses:
        print(f"PLAME | Puestos y empleo principal de {mes}", flush=True)
        casos = [fila for fila in incidencias if int(fila["mes"]) == mes]
        preparar_mes(ORIGINALES / f"{mes}.csv", mes, SALIDA / f"puestos_{mes}.csv",
                     controles[mes], casos)

    # 3. La elección del empleador anual requiere doce meses en la misma corrida.
    for anio in range(2020, 2026):
        if 100 * anio + 1 in meses and 100 * anio + 12 in meses:
            print(f"PLAME | Selección de febrero de {anio}", flush=True)
            preparar_febrero(SALIDA, anio)
    print("PLAME_OK", args.desde, args.hasta)


if __name__ == "__main__":
    main()
