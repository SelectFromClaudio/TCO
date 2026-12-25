"""Daily job on AWS Lambda: MIMIT -> L0 on S3 -> dbt -> data files of the web page on S3.

A normal run computes only the days just downloaded and adds them to the history of the last
result, so its time does not grow with L0. With da_zero it computes the whole L0 on S3.

Every run writes its own folder under pagina/esecuzioni/; pagina/ultimo.json, written last, names
the folder to publish. Two runs at the same time therefore never mix their files.

Event (all optional): richiesta     id: the outcome also goes to pagina/esecuzioni/ID.json
                      da_zero       ignore the last result, compute the whole L0
                      solo_calcolo  no download from the sources (with da_zero)
"""

import json
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.fs as pafs

from tco.ingestion.mimit import new_run_id
from tco.storage import RawStore, resolve

PROJECT = Path("/opt/tco")
HOME = Path("/opt/casa")  # DuckDB extensions, installed in the image
WORK = Path("/tmp/lavoro")
NEW_L0 = WORK / "l0"
LATEST = "ultimo.json"


# compression=None: by default pyarrow unpacks and packs again the files that end in .gz
def _read(fs: pafs.FileSystem, path: str) -> bytes | None:
    try:
        with fs.open_input_stream(path, compression=None) as stream:
            return stream.read()
    except FileNotFoundError:
        return None


def _write(fs: pafs.FileSystem, path: str, content: bytes) -> None:
    if isinstance(fs, pafs.LocalFileSystem):  # S3 has no folders to create
        fs.create_dir(path.rsplit("/", 1)[0], recursive=True)
    with fs.open_output_stream(path, compression=None) as stream:
        stream.write(content)


def _history(fs: pafs.FileSystem, base: str, folder: Path) -> list[str]:
    """Options that tell the job where the days already published are."""
    latest = _read(fs, f"{base}/{LATEST}")
    if latest is not None:
        source = json.loads(latest)["cartella"]
        names = ("tco.duckdb.gz", "prezzi.json")
        contents = [_read(fs, f"{base}/{source}/{name}") for name in names]
        if None not in contents:
            folder.mkdir(parents=True)
            for name, content in zip(names, contents, strict=True):
                (folder / name).write_bytes(content)
            return ["--storico", str(folder)]
    # First run, or a pause longer than the 30 days that old folders last.
    return ["--sito", os.environ["TCO_SITO"]]


def _environment(data_root: str) -> dict[str, str]:
    """Only /tmp can be written. User scenarios are personal data: never computed here."""
    return {
        **os.environ,
        "HOME": str(WORK / "casa"),
        "UV_CACHE_DIR": str(WORK / "uv"),
        "TCO_DUCKDB": str(WORK / "tco.duckdb"),
        "TCO_SCENARI_ATTIVI": "false",
        "TCO_DATI": data_root,
        "TCO_MEMORIA_DUCKDB": "1500MB",  # beyond this DuckDB uses /tmp
        "DBT_TARGET": "s3" if data_root.startswith("s3://") else "locale",
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
    }


def run(event: dict, fs: pafs.FileSystem, base: str, data_root: str) -> dict:
    shutil.rmtree(WORK, ignore_errors=True)  # a warm environment keeps the files of the last run
    shutil.copytree(PROJECT, WORK / "tco")
    shutil.copytree(HOME, WORK / "casa")
    whole = bool(event.get("da_zero"))
    origin = ["--da-zero"] if whole else _history(fs, base, WORK / "storico")
    options = ["--solo-dati", *(["--solo-calcolo"] if event.get("solo_calcolo") else [])]
    output = WORK / "dati"
    command = ["uv", "run", "python", "scripts/aggiorna_pagina.py", str(output), *origin, *options]
    environment = _environment(data_root if whole else str(NEW_L0))
    try:
        subprocess.run(command, cwd=WORK / "tco", env=environment, check=True)
    finally:
        # The original files are kept even when a later step fails.
        if not whole:
            new = RawStore(f"{NEW_L0}/raw").copy_to(RawStore(f"{data_root}/raw"))
            print(f"L0: {len(new)} new files")

    folder = f"esecuzioni/{new_run_id()}"
    files = sorted(output.iterdir())
    for path in files:
        _write(fs, f"{base}/{folder}/{path.name}", path.read_bytes())
    return {
        "cartella": folder,
        "file": [path.name for path in files],
        "ultimo_giorno": json.loads((output / "prezzi.json").read_text("utf-8"))["giorni"][-1],
    }


def handler(event: dict | None, _context: object) -> dict:
    event = event or {}
    data_root = os.environ["TCO_DATI"].rstrip("/")
    fs, base = resolve(f"{data_root}/pagina")
    result = {
        "richiesta": event.get("richiesta"),
        "commit": os.environ.get("TCO_COMMIT"),
        "creato": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    try:
        result |= run(event, fs, base, data_root)
        _write(fs, f"{base}/{LATEST}", json.dumps(result).encode())
    except Exception as error:
        result["errore"] = type(error).__name__  # details stay in the private logs
        raise
    finally:
        # Another run may replace the latest result at any time: who asked for this one looks here.
        if request := result["richiesta"]:
            _write(fs, f"{base}/esecuzioni/{request}.json", json.dumps(result).encode())
    return result
