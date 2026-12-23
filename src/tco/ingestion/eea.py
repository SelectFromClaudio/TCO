"""EEA new passenger car registrations (Regulation (EU) 2019/631), via Discodata.

Discodata has been answering HTTP 503 since before this module was written (last check:
2026-12-23). The column names below come from the published dataset documentation and have
NOT been verified against a live response: see docs/decisions/ADR-004.
"""

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from urllib.parse import urlencode

import pyarrow as pa

from tco.http import SourceUnavailableError, fetch_bytes
from tco.storage import RawStore

ENDPOINT = "https://discodata.eea.europa.eu/sql"
TABLE = "T_EEA_VEICOLO"
PAGE_SIZE = 5000
MAX_PAGES = 200

# Source column -> alias. Registrations are grouped at source: one row per distinct
# vehicle configuration, instead of one row per registered car.
COLUMNS = {
    "Mk": "MK",
    "Cn": "CN",
    "Ft": "FT",
    "Fm": "FM",
    "ec (cm3)": "EC_CM3",
    "ep (KW)": "EP_KW",
    "Ewltp (g/km)": "EWLTP_GKM",
    "Fuel consumption ": "FUEL_CONSUMPTION",
    "z (Wh/km)": "Z_WHKM",
    "Electric range (km)": "ELECTRIC_RANGE_KM",
}

Fetcher = Callable[[str], tuple[bytes, str]]


def build_query(source_table: str, country: str) -> str:
    if not source_table.replace("_", "").isalnum() or not country.isalpha():
        raise ValueError("invalid table or country")
    select = ", ".join(f"[{src}] AS {alias}" for src, alias in COLUMNS.items())
    group = ", ".join(f"[{src}]" for src in COLUMNS)
    return (
        f"SELECT {select}, COUNT(*) AS NR_IMMATRICOLAZIONI "
        f"FROM [CO2Emission].[latest].[{source_table}] WHERE MS = '{country}' "
        f"GROUP BY {group} ORDER BY {group}"
    )


def fetch_rows(source_table: str, country: str, fetch: Fetcher = fetch_bytes) -> list[dict]:
    query = build_query(source_table, country)
    rows: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        params = urlencode({"query": query, "p": page, "nrOfHits": PAGE_SIZE})
        body, _ = fetch(f"{ENDPOINT}?{params}")
        try:
            payload = json.loads(body)
        except ValueError as error:  # the disruption page is HTML
            raise SourceUnavailableError("Discodata did not return JSON") from error
        if "results" not in payload:
            raise SourceUnavailableError(f"Discodata error: {str(payload)[:300]}")
        rows.extend(payload["results"])
        if len(payload["results"]) < PAGE_SIZE:
            return rows
    raise SourceUnavailableError(f"More than {MAX_PAGES} pages: refusing a truncated load")


def to_table(rows: list[dict], source_table: str, country: str, run_id: str, code: str) -> pa.Table:
    expected = [*COLUMNS.values(), "NR_IMMATRICOLAZIONI"]
    missing = set(expected) - set(rows[0])
    if missing:
        raise SourceUnavailableError(f"Discodata response without columns {sorted(missing)}")
    n = len(rows)
    data = {
        c: pa.array([None if r[c] is None else str(r[c]) for r in rows], pa.string())
        for c in expected
    }
    data["CD_TABELLA_ORIGINE"] = pa.array([source_table] * n, pa.string())
    data["CD_PAESE"] = pa.array([country] * n, pa.string())
    data["TS_CARICAMENTO"] = pa.array([datetime.now(UTC)] * n, pa.timestamp("us", tz="UTC"))
    data["CD_SORGENTE"] = pa.array([code] * n, pa.string())
    data["CD_RUN"] = pa.array([run_id] * n, pa.string())
    return pa.table(data)


def load(
    store: RawStore,
    run_id: str,
    source_table: str,
    country: str = "IT",
    fetch: Fetcher = fetch_bytes,
    source_code: str = "EEA",
    extraction_date: date | None = None,
) -> tuple[date, int, bool]:
    rows = fetch_rows(source_table, country, fetch)
    if not rows:
        raise SourceUnavailableError("Discodata returned no rows")
    day = extraction_date or datetime.now(UTC).date()
    content_hash = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    table = to_table(rows, source_table, country, run_id, source_code)
    return day, len(rows), store.append(TABLE, day, run_id, table, content_hash)
