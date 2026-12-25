from datetime import date
from pathlib import Path

import pytest
from confronto_tco import net_pay
from scenari_campione import EXAMPLES, row, rows, to_csv

from tco.ingestion import scenari
from tco.storage import RawStore


def test_comma_and_semicolon_files_give_the_same_rows():
    items = [row("A", {})]
    comma = scenari.parse(to_csv(items, ",").encode())
    assert comma == scenari.parse(to_csv(items, ";").encode("utf-8-sig")) == items


@pytest.mark.parametrize(
    "content",
    [
        "CD_SCENARIO;SCONOSCIUTA\nA;1\n",
        to_csv([]),
        to_csv([row("A", {})]) + "B;solo due\n",
        to_csv([row("A", {})]).rstrip("\n") + ";di troppo\n",
    ],
)
def test_a_malformed_file_is_refused(content):
    with pytest.raises(scenari.InvalidScenarioFileError):
        scenari.parse(content.encode())


def test_a_file_without_the_optional_columns_is_still_valid():
    old = [c for c in scenari.COLUMNS if c not in scenari.OPTIONAL]
    item = row("A", {})
    text = ";".join(old) + "\n" + ";".join(item[c] for c in old) + "\n"
    assert scenari.parse(text.encode()) == [item]


def test_same_scenarios_are_loaded_once(tmp_path):
    store, content, day = RawStore(str(tmp_path)), to_csv(rows()).encode(), date(2026, 6, 1)
    assert scenari.load(store, "r1", content, day) == (day, len(rows()), True)
    assert scenari.load(store, "r2", content, day)[2] is False
    changed = to_csv([row("A", {"IM_CANONE_EUR": "1"})]).encode()
    assert scenari.load(store, "r3", changed, day)[2] is True


def test_the_published_example_matches_the_sample():
    path = Path(__file__).parents[1] / "esempi" / "scenari.csv"
    assert scenari.parse(path.read_bytes()) == [row(c, v) for c, v in EXAMPLES.items()]


@pytest.mark.parametrize(
    ("gross", "benefit", "rate", "ceiling", "net"),
    [
        (20000, 0, 0, False, 19002.21),
        (28000, 0, 0, False, 24535.00),
        (32000, 0, 0, False, 26867.57),
        (40000, 3750, 0, False, 28904.94),
        (60000, 0, 9.19, False, 38835.50),
        (130000, 0, 9.19, True, 75117.22),
    ],
)
def test_python_reference_matches_hand_computed_cases(gross, benefit, rate, ceiling, net):
    assert net_pay(gross, benefit, rate, ceiling) == pytest.approx(net, abs=0.0051)
