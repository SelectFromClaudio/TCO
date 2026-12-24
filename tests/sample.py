"""SYNTHETIC sample for tests and CI. Station names, makes and values are invented."""

import json
import sys
from datetime import date

from scenari_campione import rows, to_csv

from tco.ingestion import eea, mimit, scenari
from tco.storage import RawStore

DAY = date(2026, 6, 1)
PROVINCES = ["NA", "MI", "BZ", "RM"]


def mimit_files(separator: str = "|", day: date = DAY) -> dict[str, bytes]:
    s = separator
    prices, stations = [], []
    for i in range(100):
        name = "IMPIANTO | PROVA" if i == 0 and s == "|" else f"IMPIANTO {i}"
        owner = "GESTORE | PROVA" if i == 1 and s == "|" else "GESTORE"
        kind = "Autostradale" if i % 20 == 0 else "Stradale"
        province = PROVINCES[i % 4]
        fields = [i, owner, "Marchio", kind, name, "VIA PROVA 1", "COMUNE", province, 45.1, 9.2]
        stations.append(s.join(map(str, fields)))
        for fuel, price, is_self in [
            ("Benzina", 1.80 + i / 1000, 1),
            ("Gasolio", 1.70 + i / 1000, 1),
            ("GPL", 0.75, 0),
            ("Metano", 1.50, 0),
        ]:
            price = 8.888 if (i, fuel) == (0, "Metano") else price
            row = [str(i), fuel, f"{price:.3f}", str(is_self), "31/05/2026 20:00:00"]
            prices.append(s.join(row))
    first = f"Estrazione del {day.isoformat()}"
    registry_header = s.join(
        ["idImpianto", "Gestore", "Bandiera", "Tipo Impianto", "Nome Impianto", "Indirizzo"]
        + ["Comune", "Provincia", "Latitudine", "Longitudine"]
    )
    price_header = s.join(["idImpianto", "descCarburante", "prezzo", "isSelf", "dtComu"])
    return {
        "prezzo_alle_8": "\n".join([first, price_header, *prices, ""]).encode(),
        "anagrafica_impianti_attivi": "\n".join([first, registry_header, *stations, ""]).encode(),
    }


def eea_rows() -> list[dict]:
    keys = [*eea.COLUMNS.values(), "NR_IMMATRICOLAZIONI"]
    values = [
        ("MARCA A", "MODELLO BENZINA", "petrol", "M", 999, 74, 120, 5.3, None, None, 900),
        ("MARCA A", "MODELLO IBRIDO", "petrol", "H", 1798, 103, 105, 4.6, None, None, 400),
        ("MARCA B", "MODELLO DIESEL", "diesel", "M", 1968, 110, 130, 5.0, None, None, 300),
        ("MARCA B", "MODELLO GPL", "lpg", "B", 999, 74, 110, 6.8, None, None, 200),
        ("MARCA C", "MODELLO ELETTRICO", "electric", "E", None, 150, 0, None, 160, 420, 250),
        ("MARCA C", "MODELLO PLUGIN", "petrol/electric", "P", 1498, 150, 30, 1.3, 170, 60, 100),
        ("MARCA C", "SENZA CONSUMO", "petrol", "M", 999, 74, 120, None, None, None, 1),
    ]
    return [dict(zip(keys, v, strict=True)) for v in values]


def fake_discodata(_url: str) -> tuple[bytes, str]:
    return json.dumps({"results": eea_rows()}).encode(), "application/json"


def write_sample(root: str) -> None:
    store = RawStore(f"{root}/raw")
    run_id = mimit.new_run_id()
    for name, content in mimit_files().items():
        mimit.load_content(store, name, content, run_id)
    eea.load(
        store,
        run_id,
        "campione",
        fetch=fake_discodata,
        source_code="EEA_CAMPIONE",
        extraction_date=DAY,
    )
    scenari.load(store, run_id, to_csv(rows()).encode(), DAY)


if __name__ == "__main__":
    write_sample(sys.argv[1])
