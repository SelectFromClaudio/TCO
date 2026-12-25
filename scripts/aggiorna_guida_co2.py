"""Rebuild one edition of RF_VEICOLO_MIMIT from the MIMIT CO2 guide (PDF, CC BY 3.0).

Usage: uv run --group guida python scripts/aggiorna_guida_co2.py 2025 URL_OF_THE_PDF
Run it by hand once a year: it needs the network, so it is not part of CI. Other editions already
in the seed are kept. Nothing is written if a table does not look like what we expect. A vehicle
with unreadable numbers is kept with empty values: dbt quarantines it.
"""

import csv
import io
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from functools import partial
from pathlib import Path
from typing import NamedTuple

from tco.http import fetch_bytes

SEED = Path(__file__).resolve().parents[1] / "dbt/seeds/RF_VEICOLO_MIMIT.csv"
# Consumption and CO2 columns hold the highest declared value, the ones with MINIM the lowest.
VALUES = [
    "NR_CILINDRATA_CM3",
    "NR_CONSUMO_MINIMO_L100KM",
    "NR_CONSUMO_L100KM",
    "NR_CONSUMO_MINIMO_KWH100KM",
    "NR_CONSUMO_KWH100KM",
    "NR_EMISSIONE_CO2_MINIMA_GKM",
    "NR_EMISSIONE_CO2_GKM",
]
COLUMNS = [
    "CD_VEICOLO",
    "DE_MARCA",
    "DE_GAMMA",
    "DE_MODELLO",
    "DE_ALIMENTAZIONE",
    "CD_ALIMENTAZIONE",
    "CD_CARBURANTE",
    *VALUES,
    "NR_ANNO_EDIZIONE",
    "NR_PAGINA",
]
CC, L_MIN, L_MAX, KWH_MIN, KWH_MAX, CO2_MIN, CO2_MAX = VALUES
SKIP = ""  # a figure that we read but do not keep
COMBUSTION = {
    5: [CC, L_MIN, L_MAX, CO2_MIN, CO2_MAX],
    3: [CC, L_MAX, CO2_MAX],
}
PLUGIN = {
    7: [CC, KWH_MIN, KWH_MAX, L_MIN, L_MAX, CO2_MIN, CO2_MAX],
    5: [CC, KWH_MIN, KWH_MAX, L_MIN, L_MAX],  # no CO2 in the source
    4: [CC, KWH_MAX, L_MAX, CO2_MAX],
}
ELECTRIC = {
    5: [CC, KWH_MIN, KWH_MAX, CO2_MIN, CO2_MAX],
    4: [KWH_MIN, KWH_MAX, CO2_MIN, CO2_MAX],
    3: [CC, KWH_MIN, KWH_MAX],
    2: [KWH_MIN, KWH_MAX],
}
# LPG figures come first, petrol ones follow: checked against the header of every table.
BIFUEL = {
    9: [CC, L_MIN, L_MAX, SKIP, SKIP, CO2_MIN, CO2_MAX, SKIP, SKIP],
    7: [CC, L_MIN, L_MAX, SKIP, SKIP, CO2_MAX, SKIP],
}
NOT_HANDLED: dict[int, list[str]] = {}
# Fuel -> benefit category, fuel code, meaning of the figures by how many there are.
FUELS = {
    "BENZINA": ("ALTRA", "BENZINA", COMBUSTION),
    "GASOLIO": ("ALTRA", "GASOLIO", COMBUSTION),
    "IBRIDO BENZINA": ("ALTRA", "BENZINA", COMBUSTION),
    "IBRIDO GASOLIO": ("ALTRA", "GASOLIO", COMBUSTION),
    "BENZINA-GPL": ("ALTRA", "GPL", BIFUEL),
    "PLUG-IN BENZINA": ("PLUGIN", "BENZINA", PLUGIN),
    "PLUG-IN GASOLIO": ("PLUGIN", "GASOLIO", PLUGIN),
    "ELETTRICA": ("ELETTRICA", "", ELECTRIC),
    "ELETTRICA AUTONOMIA ESTESA": ("", "", NOT_HANDLED),
    "IDROGENO": ("", "", NOT_HANDLED),
}
BRANDS = {  # spelled like this in some headings of the 2025 edition
    "MERCEDS-BENZ": "MERCEDES-BENZ",
    "LAMBORGINI": "LAMBORGHINI",
    "FERRARI S.P.A": "FERRARI",
}
HEADING = re.compile(
    r"(Marca|Combustibile|Propulsione) *:(.*?)(?=(?:Combustibile|Propulsione) *:|$)"
)
# Headers are cut in pieces of all kinds: some have a word that no model has, the others are made
# only of these fragments.
HEADER_WORD = re.compile(r"cm3|100 ?k|g/km|wltp|ponderato|consumi|emission|cilind|energia", re.I)
HEADER_PIECES = re.compile(
    r"(modello|fsc|rata|a|i?co2?|-|\+|misto\)?|\)|m\)|elettrica|benzina|gasolio|gpl|min\*?|max\*?|"
    r"mi|ma|n|x|2)+",
    re.I,
)
FIGURE = re.compile(r"\d+(?:[.,]\d+)?|[-=/]")
LOOSE_ROW = re.compile(r"(.*[^\W\d].*?)((?: (?:\d+(?:[.,]\d+)?|[-=/])){3,})")

Row = list[str]  # non-empty cells, left to right


class Cell(NamedTuple):
    left: float
    top: float
    bottom: float
    text: str


class UnexpectedGuideError(ValueError):
    """The guide differs from what we expect: the seed is left untouched."""


def fuel_of(heading: str) -> str:
    text = heading.upper().replace(" ", "")
    if "IDROGENO" in text:
        return "IDROGENO"
    if "AUTONOMIAESTESA" in text:
        return "ELETTRICA AUTONOMIA ESTESA"
    if text in ("BENZINA", "GASOLIO", "ELETTRICA"):
        return text
    if text in ("GPL-BENZINA", "BENZINA-GPL"):
        return "BENZINA-GPL"
    hybrid = re.match(r"IBRIDO\((BENZINA|GASOLIO)[-–]ELETTRICO\)(ARICARICAESTERNA)?", text)
    if hybrid and (hybrid[2] or hybrid.end() == len(text)):
        return f"{'PLUG-IN' if hybrid[2] else 'IBRIDO'} {hybrid[1]}"
    raise UnexpectedGuideError(f"unknown fuel {heading!r}")


def is_header(cells: Row) -> bool:
    text = " ".join(cells)
    if HEADER_PIECES.fullmatch(text.replace(" ", "")):
        return True
    return bool(HEADER_WORD.search(text)) and not any(FIGURE.fullmatch(c) for c in cells[1:])


def figures(cells: Row) -> list[str]:
    """Split the cells that hold two figures; keep the unreadable ones as they are."""
    found: list[str] = []
    for cell in cells:
        cell = re.sub(r"(\d,) (\d)", r"\1\2", cell)  # a number cut by a line break
        parts = cell.split()
        if len(parts) > 1 and all(FIGURE.fullmatch(p) for p in parts):
            found += ["-"] if set(parts) == {"-"} else parts
        else:
            found.append(cell)
    return found


def number(text: str, column: str) -> str:
    if column == CC:
        text = text.replace(".", "")  # thousands separator
    text = text.replace(",", ".")
    return text if re.fullmatch(r"\d+(\.\d+)?", text) else ""


def vehicle(cells: Row, fuel: str) -> dict[str, str]:
    category, code, layouts = FUELS[fuel]
    values = dict.fromkeys(VALUES, "")
    found = figures(cells[1:])
    layout = layouts.get(len(found), [])
    if layouts is ELECTRIC and len(found) == 4 and not found[0][0].isdigit():
        layout = [CC, KWH_MIN, KWH_MAX, CO2_MAX]  # the engine size column is there, but empty
    for column, text in zip(layout, found, strict=False):
        if column != SKIP:
            values[column] = number(text, column)
    return {
        "DE_MODELLO": cells[0],
        "DE_ALIMENTAZIONE": fuel,
        "CD_ALIMENTAZIONE": category,
        "CD_CARBURANTE": code,
        **values,
    }


def parse(pages: Iterable[tuple[int, list[Row]]], edition: int) -> list[dict[str, str]]:
    """Turn the table rows of each page into seed rows."""
    brand = fuel = line = ""
    header = ""
    vehicles: list[dict[str, str]] = []
    for page, rows in pages:
        position = 0
        for cells in rows:
            text = " ".join(cells)
            headings = HEADING.findall(text)
            if headings:
                for kind, value in headings:
                    if kind == "Marca":
                        brand, fuel, line = value.strip().upper(), "", ""
                        brand = BRANDS.get(brand, brand)
                    else:
                        fuel, line, header = fuel_of(value), "", ""
                continue
            if is_header(cells):
                header += text.upper()
                continue
            where = f"page {page}: {cells}"
            if not brand or not fuel:
                raise UnexpectedGuideError(f"{where}: no maker or fuel")
            if all(FIGURE.fullmatch(p) for c in cells for p in c.split()):
                if re.search(r"\d", text):
                    raise UnexpectedGuideError(f"{where}: figures without a model")
                continue  # empty row
            if len(cells) == 1:
                line = text  # range title, valid for the models below
                continue
            if fuel == "BENZINA-GPL" and "GPL" not in header.split("BENZINA")[0]:
                raise UnexpectedGuideError(f"{where}: LPG is not the first fuel")
            position += 1
            vehicles.append(
                {
                    "CD_VEICOLO": f"{edition}-{page:03d}-{position:02d}",
                    "DE_MARCA": brand,
                    "DE_GAMMA": line,
                    "NR_ANNO_EDIZIONE": str(edition),
                    "NR_PAGINA": str(page),
                    **vehicle(cells, fuel),
                }
            )
    if not vehicles:
        raise UnexpectedGuideError("no vehicles found")
    return vehicles


def group_cells(cells: list[Cell], read: Callable[[float, float, float], str]) -> list[Row]:
    """Put the cells of a page in rows, by position.

    Three layouts need care: a row drawn as two tables side by side; one tall cell that lists
    the models of several rows, one per line; a model outside any cell. For the last one,
    `read(top, bottom, right)` returns the text on the left of the figures.
    """
    rows: list[list] = []  # top, bottom, cells
    for cell in sorted(cells, key=lambda c: (c.bottom - c.top, c.top)):
        inside = [r for r in rows if r[0] >= cell.top - 2 and r[1] <= cell.bottom + 2]
        lines = cell.text.split("\n")
        if len(inside) > 1 and any(FIGURE.fullmatch(c.text) for r in inside for c in r[2]):
            if len(lines) != len(inside):
                raise UnexpectedGuideError(f"{len(inside)} rows for the models {lines}")
            for row, line in zip(sorted(inside, key=lambda r: r[0]), lines, strict=True):
                row[2].append(cell._replace(text=line))
        elif len(inside) == 1:
            inside[0][2].append(cell)
        else:
            rows.append([cell.top, cell.bottom, [cell]])
    for top, bottom, found in rows:
        left = min(c.left for c in found)
        if all(FIGURE.fullmatch(c.text) for c in found) and (text := read(top, bottom, left)):
            found.append(Cell(0, top, bottom, text))
    return [
        [" ".join(c.text.split()) for c in sorted(row[2], key=lambda c: c.left)]
        for row in sorted(rows, key=lambda r: r[0])
    ]


def rows_outside(page, tables: list) -> list[Cell]:
    """A row without a border is outside the table: read it from its text line."""
    boxes = [t.bbox for t in tables]
    found = []
    for line in page.extract_text_lines(return_chars=False):
        middle = (line["top"] + line["bottom"]) / 2
        match = LOOSE_ROW.fullmatch(line["text"])
        if match and not any(top <= middle <= bottom for _, top, _, bottom in boxes):
            cells = [match[1], *match[2].split()]
            found += [Cell(i, line["top"], line["bottom"], c) for i, c in enumerate(cells)]
    return found


def text_on_left(page, top: float, bottom: float, right: float) -> str:
    return page.crop((0, top, right, bottom)).extract_text() if right > 1 else ""


def pdf_rows(pdf: bytes) -> Iterator[tuple[int, list[Row]]]:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(pdf)) as guide:
        started = False
        for page in guide.pages:
            started = started or "Marca:" in page.extract_text()
            if not started:
                continue  # introduction, before the first maker
            tables = page.find_tables()
            cells = rows_outside(page, tables) + [
                Cell(box[0], box[1], box[3], text)
                for table in tables
                for row, texts in zip(table.rows, table.extract(), strict=True)
                for box, text in zip(row.cells, texts, strict=True)
                if box and text and text.strip()
            ]
            try:
                yield page.page_number, group_cells(cells, partial(text_on_left, page))
            except UnexpectedGuideError as error:
                raise UnexpectedGuideError(f"page {page.page_number}: {error}") from error


def update(seed: Path, rows: list[dict[str, str]], edition: int) -> int:
    """Replace the rows of `edition`, keep the others. Return the new number of rows."""
    kept = []
    if seed.exists():
        with seed.open(encoding="utf-8", newline="") as f:
            kept = [r for r in csv.DictReader(f) if r["NR_ANNO_EDIZIONE"] != str(edition)]
    everything = sorted(kept + rows, key=lambda r: r["CD_VEICOLO"])
    with seed.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(everything)
    return len(everything)


def main() -> int:
    edition, url = int(sys.argv[1]), sys.argv[2]
    rows = parse(pdf_rows(fetch_bytes(url)[0]), edition)
    total = update(SEED, rows, edition)
    for fuel, count in sorted(Counter(r["DE_ALIMENTAZIONE"] for r in rows).items()):
        print(f"{fuel}: {count}")
    print(f"{edition}: {len(rows)} vehicles, seed now has {total} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
