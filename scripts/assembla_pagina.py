"""Build the page from data files computed elsewhere (AWS Lambda).

Usage: uv run python scripts/assembla_pagina.py DATA OUTPUT --sito URL
Stops if a day or a quarter already online would disappear. Without --sito nothing is compared:
only for a history rebuilt on purpose.
"""

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from esporta_pagina import HistoryError, assemble

from tco.http import SourceUnavailableError, fetch_bytes


def check_nothing_lost(online: dict, new: dict) -> None:
    for what in ("giorni", "trimestri"):
        if lost := sorted(set(online[what]) - set(new[what])):
            raise HistoryError(f"{what} online but not in the new data: {', '.join(lost)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sito", help="address of the published page")
    args = parser.parse_args()
    try:
        if args.sito:
            address = f"{args.sito.rstrip('/')}/dati/prezzi.json?v={int(time.time())}"
            online = json.loads(fetch_bytes(address)[0])
            new = json.loads((args.data / "prezzi.json").read_text(encoding="utf-8"))
            check_nothing_lost(online, new)
    except (HistoryError, SourceUnavailableError, OSError, ValueError, KeyError) as error:
        print(f"Non pubblico: {error}", file=sys.stderr)
        return 1
    assemble(args.output, lambda data: shutil.copytree(args.data, data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
