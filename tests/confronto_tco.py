"""Independent check of MT_TCO_SCENARIO: recompute every scenario in Python, compare to the cent.

Usage: TCO_DUCKDB=... uv run python tests/confronto_tco.py   (after dbt build on the sample)
The 2026 rules are repeated here on purpose: the check must not read the dbt seeds.
"""

import math
import os
import sys

import duckdb
from scenari_campione import DUPLICATE, EEA_ONLY, REJECTED, UNCOVERED, VALID, row

# Cost per km printed in the Gazzetta Ufficiale (n. 297, 23/12/2025, S.O. 40), not in our seed.
GAZZETTA = {"31510": 0.4373}

# Copied by eye from pages 78 and 79 of the MIMIT guide; the EEA one is in tests/sample.py.
VEHICLES = {
    "2025-078-08": ("FIAT GRANDE PANDA LA PRIMA", "ALTRA", "BENZINA", "NR_CONSUMO_L100KM", "5.1"),
    "2025-079-17": ("FIAT GRANDE PANDA LA PRIMA", "ELETTRICA", "", "NR_CONSUMO_KWH100KM", "16.8"),
    "EEA-624849EE15A8": ("MARCA A MODELLO IBRIDO", "ALTRA", "BENZINA", "NR_CONSUMO_L100KM", "4.6"),
}


def number(text: str) -> float:
    return float(text.replace(",", ".") or 0)


def net_pay(gross: float, benefit: float, rate: float, ceiling: bool) -> float:
    base = gross + benefit
    capped = min(base, 122295) if ceiling else base
    contributions = capped * rate / 100 + (max(capped - 56224, 0) * 0.01 if rate < 10 else 0)
    income = base - contributions
    tax = 0.23 * min(income, 28000)
    tax += 0.33 * max(min(income, 50000) - 28000, 0) + 0.43 * max(income - 50000, 0)

    def ratio(value: float) -> float:
        return math.floor(value * 10000 + 1e-6) / 10000

    if income <= 28000:
        credit = 1910 + 1190 * ratio((28000 - income) / 13000)
    else:
        credit = 1910 * ratio(max(50000 - income, 0) / 22000)
    credit += 65 if 25000 < income <= 35000 else 0
    bonus = income * 0.048 if income <= 20000 else 0
    if 20000 < income <= 40000:
        credit += 1000 if income <= 32000 else 1000 * (40000 - income) / 8000
    return gross - contributions - max(tax - credit, 0) + bonus


def fill(s: dict[str, str]) -> dict[str, str]:
    """Empty fields come from the vehicle code; the ones typed by the user win."""
    if not s["CD_VEICOLO"]:
        return s
    _, category, fuel, column, consumption = VEHICLES[s["CD_VEICOLO"]]
    known = {"CD_ALIMENTAZIONE": category, "CD_CARBURANTE": fuel, column: consumption}
    return {**s, **{c: v for c, v in known.items() if not s[c]}}


def aci_cost(s: dict[str, str]) -> float:
    return number(s["IM_COSTO_ACI_EUR_KM"]) or GAZZETTA[s["EK_ACI_MODELLO"]]


def benefit_value(s: dict[str, str]) -> float:
    if s["DT_CONCESSIONE"] < "2025":  # sample case with 120 g/km
        share = 0.30
    else:
        share = {"ELETTRICA": 0.10, "PLUGIN": 0.20, "ALTRA": 0.50}[s["CD_ALIMENTAZIONE"]]
    value = aci_cost(s) * 15000 * share
    value *= 1.05 if s["FL_ACCESSORIO"] == "true" else 1
    return round(max(value - number(s["IM_TRATTENUTA_EUR"]), 0), 2)


def expected(s: dict[str, str], regional_price: float | None) -> dict[str, float]:
    other = number(s["IM_ALTRO_FRINGE_BENEFIT_EUR"])
    limit = 2000 if s["FL_FIGLIO_CARICO"] == "true" else 1000
    car = benefit_value(s)
    without = other if other > limit else 0
    with_car = other + car if other + car > limit else 0
    gross, rate = number(s["IM_RAL_EUR"]), number(s["PC_CONTRIBUTO_DIPENDENTE"])
    ceiling = s["FL_MASSIMALE"] == "true"
    withheld = number(s["IM_TRATTENUTA_EUR"])
    net_without = net_pay(gross, without, rate, ceiling)
    net_with = net_pay(gross, with_car, rate, ceiling) - withheld

    fuel_price = number(s["IM_PREZZO_CARBURANTE_EUR"]) or regional_price or 0
    fuel = number(s["NR_CONSUMO_L100KM"]) + number(s["NR_CONSUMO_KG100KM"])
    power = number(s["NR_CONSUMO_KWH100KM"]) * number(s["IM_PREZZO_ENERGIA_EUR_KWH"])
    per_km = (fuel * fuel_price + power) / 100
    company_pays_all = s["FL_CARBURANTE_PRIVATO_AZIENDA"] == "true"
    private_km = 0 if company_pays_all else number(s["NR_PERCORRENZA_PRIVATA_KM"])
    energy = per_km * (number(s["NR_PERCORRENZA_KM"]) - private_km) / 1.22
    taxable = number(s["IM_CANONE_EUR"]) + number(s["IM_ALTRO_COSTO_IMPONIBILE_EUR"]) + energy
    car_cost = taxable + number(s["IM_ALTRO_COSTO_ESENTE_EUR"]) + taxable * 0.22 * 0.6

    def employer(benefit: float) -> float:
        base = gross + benefit
        capped = min(base, 122295) if ceiling else base
        return (
            capped * number(s["PC_CONTRIBUTO_DATORE_MASSIMALE"])
            + base * number(s["PC_CONTRIBUTO_DATORE_ALTRO"])
        ) / 100

    contributions = employer(with_car) - employer(without)
    company = car_cost + contributions - withheld
    saving = (car_cost * 0.7 + contributions - withheld) * 0.24
    return {
        "IM_COSTO_ACI_EUR_KM": aci_cost(s),
        "IM_FRINGE_BENEFIT_EUR": car,
        "IM_FRINGE_IMPONIBILE_EUR": with_car - without,
        "IM_ENERGIA_AZIENDA_EUR": energy,
        "IM_IVA_INDETRAIBILE_EUR": taxable * 0.22 * 0.6,
        "IM_CONTRIBUTO_DATORE_EUR": contributions,
        "IM_COSTO_AZIENDA_EUR": company,
        "IM_RISPARMIO_IRES_EUR": saving,
        "IM_COSTO_AZIENDA_NETTO_EUR": company - saving,
        "IM_NETTO_SENZA_AUTO_EUR": net_without,
        "IM_NETTO_CON_AUTO_EUR": net_with,
        "IM_COSTO_DIPENDENTE_EUR": net_without - net_with,
        "IM_ENERGIA_DIPENDENTE_EUR": per_km * private_km,
        "IM_COSTO_DIPENDENTE_TOTALE_EUR": net_without - net_with + per_km * private_km,
    }


def main() -> int:
    db = duckdb.connect(os.environ["TCO_DUCKDB"], read_only=True)
    db.execute("select * from l3.MT_TCO_SCENARIO")
    names = [d[0] for d in db.description]
    mart = {r["CD_SCENARIO"]: r for r in (dict(zip(names, v, strict=True)) for v in db.fetchall())}
    prices = dict(
        db.execute(
            "select CD_CARBURANTE, arg_max(IM_PREZZO_MEDIO_EUR, NR_PREZZO_N) "
            "from l3.MT_PREZZO_CARBURANTE_REGIONE where CD_REGIONE = 'IT-25' group by 1"
        ).fetchall()
    )
    eea_on = db.execute("select max(CD_SORGENTE) from l3.DM_VEICOLO").fetchall() != [("MIMIT",)]
    valid = {**VALID, **EEA_ONLY} if eea_on else VALID
    errors, compared = [], 0
    for code, changes in valid.items():
        typed = row(code, changes)
        scenario = fill(typed)
        for column, value in expected(scenario, prices.get(scenario["CD_CARBURANTE"])).items():
            actual = mart.get(code, {}).get(column)
            compared += 1
            if actual is None or abs(actual - value) > (
                0.0051 if column != "IM_COSTO_ACI_EUR_KM" else 1e-9
            ):
                errors.append(f"{code} {column}: dbt {actual}, python {value:.4f}")
        origin = "UTENTE" if scenario["IM_COSTO_ACI_EUR_KM"] else "TABELLA"
        if mart.get(code, {}).get("CD_ORIGINE_COSTO_ACI") != origin:
            errors.append(f"{code}: ACI cost origin is not {origin}")
        vehicle = typed["CD_VEICOLO"]
        if typed["NR_CONSUMO_L100KM"] or typed["NR_CONSUMO_KG100KM"] or not vehicle:
            source = "UTENTE"
        else:
            source = "EEA_CAMPIONE" if vehicle.startswith("EEA") else "MIMIT"
        found = mart.get(code, {})
        if (found.get("CD_ORIGINE_CONSUMO"), found.get("DE_VEICOLO")) != (
            source,
            VEHICLES[vehicle][0] if vehicle else None,
        ):
            errors.append(f"{code}: wrong vehicle or consumption origin")
        if mart.get(code, {}).get("DE_MOTIVO_ESCLUSIONE"):
            errors.append(f"{code}: unexpected exclusion")
    for code, (_, reason) in UNCOVERED.items():
        found = mart.get(code, {}).get("DE_MOTIVO_ESCLUSIONE") or ""
        if reason not in found.split(", "):
            errors.append(f"{code}: reason {found!r}, expected {reason}")
    rejected = db.execute(
        "select CD_SCENARIO, DE_MOTIVO_SCARTO from l2.SC_ODS_UTENTE_SCENARIO order by 1"
    ).fetchall()
    wanted = [(c, r) for c, (_, r) in REJECTED.items()] + [(DUPLICATE, "SCENARIO_DUPLICATO")] * 2
    if not eea_on:
        wanted += [(code, "VEICOLO_SCONOSCIUTO") for code in EEA_ONLY]
    if rejected != sorted(wanted):
        errors.append(f"rejects differ: {set(rejected) ^ set(wanted)}")
    if set(mart) != set(valid) | set(UNCOVERED):
        errors.append(f"scenarios differ: {set(mart) ^ (set(valid) | set(UNCOVERED))}")
    print("\n".join(errors) or f"OK: {len(valid)} scenarios, {compared} values match to the cent")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
