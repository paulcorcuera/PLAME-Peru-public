"""Descarga los archivos originales. No modifica las variables de la encuesta."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
import time
import zlib
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"


def inside(folder, relative):
    path = (folder / relative).resolve()
    if not relative or folder.resolve() not in path.parents:
        raise ValueError(f"Ruta fuera de la carpeta de datos: {relative}")
    return path


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def matches(path, item):
    """Verifica también el contenido tras una extracción interrumpida."""
    if not path.is_file() or path.stat().st_size != item.file_size:
        return False
    crc = 0
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            crc = zlib.crc32(block, crc)
    return crc == item.CRC


def download(row, raw=RAW):
    """Guarda cada archivo por separado. Una interrupción no borra los demás."""
    dest = inside(raw, row["path"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    receipt = dest.with_name(dest.name + ".source.json")
    previous = json.loads(receipt.read_text("utf-8")) if receipt.exists() else {}
    expected = (row.get("sha256") or "").strip().lower()
    url = row["url"].strip()
    if dest.is_file():
        actual = digest(dest)
        if expected and actual != expected:
            raise ValueError(f"SHA-256 distinto del inventario: {dest}")
        if previous and (actual != previous["sha256"] or previous["url"] != url):
            raise ValueError(f"El archivo o su fuente cambió. Revisar {dest}")
        state = previous or {"url": url, "sha256": actual, "local": True}
    else:
        if urlsplit(url).scheme != "https":
            raise ValueError(f"Se requiere una fuente HTTPS o el archivo local {dest}")
        part = dest.with_name(dest.name + ".part")
        for attempt in range(3):
            try:
                req = Request(url, headers={"User-Agent": "Yarpuy-research/1.0"})
                with urlopen(req, timeout=180, context=ssl.create_default_context()) as response:
                    if urlsplit(response.url).scheme != "https":
                        raise ValueError(f"Redirección sin HTTPS: {url}")
                    if response.headers.get_content_type() == "text/html":
                        raise ValueError(f"La fuente entregó HTML en vez de datos: {url}")
                    with part.open("wb") as stream:
                        shutil.copyfileobj(response, stream, length=1024 * 1024)
                    size = response.headers.get("Content-Length")
                    if not part.stat().st_size or (size and int(size) != part.stat().st_size):
                        raise OSError("Descarga incompleta")
                actual = digest(part)
                if expected and expected != actual:
                    raise ValueError(f"SHA-256 inesperado: {row['path']}")
                if row.get("extract"):
                    with ZipFile(part) as archive:
                        if not archive.namelist():
                            raise ValueError("Archivo vacío")
                os.replace(part, dest)
                state = {"url": url, "sha256": actual, "local": False}
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
    if row.get("extract"):
        folder = inside(raw, row["extract"])
        with ZipFile(dest) as archive:
            for item in archive.infolist():
                if item.is_dir():
                    continue
                target = inside(folder, item.filename)
                if previous and matches(target, item):
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                temp = target.with_name(target.name + ".part")
                with archive.open(item) as src, temp.open("wb") as out:
                    shutil.copyfileobj(src, out, length=1024 * 1024)
                os.replace(temp, target)
    receipt.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(row["year"], dest.name, actual, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=int)
    parser.add_argument("last", type=int)
    parser.add_argument("manifest", nargs="?", default="spec/sources.csv")
    args = parser.parse_args()
    with inside(ROOT, args.manifest).open(encoding="utf-8-sig", newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if args.first <= int(r["year"]) <= args.last]
    if not rows:
        parser.error("No hay archivos en el intervalo solicitado.")
    if len({r["path"] for r in rows}) != len(rows):
        parser.error("Hay rutas duplicadas en el inventario.")
    for row in rows:
        download(row)


if __name__ == "__main__":
    main()
