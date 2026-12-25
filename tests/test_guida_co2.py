"""The yearly CO2 guide update, on invented tables: it must stop whenever a table looks wrong."""

import runpy
from pathlib import Path

import pytest

guide = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/aggiorna_guida_co2.py"))
parse, update, group_cells = guide["parse"], guide["update"], guide["group_cells"]
Cell, UnexpectedGuideError = guide["Cell"], guide["UnexpectedGuideError"]
HEADER = [["Modello", "Cilindrata (cm3)", "Consumi (WLTP)"], ["Mi", "n", "Max", "Min", "Max"]]


def table(fuel: str, *rows: list[str], header: list | None = None) -> list[dict[str, str]]:
    heading = [["Marca: PROVA"], [f"Combustibile: {fuel}"], *(header or HEADER)]
    return parse([(7, [*heading, *rows])], 2025)


def test_a_petrol_car_keeps_lowest_and_highest_values():
    (car,) = table("BENZINA", ["Uno", "1.199", "5,1", "6", "116", "137"])
    assert car == {
        "CD_VEICOLO": "2025-007-01",
        "DE_MARCA": "PROVA",
        "DE_GAMMA": "",
        "DE_MODELLO": "Uno",
        "DE_ALIMENTAZIONE": "BENZINA",
        "CD_ALIMENTAZIONE": "ALTRA",
        "CD_CARBURANTE": "BENZINA",
        "NR_CILINDRATA_CM3": "1199",
        "NR_CONSUMO_MINIMO_L100KM": "5.1",
        "NR_CONSUMO_L100KM": "6",
        "NR_CONSUMO_MINIMO_KWH100KM": "",
        "NR_CONSUMO_KWH100KM": "",
        "NR_EMISSIONE_CO2_MINIMA_GKM": "116",
        "NR_EMISSIONE_CO2_GKM": "137",
        "NR_ANNO_EDIZIONE": "2025",
        "NR_PAGINA": "7",
    }


@pytest.mark.parametrize(
    ("fuel", "cells", "litres", "kwh", "co2"),
    [
        ("IBRIDO (Gasolio – Elettrico)", ["1998", "5", "6", "130", "157"], "6", "", "157"),
        ("BENZINA", ["3855", "11,4", "258"], "11.4", "", "258"),
        ("BENZINA", ["1499", "7,20", "7,20", "173, 5", "173, 5"], "7.20", "", "173.5"),
        (
            "IBRIDO (Benzina – Elettrico) A RICARICA ESTERNA",
            ["1.991", "5,9 5,9", "9,7", "9,8", "220", "221"],
            "9.8",
            "5.9",
            "221",
        ),
        ("ELETTRICA", ["-", "14,1", "17,4", "-", "-"], "", "17.4", ""),
        ("ELETTRICA", ["15,6", "15,7", "0", "0"], "", "15.7", "0"),
        ("ELETTRICA", ["/", "9.6", "21.8", "0"], "", "21.8", "0"),
        ("ELETTRICA", ["15,1", "19,3"], "", "19.3", ""),
        ("BENZINA", ["1499", "n.d.", "6,1", "140", "141"], "6.1", "", "141"),
        ("BENZINA", ["1499", "6,0", "n.d.", "140", "141"], "", "", "141"),
    ],
)
def test_figures_go_to_the_right_column(fuel, cells, litres, kwh, co2):
    (car,) = table(fuel, ["Modello A", *cells])
    names = ("NR_CONSUMO_L100KM", "NR_CONSUMO_KWH100KM", "NR_EMISSIONE_CO2_GKM")
    assert tuple(car[n] for n in names) == (litres, kwh, co2)


def test_a_bifuel_car_uses_the_lpg_figures():
    row = ["Due", "998", "7", "7,5", "5", "5,5", "113", "121", "114", "125"]
    (car,) = table("BENZINA - GPL", row, header=[["Modello", "GPL", "Benzina"]])
    assert (car["CD_CARBURANTE"], car["NR_CONSUMO_L100KM"]) == ("GPL", "7.5")
    assert car["NR_EMISSIONE_CO2_GKM"] == "121"


def test_a_range_title_applies_until_the_next_maker():
    page = [["Marca: MERCEDS-BENZ"], ["Combustibile: BENZINA"], ["Classe G"]]
    page += [["G 1", "2999", "9", "10", "210", "230"], ["Marca: ALTRA"], ["Combustibile: GASOLIO"]]
    page += [["Tre", "1998", "5", "6", "131", "157"]]
    first, second = parse([(3, page)], 2025)
    assert (first["DE_MARCA"], first["DE_GAMMA"]) == ("MERCEDES-BENZ", "Classe G")
    assert (second["DE_GAMMA"], second["CD_VEICOLO"]) == ("", "2025-003-02")


@pytest.mark.parametrize(
    ("page", "message"),
    [
        ([["Marca: PROVA"], ["Combustibile: VAPORE"]], "unknown fuel"),
        ([["Marca: PROVA"], ["Uno", "999", "5", "6", "116", "137"]], "no maker or fuel"),
        ([["Marca: PROVA"], ["Combustibile: BENZINA"], ["999", "5", "6"]], "without a model"),
        (
            [
                ["Marca: PROVA"],
                ["Combustibile: BENZINA-GPL"],
                ["Modello", "Benzina", "GPL"],
                ["Uno", "999", "5", "6", "7", "8", "113", "121", "114", "125"],
            ],
            "LPG is not the first",
        ),
        ([], "no vehicles"),
    ],
)
def test_an_unexpected_table_is_refused(page, message):
    with pytest.raises(UnexpectedGuideError, match=message):
        parse([(1, page)], 2025)


def cells(top: float, *texts: str, left: float = 0) -> list:
    return [Cell(left + 10 * i, top, top + 10, t) for i, t in enumerate(texts)]


def test_side_by_side_tables_and_tall_model_cells_are_joined():
    figures = cells(0, "999", "5", left=50) + cells(10, "1199", "6", left=50)
    co2 = cells(0, "116", left=90) + cells(10, "137", left=90)
    models = [Cell(0, 0, 20, "Uno\nDue")]
    rows = group_cells(figures + co2 + models, lambda *_: "")
    assert rows == [["Uno", "999", "5", "116"], ["Due", "1199", "6", "137"]]
    with pytest.raises(UnexpectedGuideError, match="2 rows for the models"):
        group_cells(figures + [Cell(0, 0, 20, "Uno\nDue\nTre")], lambda *_: "")


def test_a_model_outside_the_grid_is_read_from_the_page():
    rows = group_cells(cells(0, "999", "5", left=50), lambda *_: "Uno")
    assert rows == [["Uno", "999", "5"]]


def test_updating_an_edition_keeps_the_others(tmp_path):
    seed = tmp_path / "seed.csv"
    rows = table("BENZINA", ["Uno", "999", "5", "6", "116", "137"])
    old = [{**r, "NR_ANNO_EDIZIONE": "2024", "CD_VEICOLO": "2024-001-01"} for r in rows]
    assert update(seed, old, 2024) == 1
    assert update(seed, rows, 2025) == update(seed, rows, 2025) == 2
