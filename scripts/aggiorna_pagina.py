"""Daily job of the public web page: published history + today's prices -> new page folder.

Usage: uv run python scripts/aggiorna_pagina.py OUTPUT --sito URL     (keeps the published days)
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

from esporta_pagina import HistoryError, export

from tco.http import SourceUnavailableError, fetch_bytes
from tco.ingestion.cli import SKIPPED
from tco.ingestion.cli import main as ingest
from tco.ingestion.mimit import last_closed_quarter

ROOT = Path(__file__).resolve().parents[1]


def read_history(site: str, folder: Path) -> list[str]:
    """Download the data already published. Returns the quarters they contain."""
    folder.mkdir(parents=True, exist_ok=True)
    fresh = f"?v={int(time.time())}"  # never an old copy from the site cache
    try:
        packed, _ = fetch_bytes(f"{site.rstrip('/')}/dati/tco.duckdb.gz{fresh}")
        prices, _ = fetch_bytes(f"{site.rstrip('/')}/dati/prezzi.json{fresh}")
        (folder / "tco.duckdb").write_bytes(gzip.decompress(packed))
        (folder / "prezzi.json").write_bytes(prices)
        return json.loads(prices)["trimestri"]
    except (SourceUnavailableError, OSError, EOFError, ValueError, KeyError) as error:
        raise HistoryError(f"cannot read the published history: {error}") from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    origin = parser.add_mutually_exclusive_group(required=True)
    origin.add_argument("--sito", help="address of the published page")
    origin.add_argument("--da-zero", action="store_true", help="ignore the published history")
    args = parser.parse_args()
    data = Path(os.environ.get("TCO_DATI", ROOT / "data"))

    history, loaded = None, []
    try:
        if args.sito:
            history = data / "storico"
            loaded = read_history(args.sito, history)
        year, quarter = last_closed_quarter(datetime.now(ZoneInfo("Europe/Rome")).date())
        name, new = f"{year}-{quarter}", []
        if name not in loaded:
            code = ingest(["mimit-quarter", "--cache", str(data / "cache")])
            if code == 0:
                new = [name]
            elif code != SKIPPED:
                return code
        if code := ingest(["mimit-daily"]):
            return code
        subprocess.run([ROOT / "scripts/build.sh"], check=True)
        # Same rule as dbt: a relative TCO_DUCKDB starts from the dbt folder.
        database = ROOT / "dbt" / os.environ.get("TCO_DUCKDB", "../data/tco.duckdb")
        export(database, args.output, history, new)
    except HistoryError as error:
        print(f"Storico non utilizzabile, non pubblico: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
