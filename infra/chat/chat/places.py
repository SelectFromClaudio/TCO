"""Recognise the Italian provinces named in a question, by the name of their main town.

The model tends to replace a town with its region, which has another price. Aosta, Bolzano and
Trento are left out: there the province is the region.
"""

import re

PROVINCES = {
    "AG": "Agrigento", "AL": "Alessandria", "AN": "Ancona", "AP": "Ascoli Piceno|Ascoli",
    "AQ": "L'Aquila|Aquila", "AR": "Arezzo", "AT": "Asti", "AV": "Avellino", "BA": "Bari",
    "BG": "Bergamo", "BI": "Biella", "BL": "Belluno", "BN": "Benevento", "BO": "Bologna",
    "BR": "Brindisi", "BS": "Brescia", "BT": "Barletta-Andria-Trani|Barletta|Andria|Trani",
    "CA": "Cagliari", "CB": "Campobasso", "CE": "Caserta", "CH": "Chieti", "CL": "Caltanissetta",
    "CN": "Cuneo", "CO": "Como", "CR": "Cremona", "CS": "Cosenza", "CT": "Catania",
    "CZ": "Catanzaro", "EN": "Enna", "FC": "Forlì-Cesena|Forlì|Forli|Cesena", "FE": "Ferrara",
    "FG": "Foggia", "FI": "Firenze|Florence", "FM": "Fermo", "FR": "Frosinone",
    "GE": "Genova|Genoa", "GO": "Gorizia", "GR": "Grosseto", "IM": "Imperia", "IS": "Isernia",
    "KR": "Crotone", "LC": "Lecco", "LE": "Lecce", "LI": "Livorno|Leghorn", "LO": "Lodi",
    "LT": "Latina", "LU": "Lucca", "MB": "Monza e Brianza|Monza|Brianza", "MC": "Macerata",
    "ME": "Messina", "MI": "Milano|Milan", "MN": "Mantova|Mantua", "MO": "Modena",
    "MS": "Massa-Carrara|Massa Carrara|Carrara|Massa", "MT": "Matera", "NA": "Napoli|Naples",
    "NO": "Novara", "NU": "Nuoro", "OR": "Oristano", "PA": "Palermo", "PC": "Piacenza",
    "PD": "Padova|Padua", "PE": "Pescara", "PG": "Perugia", "PI": "Pisa", "PN": "Pordenone",
    "PO": "Prato", "PR": "Parma", "PT": "Pistoia", "PU": "Pesaro e Urbino|Pesaro|Urbino",
    "PV": "Pavia", "PZ": "Potenza", "RA": "Ravenna",
    "RC": "Reggio Calabria|Reggio di Calabria", "RE": "Reggio Emilia|Reggio nell'Emilia",
    "RG": "Ragusa", "RI": "Rieti", "RM": "Roma|Rome", "RN": "Rimini", "RO": "Rovigo",
    "SA": "Salerno", "SI": "Siena", "SO": "Sondrio", "SP": "La Spezia|Spezia",
    "SR": "Siracusa|Syracuse", "SS": "Sassari", "SU": "Sud Sardegna", "SV": "Savona",
    "TA": "Taranto", "TE": "Teramo", "TO": "Torino|Turin", "TP": "Trapani", "TR": "Terni",
    "TS": "Trieste", "TV": "Treviso", "UD": "Udine", "VA": "Varese",
    "VB": "Verbano-Cusio-Ossola|Verbania", "VC": "Vercelli", "VE": "Venezia|Venice",
    "VI": "Vicenza", "VR": "Verona", "VT": "Viterbo", "VV": "Vibo Valentia",
}  # fmt: skip
# Also common words ("potenza", "cuneo fiscale"): they count only after "a", "in", "provincia di".
AMBIGUOUS = {"CN", "FM", "LT", "LO", "MS", "PO", "PZ"}
BEFORE = r"(?:\b(?:a|ad|in|provincia di|province of)\s+)"
PATTERNS = {
    code: re.compile(
        rf"{BEFORE if code in AMBIGUOUS else ''}\b(?:{names})\b".replace("'", "['’]"), re.IGNORECASE
    )
    for code, names in PROVINCES.items()
}
PRICE_TABLES = re.compile(r"FT_PREZZO_CARBURANTE|MT_PREZZO_CARBURANTE_REGIONE", re.IGNORECASE)


def provinces(question: str) -> dict[str, str]:
    """Code and name, as written, of every province named in the question."""
    found = {}
    for code, pattern in PATTERNS.items():
        if match := pattern.search(question):
            name = re.sub(rf"^{BEFORE}", "", match.group(), flags=re.IGNORECASE)
            found[code] = name
    return found


def missing(sql: str, named: dict[str, str]) -> list[str]:
    """Provinces of the question that a query on prices does not use."""
    if not PRICE_TABLES.search(sql):
        return []
    return [code for code in named if not re.search(rf"'{code}'", sql, re.IGNORECASE)]
