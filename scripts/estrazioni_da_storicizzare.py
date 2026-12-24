"""Print the registry extractions still to add to the SCD2 snapshot, oldest first.

A snapshot only moves forward in time. If an extraction older than the last one arrives later
(quarterly archive), the snapshot is dropped and rebuilt from L0, which keeps every extraction.
"""

import os
import sys
from pathlib import Path

import duckdb

from tco.config import load_settings
from tco.storage import RawStore

SNAPSHOT = "l1.ODS_MIMIT_IMPIANTO_STORICO"
DEFAULT_DATABASE = {"s3": "../data/tco_s3.duckdb"}.get(
    os.environ.get("DBT_TARGET", ""), "../data/tco.duckdb"
)


def pending(runs: dict[str, str], last_day: str, last_run: str) -> tuple[list[str], bool]:
    """Extractions to add, and whether to start again. Run ids sort by load time."""
    late = any(day <= last_day and run > last_run for day, run in runs.items())
    return ([day for day in runs if late or day > last_day], late)


def main() -> None:
    runs = RawStore(load_settings().raw_root).latest_runs("T_MIMIT_IMPIANTO")
    # dbt runs from the dbt/ folder, so database paths are relative to it.
    path = Path("dbt") / os.environ.get("TCO_DUCKDB", DEFAULT_DATABASE)
    last_day = last_run = ""
    if path.exists():
        with duckdb.connect(str(path), read_only=True) as connection:
            try:
                query = f"select max(TS_ESTRAZIONE)::date::text, max(CD_RUN) from {SNAPSHOT}"
                last_day, last_run = (v or "" for v in connection.sql(query).fetchall()[0])
            except duckdb.CatalogException:
                pass  # new database: the snapshot does not exist yet
    days, late = pending(runs, last_day, last_run)
    if late:
        print("Late registry extraction: rebuilding the snapshot from L0", file=sys.stderr)
        with duckdb.connect(str(path)) as connection:
            connection.execute(f"drop table {SNAPSHOT}")
    print("\n".join(days))


if __name__ == "__main__":
    main()
