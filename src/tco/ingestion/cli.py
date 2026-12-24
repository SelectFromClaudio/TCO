"""Command line entry point: `tco-ingest mimit-daily | mimit-archive | eea | scenari`."""

import argparse
import sys
from pathlib import Path

from tco.config import load_settings
from tco.http import SourceUnavailableError
from tco.ingestion import eea, mimit, scenari
from tco.storage import RawStore


def _report(name: str, day, rows: int, written: bool) -> None:
    print(f"{name} {day} rows={rows} {'written' if written else 'unchanged, skipped'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tco-ingest", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("mimit-daily", help="today's prices and station registry")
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

    store = RawStore(load_settings().raw_root)
    run_id = mimit.new_run_id()
    try:
        if args.command == "mimit-daily":
            for result in mimit.load_daily(store, run_id):
                _report(*result)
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
