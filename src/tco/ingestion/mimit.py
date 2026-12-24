"""MIMIT fuel prices and station registry: daily files and quarterly archives.

L0 keeps each source line untouched, with the separator detected from the header.
Parsing happens in dbt, so a parsing fix never requires a new download.
"""

import hashlib
import re
import tarfile
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import pyarrow as pa

from tco.http import SourceUnavailableError, download, fetch_bytes
from tco.storage import RawStore

DAILY_URL = "https://www.mimit.gov.it/images/exportCSV/{name}.csv"
ARCHIVE_URL = (
    "https://opendatacarburanti.mise.gov.it/categorized/{name}/{year}/{year}_{quarter}_tr.tar.gz"
)
# Registry first: a load cut short must never leave prices without the stations of their period.
TABLES = {
    "anagrafica_impianti_attivi": "T_MIMIT_IMPIANTO",
    "prezzo_alle_8": "T_MIMIT_PREZZO_CARBURANTE",
}
FIRST_LINE = re.compile(r"^Estrazione del (\d{4}-\d{2}-\d{2})\s*$")


@dataclass(frozen=True)
class SourceFile:
    extraction_date: date
    separator: str
    lines: list[str]
    content_hash: str


def new_run_id() -> str:
    return f"{datetime.now(UTC):%Y%m%dT%H%M%S%f}_{uuid.uuid4().hex[:8]}"


def parse_file(content: bytes) -> SourceFile:
    """Read the extraction date and the separator; keep data lines as they are."""
    lines = content.decode("utf-8", errors="replace").split("\n")
    match = FIRST_LINE.match(lines[0].strip("\r\ufeff "))
    if not match or len(lines) < 3:
        raise SourceUnavailableError("MIMIT file without the 'Estrazione del' first line")
    header = lines[1].rstrip("\r")
    # Files before 2026-02-10 use ';', later ones use '|'.
    separator = next((s for s in ("|", ";") if s in header), None)
    if not header.startswith("idImpianto") or separator is None:
        raise SourceUnavailableError(f"Unexpected MIMIT header: {header[:200]!r}")
    return SourceFile(
        extraction_date=date.fromisoformat(match.group(1)),
        separator=separator,
        lines=[line.rstrip("\r") for line in lines[2:] if line.strip()],
        content_hash=hashlib.sha256(content).hexdigest(),
    )


def to_table(source: SourceFile, run_id: str, loaded_at: datetime) -> pa.Table:
    n = len(source.lines)
    return pa.table(
        {
            "NR_RIGA": pa.array(range(1, n + 1), pa.int32()),
            "DE_RIGA": pa.array(source.lines, pa.string()),
            "CD_SEPARATORE": pa.array([source.separator] * n, pa.string()),
            "TS_CARICAMENTO": pa.array([loaded_at] * n, pa.timestamp("us", tz="UTC")),
            "CD_SORGENTE": pa.array(["MIMIT"] * n, pa.string()),
            "CD_RUN": pa.array([run_id] * n, pa.string()),
        }
    )


def load_content(store: RawStore, name: str, content: bytes, run_id: str) -> tuple[date, int, bool]:
    source = parse_file(content)
    table = to_table(source, run_id, datetime.now(UTC))
    written = store.append(TABLES[name], source.extraction_date, run_id, table, source.content_hash)
    return source.extraction_date, len(source.lines), written


def load_daily(store: RawStore, run_id: str) -> Iterator[tuple[str, date, int, bool]]:
    for name in TABLES:
        content, _ = fetch_bytes(DAILY_URL.format(name=name))
        yield (name, *load_content(store, name, content, run_id))


def last_closed_quarter(today: date) -> tuple[int, int]:
    quarter = (today.month - 1) // 3
    return (today.year, quarter) if quarter else (today.year - 1, 4)


def load_quarter(
    store: RawStore, run_id: str, year: int, quarter: int, cache: Path
) -> Iterator[tuple[str, date, int, bool]]:
    """Every daily price file of a quarter, plus its first and last station registry.

    Both archives are downloaded first: if one is not published yet, nothing is loaded.
    """
    for name in TABLES:
        url = ARCHIVE_URL.format(name=name, year=year, quarter=quarter)
        download(url, cache / f"{name}_{year}_{quarter}.tar.gz")
    for name in TABLES:
        edges_only = name == "anagrafica_impianti_attivi"
        yield from load_archive(store, run_id, name, year, quarter, cache, edges_only)


def quarter_marker(store: RawStore, year: int, quarter: int, cache: Path) -> Path:
    """File that records a completed load, one per destination: local folder and S3 differ."""
    root = hashlib.sha256(store.base.encode()).hexdigest()[:8]
    return cache / f"{year}_{quarter}_{root}.loaded"


def load_archive(
    store: RawStore, run_id: str, name: str, year: int, quarter: int, cache: Path, edges_only: bool
) -> Iterator[tuple[str, date, int, bool]]:
    """Load a quarterly archive. `edges_only` keeps just its first and last day."""
    url = ARCHIVE_URL.format(name=name, year=year, quarter=quarter)
    archive = download(url, cache / f"{name}_{year}_{quarter}.tar.gz")
    with tarfile.open(archive) as tar:
        members = sorted((m for m in tar if m.name.endswith(".csv")), key=lambda m: m.name)
        for member in dict.fromkeys((members[0], members[-1])) if edges_only else members:
            handle = tar.extractfile(member)
            if handle is not None:
                yield (name, *load_content(store, name, handle.read(), run_id))
