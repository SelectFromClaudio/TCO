"""Print the last registry extraction already in the SCD2 snapshot, or 0000-00-00."""

import contextlib
import os
from pathlib import Path

import duckdb

QUERY = "select max(TS_ESTRAZIONE)::date from l1.ODS_MIMIT_IMPIANTO_STORICO"


def last_extraction(path: Path) -> str:
    if path.exists():
        # On a new database the snapshot does not exist yet.
        with (
            duckdb.connect(str(path), read_only=True) as connection,
            contextlib.suppress(duckdb.CatalogException),
        ):
            rows = connection.sql(QUERY).fetchall()
            if rows and rows[0][0]:
                return str(rows[0][0])
    return "0000-00-00"


print(last_extraction(Path("dbt") / os.environ.get("TCO_DUCKDB", "../data/tco.duckdb")))
