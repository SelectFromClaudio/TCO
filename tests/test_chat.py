import sys
import time
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra/chat"))
from chat import sql as guarded  # noqa: E402
from chat.agent import Model, _plain_text, ask, language, unknown_numbers  # noqa: E402
from chat.places import missing, provinces  # noqa: E402
from chat.sql import MAX_ROWS, QueryError, Result, open_database, run  # noqa: E402

MODEL = Model("fake", 1, 2)
PRICE = "select IM_PREZZO_EUR, DT_RILEVAZIONE from l3.FT_PREZZO_CARBURANTE"


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "chat.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("create schema l3; create schema rf")
        con.execute("""create table l3.FT_PREZZO_CARBURANTE as
            select 1.8765 as IM_PREZZO_EUR, date '2026-12-24' as DT_RILEVAZIONE,
                'RM' as CD_PROVINCIA""")
        con.execute("""create table rf.RF_SCAGLIONE_IRPEF as
            select * from (values (0, 23), (28000, 33)) t (IM_REDDITO_OLTRE_EUR, PC_IRPEF)""")
    return open_database(path)


class FakeModel:
    """Gives the prepared answers in order and keeps what it was asked."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def converse(self, **request):
        self.requests.append([*request["messages"]])
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        part = {"text": answer}
        if isinstance(answer, dict):
            name = "interroga" if "sql" in answer else "rifiuta"
            part = {"toolUse": {"toolUseId": "1", "name": name, "input": answer}}
        usage = {"inputTokens": 1000, "outputTokens": 500}
        return {"output": {"message": {"role": "assistant", "content": [part]}}, "usage": usage}

    def last_message(self) -> str:
        return str(self.requests[-1][-1])


@pytest.mark.parametrize(
    "query",
    [
        "select 1; select 2",
        "create table x (a int)",
        "delete from l3.FT_PREZZO_CARBURANTE",
        "select * from read_csv('/etc/passwd')",
        "select * from read_text('/proc/self/environ')",
        "select * from 'https://example.com/a.parquet'",
        "attach '/tmp/other.db'",
        "copy (select 1) to '/tmp/out'",
        "set threads = 9",
        "install httpfs",
        "pragma database_list",
        "",
        "select 1" + " " * 5000,
    ],
)
def test_only_one_select_on_the_database(database, query):
    with pytest.raises(QueryError):
        run(database, query)


def test_endless_query_is_stopped(database, monkeypatch):
    monkeypatch.setattr(guarded, "MAX_SECONDS", 0.2)
    with pytest.raises(QueryError, match="stopped"):
        run(database, "select count(*) from range(100000000000) a, range(1000) b")
    assert run(database, "select 1").rows == [[1]]


def test_rows_are_limited(database):
    result = run(database, "select * from range(1000)")
    assert len(result.rows) == MAX_ROWS and result.truncated


def test_answer_with_table_query_and_cost(database):
    model = FakeModel({"sql": PRICE}, "Costa **1,877** euro al 24 dicembre 2026.")
    answer = ask(model, MODEL, "", database, "Quanto costa?")
    assert answer.text == "Costa 1,877 euro al 24 dicembre 2026."
    assert answer.result.rows == [[1.8765, "2026-12-24"]] and answer.sql == PRICE
    assert answer.calls == 2 and answer.cost == pytest.approx(2 * (1000 + 2 * 500) / 1e6)


def test_invented_number_is_never_shown(database):
    model = FakeModel({"sql": PRICE}, "Costa 1,95 euro.", "Costa 1,95 euro.")
    answer = ask(model, MODEL, "", database, "Quanto costa?")
    assert answer.text is None and answer.result.rows


def test_text_without_a_query_is_never_shown(database):
    answer = ask(FakeModel("Ciao!", "Ciao!"), MODEL, "", database, "Ciao")
    assert answer.text is None and answer.reason == "FUORI_TEMA"


def test_empty_text_after_a_query_is_asked_again(database):
    model = FakeModel({"sql": PRICE}, "", "Costa 1,877 euro.")
    assert ask(model, MODEL, "", database, "Quanto costa?").text == "Costa 1,877 euro."


def test_refusals(database):
    assert ask(FakeModel({"motivo": "CANONE"}), MODEL, "", database, "?").reason == "CANONE"
    assert ask(FakeModel({"motivo": "???"}), MODEL, "", database, "?").reason == "FUORI_TEMA"


def test_missing_data_needs_a_search(database):
    absent = {"motivo": "DATO_ASSENTE"}
    model = FakeModel(absent, {"sql": PRICE + " where false"}, absent)
    answer = ask(model, MODEL, "", database, "Quanto costava nel 2019?")
    assert answer.reason == "DATO_ASSENTE" and answer.calls == 3


def test_town_is_not_replaced_by_its_region(database):
    wrong = "select 2 as X from l3.FT_PREZZO_CARBURANTE where 'Lazio' = 'Lazio'"
    right = PRICE + " where CD_PROVINCIA = 'RM'"
    model = FakeModel({"sql": wrong}, {"sql": right}, "1.877 euros in Rome.")
    answer = ask(model, MODEL, "", database, "What does petrol cost in Rome?")
    assert answer.sql == right and "RM" in answer.errors[0]


def test_income_bands_are_read_whole(database):
    table = "select * from rf.RF_SCAGLIONE_IRPEF"
    model = FakeModel(
        {"sql": f"{table} where IM_REDDITO_OLTRE_EUR < 28000"}, {"sql": table}, "Il 33%."
    )
    answer = ask(model, MODEL, "", database, "Aliquota oltre 28.000 euro?")
    assert answer.text == "Il 33%." and len(answer.result.rows) == 2


def test_endless_dialogue_is_stopped(database):
    model = FakeModel(*[{"sql": "select broken"}] * 20)
    answer = ask(model, MODEL, "", database, "?")
    assert answer.calls == 6 and answer.text is None


def test_failed_queries_are_not_offtopic(database):
    model = FakeModel(*[{"sql": "select broken"}] * 6)
    answer = ask(model, MODEL, "", database, "Quanto costa il diesel in Umbria?")
    assert answer.text is None
    assert answer.reason == "NON_RIUSCITA"
    assert answer.calls == 6


def test_cost_is_kept_when_the_service_fails(database):
    answer = ask(FakeModel({"sql": PRICE}, TimeoutError()), MODEL, "", database, "?")
    assert answer.failed == "TimeoutError" and answer.cost > 0


def test_numbers_in_both_languages():
    result = [("", Result(["x"], [[15000, 1.8765, "2,0 / 150 kW"]], False))]
    assert not unknown_numbers("15.000 km, 1,877 euro, 150 kW", "", result)
    assert not unknown_numbers("15,000 km, 1.877 euros, 2.0", "", result)
    assert unknown_numbers("1,87 euro", "", result) == [1.87]


def test_language():
    assert language("What is the price of petrol?") == "en"
    assert language("Quanto costa il gasolio?", "en") == "it"
    assert language("GPL?", "en") == "en"


def test_provinces():
    assert provinces("Diesel in Rome or milan") == {"MI": "milan", "RM": "Rome"}
    assert provinces("cuneo fiscale e potenza di 100 kW, Alfa Romeo") == {}
    assert provinces("benzina a Cuneo e all’Aquila") == {"AQ": "Aquila", "CN": "Cuneo"}
    assert missing("select * from l3.MT_PREZZO_CARBURANTE_REGIONE", {"RM": "Roma"}) == ["RM"]
    assert missing("select * from rf.RF_COSTO_ACI", {"RM": "Roma"}) == []


def test_no_call_starts_without_time(database):
    answer = ask(FakeModel(), MODEL, "", database, "Quanto?", deadline=time.monotonic() + 5)
    assert answer.calls == 0 and answer.text is None and answer.cost == 0


def test_markdown_is_dropped_with_its_tables():
    assert _plain_text("**Costa** 2 euro.\n\n| PREZZO |\n|---:|\n| 2 |") == "Costa 2 euro."
    assert _plain_text("# Titolo\nA | B") == "Titolo\nA | B"
