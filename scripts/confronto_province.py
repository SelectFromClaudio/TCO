"""Compare RF_PROVINCIA with the official ISTAT list (SITUAS, report 64). Exit 1 on differences.

Uses the public API that SITUAS documents in its "Dettaglio API" page. ISTAT data is only
compared, never stored. Run it by hand: it needs the network, so it is not part of CI.
"""

import csv
import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path

URL = "https://situas-servizi.istat.it/publish/reportspooljson?pfun=64&pdata={:%d/%m/%Y}"
SEED = Path(__file__).resolve().parents[1] / "dbt/seeds/RF_PROVINCIA.csv"
# ISTAT lists Trento and Bolzano under one region; ISO 3166-2 and MIMIT keep them apart.
AUTONOMOUS = {
    "TN": "Provincia autonoma di Trento",
    "BZ": "Provincia autonoma di Bolzano",
}


def region_key(name: str) -> str:
    """Drop the bilingual part and punctuation: `Valle d'Aosta/Vallée d'Aoste` -> `valledaosta`."""
    return "".join(c for c in name.split("/")[0].lower() if c.isalnum())


def differences(seed: dict[str, str], official: dict[str, str]) -> list[str]:
    """Describe every province that is missing, extra or in another region."""
    found = [f"missing in seed: {p} ({official[p]})" for p in sorted(official.keys() - seed.keys())]
    found += [f"not in ISTAT: {p} ({seed[p]})" for p in sorted(seed.keys() - official.keys())]
    for p in sorted(seed.keys() & official.keys()):
        expected = AUTONOMOUS.get(p, official[p])
        if region_key(seed[p]) != region_key(expected):
            found.append(f"region differs: {p} seed={seed[p]} ISTAT={expected}")
    return found


def main() -> int:
    day = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
    with SEED.open(encoding="utf-8", newline="") as f:
        seed = {r["CD_PROVINCIA"]: r["DE_REGIONE"] for r in csv.DictReader(f)}
    with urllib.request.urlopen(URL.format(day), timeout=60) as response:
        rows = json.load(response)["resultset"]
    official = {r["SIGLA_AUTOMOBILISTICA"]: r["DEN_REG"] for r in rows}
    if len(official) < 100:
        sys.exit(f"Unexpected ISTAT answer: {len(official)} provinces")
    found = differences(seed, official)
    print(f"{day}: ISTAT {len(official)} provinces, seed {len(seed)}")
    print("\n".join(found) or "OK: same provinces and regions")
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
