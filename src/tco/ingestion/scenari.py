"""User scenarios: a CSV file with prices, usage and pay, one row per scenario.

Values are kept as text in L0; typing and checks happen in dbt. The file must not contain
names: the scenario code is the only identifier.
"""

import csv
import hashlib
import io
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pyarrow as pa

from tco.storage import RawStore

TABLE = "T_UTENTE_SCENARIO"
SOURCE_CODE = "UTENTE"

COLUMNS = [
    "CD_SCENARIO",
    "NR_ANNO_IMPOSTA",
    "CD_REGIONE",
    "CD_VEICOLO",
    "CD_ALIMENTAZIONE",
    "CD_CARBURANTE",
    "NR_EMISSIONE_CO2_GKM",
    "NR_CONSUMO_L100KM",
    "NR_CONSUMO_KG100KM",
    "NR_CONSUMO_KWH100KM",
    "DT_ORDINE",
    "DT_CONCESSIONE",
    "DT_PRIMA_IMMATRICOLAZIONE",
    "FL_ACCESSORIO",
    "IM_CANONE_EUR",
    "IM_ALTRO_COSTO_IMPONIBILE_EUR",
    "IM_ALTRO_COSTO_ESENTE_EUR",
    "IM_COSTO_ACI_EUR_KM",
    "EK_ACI_MODELLO",
    "IM_PREZZO_CARBURANTE_EUR",
    "IM_PREZZO_ENERGIA_EUR_KWH",
    "NR_PERCORRENZA_KM",
    "NR_PERCORRENZA_PRIVATA_KM",
    "FL_CARBURANTE_PRIVATO_AZIENDA",
    "IM_RAL_EUR",
    "PC_CONTRIBUTO_DIPENDENTE",
    "FL_MASSIMALE",
    "FL_FIGLIO_CARICO",
    "IM_ALTRO_FRINGE_BENEFIT_EUR",
    "IM_TRATTENUTA_EUR",
    "PC_CONTRIBUTO_DATORE_MASSIMALE",
    "PC_CONTRIBUTO_DATORE_ALTRO",
]
# Added later: files written before they existed are still valid.
OPTIONAL = {"CD_VEICOLO", "EK_ACI_MODELLO"}


class InvalidScenarioFileError(ValueError):
    """The file does not have the expected structure: nothing is loaded."""


def parse(content: bytes) -> list[dict[str, str]]:
    text = content.decode("utf-8-sig")
    header = text.split("\n", 1)[0]
    reader = csv.DictReader(io.StringIO(text), delimiter=";" if ";" in header else ",")
    names = reader.fieldnames or []
    missing, unknown = (
        sorted(set(COLUMNS) - OPTIONAL - set(names)),
        sorted(set(names) - set(COLUMNS)),
    )
    if missing or unknown or len(names) != len(set(names)):
        raise InvalidScenarioFileError(f"missing columns {missing}, unknown columns {unknown}")
    rows = []
    for row in reader:
        # DictReader stores extra fields under None and missing ones as None values.
        if None in row or None in row.values():
            raise InvalidScenarioFileError(f"line {reader.line_num}: wrong number of fields")
        if any(value.strip() for value in row.values()):
            rows.append({c: row.get(c, "") for c in COLUMNS})
    if not rows:
        raise InvalidScenarioFileError("no scenarios in the file")
    return rows


def load(
    store: RawStore, run_id: str, content: bytes, extraction_date: date | None = None
) -> tuple[date, int, bool]:
    rows = parse(content)
    day = extraction_date or datetime.now(UTC).date()
    n = len(rows)
    data = {c: pa.array([r[c] for r in rows], pa.string()) for c in COLUMNS}
    data["TS_CARICAMENTO"] = pa.array([datetime.now(UTC)] * n, pa.timestamp("us", tz="UTC"))
    data["CD_SORGENTE"] = pa.array([SOURCE_CODE] * n, pa.string())
    data["CD_RUN"] = pa.array([run_id] * n, pa.string())
    content_hash = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    return day, n, store.append(TABLE, day, run_id, pa.table(data), content_hash)


def load_file(store: RawStore, run_id: str, path: Path) -> tuple[date, int, bool]:
    return load(store, run_id, path.read_bytes())
