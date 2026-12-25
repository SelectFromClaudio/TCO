"""INVENTED scenarios for tests, CI and `esempi/scenari.csv`. No value comes from a real offer.

Only the ACI and vehicle codes are real: they exercise the lookups in the seeds.
"""

import csv
import sys

from tco.ingestion.scenari import COLUMNS

BASE = {
    "NR_ANNO_IMPOSTA": "2026",
    "CD_REGIONE": "IT-25",
    "CD_ALIMENTAZIONE": "ALTRA",
    "CD_CARBURANTE": "BENZINA",
    "NR_EMISSIONE_CO2_GKM": "120",
    "NR_CONSUMO_L100KM": "6",
    "DT_ORDINE": "2025-11-10",
    "DT_CONCESSIONE": "2026-01-01",
    "DT_PRIMA_IMMATRICOLAZIONE": "2025-12-15",
    "FL_ACCESSORIO": "false",
    "IM_CANONE_EUR": "6000",
    "IM_ALTRO_COSTO_IMPONIBILE_EUR": "300",
    "IM_ALTRO_COSTO_ESENTE_EUR": "200",
    "IM_COSTO_ACI_EUR_KM": "0.50",
    "NR_PERCORRENZA_KM": "25000",
    "NR_PERCORRENZA_PRIVATA_KM": "8000",
    "FL_CARBURANTE_PRIVATO_AZIENDA": "true",
    "IM_RAL_EUR": "45000",
    "PC_CONTRIBUTO_DIPENDENTE": "9.19",
    "FL_MASSIMALE": "true",
    "FL_FIGLIO_CARICO": "false",
    "PC_CONTRIBUTO_DATORE_MASSIMALE": "24",
    "PC_CONTRIBUTO_DATORE_ALTRO": "5",
}
ELECTRIC = {
    "CD_ALIMENTAZIONE": "ELETTRICA",
    "CD_CARBURANTE": "",
    "NR_EMISSIONE_CO2_GKM": "0",
    "NR_CONSUMO_L100KM": "",
    "NR_CONSUMO_KWH100KM": "17",
    "IM_PREZZO_ENERGIA_EUR_KWH": "0.35",
}
PLUGIN = {
    "CD_ALIMENTAZIONE": "PLUGIN",
    "NR_EMISSIONE_CO2_GKM": "30",
    "NR_CONSUMO_L100KM": "2.5",
    "NR_CONSUMO_KWH100KM": "12",
    "IM_PREZZO_ENERGIA_EUR_KWH": "0.35",
}
# Filled by the vehicle code, so left empty in the file.
FROM_CODE = {
    "CD_ALIMENTAZIONE": "",
    "CD_CARBURANTE": "",
    "NR_EMISSIONE_CO2_GKM": "",
    "NR_CONSUMO_L100KM": "",
}
EXAMPLES = {
    "ESEMPIO_BENZINA": {},
    "ESEMPIO_ELETTRICA": ELECTRIC,
    "ESEMPIO_PLUGIN": {**PLUGIN, "IM_TRATTENUTA_EUR": "600"},
    "ESEMPIO_CODICE_ACI": {"IM_COSTO_ACI_EUR_KM": "", "EK_ACI_MODELLO": "31510"},
    "ESEMPIO_CODICE_VEICOLO": {**FROM_CODE, "CD_VEICOLO": "2025-078-08"},
}
VALID = {
    **EXAMPLES,
    # fringe benefit threshold: 7,500 EUR x 10% = 750 plus other benefits
    "SOGLIA_1000": {**ELECTRIC, "IM_ALTRO_FRINGE_BENEFIT_EUR": "250"},
    "SOGLIA_1001": {**ELECTRIC, "IM_ALTRO_FRINGE_BENEFIT_EUR": "251"},
    "SOGLIA_FIGLI": {
        **ELECTRIC,
        "IM_ALTRO_FRINGE_BENEFIT_EUR": "1250",
        "FL_FIGLIO_CARICO": "true",
    },
    "PREZZO_UTENTE": {"IM_PREZZO_CARBURANTE_EUR": "1,75", "FL_CARBURANTE_PRIVATO_AZIENDA": "false"},
    "METANO": {
        "CD_CARBURANTE": "METANO",
        "NR_CONSUMO_L100KM": "",
        "NR_CONSUMO_KG100KM": "4",
    },
    "CODICE_E_COSTO": {"IM_COSTO_ACI_EUR_KM": "0.60", "EK_ACI_MODELLO": "31510"},
    "VEICOLO_ELETTRICO": {
        **FROM_CODE,
        "CD_VEICOLO": "2025-079-17",
        "IM_PREZZO_ENERGIA_EUR_KWH": "0.35",
    },
    "VEICOLO_E_CONSUMO": {"CD_VEICOLO": "2025-078-08"},
    "VEICOLO_PREMIUM": {
        **FROM_CODE,
        "CD_VEICOLO": "2025-078-08",
        "CD_CARBURANTE": "BENZINA_SPECIALE",
        "IM_PREZZO_CARBURANTE_EUR": "1.95",
    },
    "RAL_BASSA": {"IM_RAL_EUR": "21500"},
    "RAL_CUNEO": {"IM_RAL_EUR": "36000"},
    "RAL_FASCIA": {"IM_RAL_EUR": "55000"},
    "RAL_MASSIMALE": {"IM_RAL_EUR": "121000"},
    "RAL_ALTA": {"IM_RAL_EUR": "150000", "FL_MASSIMALE": "false"},
    "REGIME_CO2": {
        "DT_ORDINE": "2023-01-10",
        "DT_CONCESSIONE": "2023-03-01",
        "DT_PRIMA_IMMATRICOLAZIONE": "2023-02-01",
        "FL_ACCESSORIO": "true",
    },
}
# Needs the EEA catalogue: rejected as an unknown vehicle when EEA is off.
EEA_ONLY = {"VEICOLO_EEA": {**FROM_CODE, "CD_VEICOLO": "EEA-624849EE15A8"}}
# Accepted as input, but no rule or price covers them: null results with a reason.
UNCOVERED = {
    "ANNO_2027": ({"NR_ANNO_IMPOSTA": "2027"}, "REGOLE_ANNO_NON_CARICATE"),
    "CONCESSA_2019": (
        {
            "DT_ORDINE": "2019-01-10",
            "DT_CONCESSIONE": "2019-03-01",
            "DT_PRIMA_IMMATRICOLAZIONE": "2019-02-01",
        },
        "FRINGE_BENEFIT_FUORI_AMBITO",
    ),
    "SENZA_PREZZO": (
        {"CD_CARBURANTE": "GNL", "NR_CONSUMO_L100KM": "", "NR_CONSUMO_KG100KM": "4"},
        "PREZZO_CARBURANTE_MANCANTE",
    ),
    "RAL_MINIMA": ({"IM_RAL_EUR": "14000"}, "REDDITO_NON_COPERTO"),
}
REJECTED = {
    "X_ILLEGGIBILE": ({"IM_CANONE_EUR": "1.234,50"}, "VALORE_NON_LEGGIBILE"),
    "X_FLAG": ({"FL_MASSIMALE": "forse"}, "VALORE_NON_LEGGIBILE"),
    "X_NAN": ({"IM_RAL_EUR": "nan"}, "VALORE_NON_LEGGIBILE"),
    "X_SENZA_RAL": ({"IM_RAL_EUR": ""}, "CAMPO_OBBLIGATORIO_MANCANTE"),
    "X_NEGATIVO": ({"IM_CANONE_EUR": "-1"}, "VALORE_NEGATIVO"),
    "X_PERCENTUALE": ({"PC_CONTRIBUTO_DATORE_ALTRO": "90"}, "PERCENTUALE_FUORI_INTERVALLO"),
    "X_REGIONE": ({"CD_REGIONE": "IT-99"}, "REGIONE_SCONOSCIUTA"),
    "X_ALIMENTAZIONE": ({"CD_ALIMENTAZIONE": "VAPORE"}, "ALIMENTAZIONE_SCONOSCIUTA"),
    "X_ACI_ASSENTE": ({"IM_COSTO_ACI_EUR_KM": ""}, "CAMPO_OBBLIGATORIO_MANCANTE"),
    "X_ACI_CODICE": ({"EK_ACI_MODELLO": "99999999"}, "MODELLO_ACI_SCONOSCIUTO"),
    "X_ACI_ANNO": (
        {"NR_ANNO_IMPOSTA": "2027", "EK_ACI_MODELLO": "31510"},
        "MODELLO_ACI_SCONOSCIUTO",
    ),
    "X_ACI_ELETTRICA": ({**ELECTRIC, "EK_ACI_MODELLO": "31510"}, "ALIMENTAZIONE_INCOERENTE"),
    "X_VEICOLO": ({**FROM_CODE, "CD_VEICOLO": "2025-999-01"}, "VEICOLO_SCONOSCIUTO"),
    # in the guide its lowest consumption is above the highest one
    "X_VEICOLO_SCARTATO": ({"CD_VEICOLO": "2025-060-09"}, "VEICOLO_SCONOSCIUTO"),
    "X_VEICOLO_ELETTRICO": ({**ELECTRIC, "CD_VEICOLO": "2025-078-08"}, "ALIMENTAZIONE_INCOERENTE"),
    "X_VEICOLO_GASOLIO": (
        {"CD_VEICOLO": "2025-078-08", "CD_CARBURANTE": "GASOLIO"},
        "CARBURANTE_INCOERENTE",
    ),
    "X_CARBURANTE": ({"CD_CARBURANTE": "CARBONE"}, "CARBURANTE_SCONOSCIUTO"),
    "X_KM": ({"NR_PERCORRENZA_PRIVATA_KM": "30000"}, "PERCORRENZA_INCOERENTE"),
    "X_DATE": ({"DT_CONCESSIONE": "2025-01-01"}, "DATE_INCOERENTI"),
    "X_SENZA_KWH": ({**ELECTRIC, "NR_CONSUMO_KWH100KM": ""}, "ENERGIA_ELETTRICA_MANCANTE"),
    "X_UNITA": ({"CD_CARBURANTE": "METANO"}, "CONSUMO_INCOERENTE"),
}
DUPLICATE = "X_DUPLICATO"


def row(code: str, changes: dict[str, str]) -> dict[str, str]:
    return {c: {"CD_SCENARIO": code, **BASE, **changes}.get(c, "") for c in COLUMNS}


def rows() -> list[dict[str, str]]:
    result = [row(code, changes) for code, changes in {**VALID, **EEA_ONLY}.items()]
    for group in (UNCOVERED, REJECTED):
        result += [row(code, changes) for code, (changes, _) in group.items()]
    return result + [row(DUPLICATE, {})] * 2


def to_csv(items: list[dict[str, str]], delimiter: str = ";") -> str:
    lines = [COLUMNS] + [[r[c] for c in COLUMNS] for r in items]
    return "".join(delimiter.join(line) + "\n" for line in lines)


if __name__ == "__main__":
    writer = csv.DictWriter(sys.stdout, COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(row(code, changes) for code, changes in EXAMPLES.items())
