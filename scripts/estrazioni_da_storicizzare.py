"""Print the registry extractions newer than the last one in the SCD2 snapshot, oldest first."""

import contextlib
import os
from pathlib import Path

import duckdb

from tco.config import load_settings
from tco.storage import RawStore

QUERY = "select max(TS_ESTRAZIONE)::date from l1.ODS_MIMIT_IMPIANTO_STORICO"
DEFAULT_DATABASE = {"s3": "../data/tco_s3.duckdb"}.get(
    os.environ.get("DBT_TARGET", ""), "../data/tco.duckdb"
)


def last_snapshot(path: Path) -> str:
    if path.exists():
        # On a new database the snapshot does not exist yet.
        with (
            duckdb.connect(str(path), read_only=True) as connection,
            contextlib.suppress(duckdb.CatalogException),
        ):
            rows = connection.sql(QUERY).fetchall()
            if rows and rows[0][0]:
                return str(rows[0][0])
    return ""


# dbt runs from the dbt/ folder, so database paths are relative to it.
last = last_snapshot(Path("dbt") / os.environ.get("TCO_DUCKDB", DEFAULT_DATABASE))
for day in RawStore(load_settings().raw_root).extraction_dates("T_MIMIT_IMPIANTO"):
    if day > last:
        print(day)
