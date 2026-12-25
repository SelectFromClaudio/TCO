"""Daily job of the public web page: published history + today's prices -> new page folder.

Usage: uv run python scripts/aggiorna_pagina.py OUTPUT --sito URL     (keeps the published days)
       uv run python scripts/aggiorna_pagina.py OUTPUT --storico DIR  (same, from a local copy)
       uv run python scripts/aggiorna_pagina.py OUTPUT --da-zero      (first time only)
Any failure stops the job before publishing: the page online stays as it was.
"""

import argparse
import gzip
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from esporta_pagina import HistoryError, export, export_data

from tco.http import SourceUnavailableError, fetch_bytes
from tco.ingestion.cli import SKIPPED
from tco.ingestion.cli import main as ingest
from tco.ingestion.mimit import last_closed_quarter

ROOT = Path(__file__).resolve().parents[1]


def open_history(folder: Path) -> list[str]:
    """Unpack the database of a published copy. Returns the quarters it contains."""
    try:
        packed = (folder / "tco.duckdb.gz").read_bytes()
        (folder / "tco.duckdb").write_bytes(gzip.decompress(packed))
        return json.loads((folder / "prezzi.json").read_text(encoding="utf-8"))["trimestri"]
    except (OSError, EOFError, ValueError, KeyError, TypeError) as error:
        raise HistoryError(f"unreadable history: {error}") from error


def read_history(site: str, folder: Path) -> list[str]:
    """Download the data already published. Returns the quarters they contain."""
    folder.mkdir(parents=True, exist_ok=True)
    fresh = f"?v={int(time.time())}"  # never an old copy from the site cache
    try:
        for name in ("tco.duckdb.gz", "prezzi.json"):
            content, _ = fetch_bytes(f"{site.rstrip('/')}/dati/{name}{fresh}")
            (folder / name).write_bytes(content)
    except (SourceUnavailableError, OSError) as error:
        raise HistoryError(f"cannot read the published history: {error}") from error
    return open_history(folder)


def collect(loaded: list[str], cache: Path) -> tuple[int, list[str]]:
    """Load into L0 the last closed quarter, if missing, and today's prices."""
    year, quarter = last_closed_quarter(datetime.now(ZoneInfo("Europe/Rome")).date())
    name, new = f"{year}-{quarter}", []
    if name not in loaded:
        code = ingest(["mimit-quarter", "--cache", str(cache)])
        if code == 0:
            new = [name]
        elif code != SKIPPED:
            return code, new
    return ingest(["mimit-daily"]), new


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    origin = parser.add_mutually_exclusive_group(required=True)
    origin.add_argument("--sito", help="address of the published page")
    origin.add_argument("--storico", type=Path, help="folder with a copy of the published data")
    origin.add_argument("--da-zero", action="store_true", help="ignore the published history")
    parser.add_argument("--solo-dati", action="store_true", help="OUTPUT gets only the data files")
    parser.add_argument("--solo-calcolo", action="store_true", help="no download: use L0 as it is")
    args = parser.parse_args()
    # L0 may be on S3; downloads and the published copy always stay on this computer.
    root = os.environ.get("TCO_DATI", str(ROOT / "data"))
    data = ROOT / "data" if "://" in root else Path(root)
    cache = data / "cache"

    history, loaded, new = None, [], []
    try:
        if args.sito:
            history = data / "storico"
            loaded = read_history(args.sito, history)
        elif args.storico:
            history = args.storico
            loaded = open_history(history)
        if not args.solo_calcolo:
            code, new = collect(loaded, cache)
            if code:
                return code
        subprocess.run([ROOT / "scripts/build.sh"], check=True)
        # Same rule as dbt: a relative TCO_DUCKDB starts from the dbt folder.
        database = ROOT / "dbt" / os.environ.get("TCO_DUCKDB", "../data/tco.duckdb")
        (export_data if args.solo_dati else export)(database, args.output, history, new)
    except HistoryError as error:
        print(f"Storico non utilizzabile, non pubblico: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
