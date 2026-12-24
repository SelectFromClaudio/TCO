"""Rebuild one year of RF_COSTO_ACI from the ACI Open Data archive (CC BY 4.0).

Usage: uv run python scripts/aggiorna_costi_aci.py 2026 URL_OF_THE_ZIP
Run it by hand once a year: it needs the network, so it is not part of CI. Other years already
in the seed are kept. Nothing is written if the archive is not exactly what we expect.
"""

import csv
import io
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Iterator
from pathlib import Path

from tco.http import fetch_bytes

SEED = Path(__file__).resolve().parents[1] / "dbt/seeds/RF_COSTO_ACI.csv"
COLUMNS = [
    "EK_ACI_MODELLO",
    "DE_MARCA",
    "DE_MODELLO",
    "DE_ALIMENTAZIONE",
    "CD_ALIMENTAZIONE",
    "IM_COSTO_ACI_EUR_KM",
    "DT_VALIDITA_DA",
    "DT_VALIDITA_A",
]
# File name -> fuel; None means that the fuel is a heading inside the file.
FILES = {
    "BZ IN": "BENZINA",
    "BZ OUT": "BENZINA",
    "GA IN": "GASOLIO",
    "GA OUT": "GASOLIO",
    "IBR-BZ IN": "IBRIDO BENZINA",
    "IBR-BZ OUT": "IBRIDO BENZINA",
    "IBR-GA IN": "IBRIDO GASOLIO",
    "IBR-GA OUT": "IBRIDO GASOLIO",
    "ELETTR IN": "ELETTRICA",
    "ELETTR OUT": "ELETTRICA",
    "Plug-in IN": None,
    "Plug-in OUT": None,
    "BZ-GPL e IBR-BZ-GPL IN": None,
    "BZ-GPL-METANO OUT": None,
}
HEADINGS = {
    "PLUG-IN BENZINA": "PLUG-IN BENZINA",
    "PLUG-IN GASOLIO": "PLUG-IN GASOLIO",
    "BENZINA-GPL": "BENZINA-GPL",
    "IBRIDO BENZINA-GPL": "IBRIDO BENZINA-GPL",
    "BENZINA-METANO": "BENZINA-METANO",
    "METANO ESCUSIVO": "METANO",  # spelled like this in the source
    "METANO ESCLUSIVO": "METANO",
}
# Share of the yearly cost in the first benefit column, used to check cost and column order.
FIRST_SHARE = {"ELETTRICA": 0.10, "PLUGIN": 0.20, "ALTRA": 0.25}
TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
VALUE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}value"


class UnexpectedArchiveError(ValueError):
    """The archive differs from what we expect: the seed is left untouched."""


def sheet_rows(ods: bytes) -> Iterator[list[str]]:
    """First five cells of every row. Numbers come from the stored value, not the shown text."""
    root = ET.fromstring(zipfile.ZipFile(io.BytesIO(ods)).read("content.xml"))
    for row in root.iter(f"{TABLE}table-row"):
        cells: list[str] = []
        for cell in row:
            if cell.tag not in (f"{TABLE}table-cell", f"{TABLE}covered-table-cell"):
                continue
            text = cell.get(VALUE) or " ".join("".join(cell.itertext()).split())
            cells += [text] * min(int(cell.get(f"{TABLE}number-columns-repeated", "1")), 5)
        yield (cells + [""] * 5)[:5]


def category(fuel: str) -> str:
    if fuel == "ELETTRICA":
        return "ELETTRICA"
    return "PLUGIN" if fuel.startswith("PLUG-IN") else "ALTRA"


def parse(archive: bytes, year: int) -> tuple[list[dict[str, str]], list[str]]:
    """Return the seed rows and the models that the source lists without a code."""
    if not zipfile.is_zipfile(io.BytesIO(archive)):
        raise UnexpectedArchiveError("the answer is not a zip archive")
    models: dict[str, dict[str, str]] = {}
    without_code, seen = [], set()
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        for path in source.namelist():
            name = re.fullmatch(rf"Autoveicoli (.+) {year}\.ods", path.rsplit("/", 1)[-1])
            if not name:
                continue  # motorcycles and campers are out of scope
            if name[1] not in FILES:
                raise UnexpectedArchiveError(f"unknown file {path}")
            seen.add(name[1])
            fuel = FILES[name[1]]
            for code, make, model, cost, benefit in sheet_rows(source.read(path)):
                if not make:
                    if code and code not in HEADINGS:
                        raise UnexpectedArchiveError(f"{path}: unknown heading {code!r}")
                    fuel = HEADINGS.get(code, fuel)
                    continue
                if make == "Marca":
                    continue
                if fuel is None:
                    raise UnexpectedArchiveError(f"{path}: model before any heading")
                try:
                    price, expected = float(cost), float(benefit)
                except ValueError as error:
                    raise UnexpectedArchiveError(f"{path}: {make} {model}: {error}") from error
                # half a unit of the fourth decimal, over 15,000 km, is at most 0.19 EUR
                share = FIRST_SHARE[category(fuel)]
                if price <= 0 or abs(price * 15000 * share - expected) > 0.2:
                    raise UnexpectedArchiveError(f"{path}: {make} {model}: cost and benefit differ")
                if not code:
                    without_code.append(f"{make} {model}")
                    continue
                if not code.isdigit():
                    raise UnexpectedArchiveError(f"{path}: invalid code {code!r}")
                values = [code, make, model, fuel, category(fuel), f"{price:.4f}"]
                values += [f"{year}-01-01", f"{year}-12-31"]
                row = dict(zip(COLUMNS, values, strict=True))
                if models.setdefault(code, row) != row:
                    raise UnexpectedArchiveError(f"code {code} has two different rows")
    if seen != set(FILES):
        raise UnexpectedArchiveError(f"missing files: {sorted(set(FILES) - seen)}")
    return list(models.values()), without_code


def update(seed: Path, rows: list[dict[str, str]], year: int) -> int:
    """Replace the rows of `year`, keep the others. Return the new number of rows."""
    kept = []
    if seed.exists():
        with seed.open(encoding="utf-8", newline="") as f:
            kept = [r for r in csv.DictReader(f) if r["DT_VALIDITA_DA"] != f"{year}-01-01"]
    everything = sorted(kept + rows, key=lambda r: (r["DT_VALIDITA_DA"], int(r["EK_ACI_MODELLO"])))
    with seed.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(everything)
    return len(everything)


def main() -> int:
    year, url = int(sys.argv[1]), sys.argv[2]
    rows, without_code = parse(fetch_bytes(url)[0], year)
    total = update(SEED, rows, year)
    print(f"{year}: {len(rows)} models, seed now has {total} rows")
    for model in without_code:
        print(f"skipped, no code in the source: {model}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
