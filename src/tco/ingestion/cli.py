"""Command line entry point `tco-ingest`: loads one source into L0.

Exit codes: 0 done, 2 source or input not usable, 3 loaded but the source is late, 99 nothing to do
(Airflow marks the task as skipped).
"""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from tco.config import load_settings
from tco.http import NotPublishedError, SourceUnavailableError
from tco.ingestion import eea, mimit, scenari
from tco.storage import RawStore

STALE = 3
SKIPPED = 99


def _today():
    return datetime.now(ZoneInfo("Europe/Rome")).date()


def _daily(store: RawStore, run_id: str, require_fresh: bool) -> int:
    # The file published in the morning carries the date of the day before.
    expected, stale = _today() - timedelta(days=1), []
    for name, day, rows, written in mimit.load_daily(store, run_id):
        _report(name, day, rows, written)
        if day < expected:
            stale.append(f"{name} is dated {day}")
    if require_fresh and stale:
        print(f"Late source (expected {expected}): {', '.join(stale)}", file=sys.stderr)
        return STALE
    return 0


def _quarter(
    store: RawStore, run_id: str, year: int | None, quarter: int | None, cache: Path
) -> int:
    explicit = year is not None
    if not explicit:
        year, quarter = mimit.last_closed_quarter(_today())
    marker = mimit.quarter_marker(store, year, quarter, cache)
    if marker.exists() and not explicit:
        print(f"{year} Q{quarter} already loaded")
        return SKIPPED
    try:
        for result in mimit.load_quarter(store, run_id, year, quarter, cache):
            _report(*result)
    except NotPublishedError as error:
        print(f"{year} Q{quarter} not published yet: {error}")
        return SKIPPED
    marker.touch()
    return 0


def _report(name: str, day, rows: int, written: bool) -> None:
    print(f"{name} {day} rows={rows} {'written' if written else 'unchanged, skipped'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tco-ingest", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    daily = commands.add_parser("mimit-daily", help="today's prices and station registry")
    daily.add_argument(
        "--require-fresh", action="store_true", help="exit 3 if the file is older than yesterday"
    )
    whole = commands.add_parser(
        "mimit-quarter", help="a whole quarter from the archives; default: the last closed one"
    )
    whole.add_argument("--year", type=int)
    whole.add_argument("--quarter", type=int, choices=range(1, 5))
    whole.add_argument("--cache", type=Path, default=Path("data/cache"))
    archive = commands.add_parser("mimit-archive", help="backfill from a quarterly archive")
    archive.add_argument("--year", type=int, required=True)
    archive.add_argument("--quarter", type=int, choices=range(1, 5), required=True)
    archive.add_argument("--name", choices=list(mimit.TABLES), required=True)
    archive.add_argument(
        "--edges-only", action="store_true", help="load only the first and last day"
    )
    archive.add_argument("--cache", type=Path, default=Path("data/cache"))
    cars = commands.add_parser("eea", help="new registrations from Discodata")
    cars.add_argument("--table", default="co2cars_2025Pv31")
    cars.add_argument("--country", default="IT")
    scenarios = commands.add_parser("scenari", help="user scenarios from a CSV file")
    scenarios.add_argument("--file", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "mimit-quarter" and (args.year is None) != (args.quarter is None):
        parser.error("--year and --quarter go together")

    store = RawStore(load_settings().raw_root)
    run_id = mimit.new_run_id()
    try:
        if args.command == "mimit-daily":
            return _daily(store, run_id, args.require_fresh)
        elif args.command == "mimit-quarter":
            return _quarter(store, run_id, args.year, args.quarter, args.cache)
        elif args.command == "mimit-archive":
            for result in mimit.load_archive(
                store, run_id, args.name, args.year, args.quarter, args.cache, args.edges_only
            ):
                _report(*result)
        elif args.command == "scenari":
            _report("scenari", *scenari.load_file(store, run_id, args.file))
        else:
            _report("eea", *eea.load(store, run_id, args.table, args.country))
    except SourceUnavailableError as error:
        print(f"Source unavailable: {error}", file=sys.stderr)
        return 2
    except (scenari.InvalidScenarioFileError, FileNotFoundError) as error:
        print(f"Invalid scenario file: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
