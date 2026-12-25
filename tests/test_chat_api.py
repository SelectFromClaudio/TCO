"""The chat service behind the page, with a simulated AWS and a fake model."""

import gzip
import importlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import boto3
import duckdb
import pytest
from moto import mock_aws
from test_chat import PRICE, FakeModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra/chat"))
from chat import limits  # noqa: E402
from chat.limits import LimitError, Limits  # noqa: E402

REGION = "eu-north-1"
NOW = datetime(2026, 12, 25, 10, 30, tzinfo=UTC)
ADDRESS = "203.0.113.7"


@pytest.fixture
def aws(monkeypatch):
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(name, "test")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with mock_aws():
        boto3.client("dynamodb", region_name=REGION).create_table(
            TableName="t",
            BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "chiave", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "chiave", "AttributeType": "S"}],
        )
        yield boto3.client("dynamodb", region_name=REGION)


def table(client) -> dict:
    items = client.scan(TableName="t")["Items"]
    return {item["chiave"]["S"]: int(item.get("valore", {}).get("N", 0)) for item in items}


def test_visitor_has_ten_questions_an_hour_and_no_address_is_kept(aws):
    counter = Limits(aws, "t")
    for _ in range(limits.QUESTIONS_PER_HOUR):
        counter.visitor(ADDRESS, NOW)
    with pytest.raises(LimitError, match="TROPPE_DOMANDE"):
        counter.visitor(ADDRESS, NOW)
    counter.visitor("203.0.113.8", NOW)
    counter.visitor(ADDRESS, NOW.replace(hour=11))
    assert ADDRESS not in str(aws.scan(TableName="t")["Items"])


def test_addresses_of_one_home_connection_count_together(aws):
    counter = Limits(aws, "t")
    for i in range(limits.QUESTIONS_PER_HOUR):
        counter.visitor(f"2001:db8:1:2::{i + 1}", NOW)
    with pytest.raises(LimitError, match="TROPPE_DOMANDE"):
        counter.visitor("2001:db8:1:2:ffff::1", NOW)


def test_spending_never_passes_the_day_limit(aws):
    counter = Limits(aws, "t")
    for _ in range(12):  # 12 x 0.04 = 0.48, the next one would pass 0.50
        counter.book(0.04, NOW)
    with pytest.raises(LimitError, match="TETTO_GIORNO"):
        counter.book(0.04, NOW)
    assert table(aws) == {"spesa#2026-12-25": 480_000, "spesa#2026-12": 480_000}


def test_month_limit(aws):
    counter = Limits(aws, "t")
    with pytest.raises(LimitError, match="TETTO_MESE"):
        for day in range(1, 32):
            for _ in range(5):
                counter.book(0.1, NOW.replace(day=day))
    assert table(aws)["spesa#2026-12"] == 5_000_000


def test_booking_is_replaced_by_the_real_cost(aws):
    counter = Limits(aws, "t")
    counter.settle(0.04, 0.0039, counter.book(0.04, NOW))
    assert table(aws) == {"spesa#2026-12-25": 3_900, "spesa#2026-12": 3_900}


@pytest.fixture
def service(aws, tmp_path, monkeypatch):
    path = tmp_path / "tco.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("create schema l3; create schema rf")
        con.execute("""create table l3.FT_PREZZO_CARBURANTE as
            select 1.8765 as IM_PREZZO_EUR, date '2026-12-24' as DT_RILEVAZIONE""")
    s3 = boto3.client("s3", region_name=REGION)
    s3.create_bucket(Bucket="tco-test", CreateBucketConfiguration={"LocationConstraint": REGION})
    for name, body in {
        "ultimo.json": json.dumps({"cartella": "esecuzioni/uno"}),
        "esecuzioni/uno/guida.json": "[]",
        "esecuzioni/uno/tco.duckdb.gz": gzip.compress(path.read_bytes()),
    }.items():
        s3.put_object(Bucket="tco-test", Key=f"pagina/{name}", Body=body)
    for name, value in {
        "TCO_BUCKET": "tco-test",
        "TCO_TABELLA": "t",
        "TCO_MODELLO": "qwen",
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("AWS_REGION", REGION)
    sys.modules.pop("chat.handler", None)
    module = importlib.import_module("chat.handler")
    monkeypatch.setattr(module, "system_prompt", lambda *_: "")
    return module


def call(service, monkeypatch, *answers, body=None):
    monkeypatch.setattr(service, "_bedrock", FakeModel(*answers))
    event = {
        "body": body or json.dumps({"domanda": "Quanto costa la benzina?", "lingua": "it"}),
        "requestContext": {"http": {"sourceIp": ADDRESS}},
    }
    response = service.handler(event, None)
    return response["statusCode"], json.loads(response["body"])


def test_answer(service, monkeypatch, aws, capsys):
    status, body = call(service, monkeypatch, {"sql": PRICE}, "Costa 1,877 euro.")
    assert status == 200 and body["testo"] == "Costa 1,877 euro." and body["sql"] == PRICE
    assert body["righe"] == [[1.8765, "2026-12-24"]] and body["giorno"] == "2026-12-24"
    assert 0 < table(aws)[f"spesa#{datetime.now(UTC):%Y-%m}"] < 3000  # only the real cost
    log = capsys.readouterr().out
    assert json.loads(log)["esito"] == "RISPOSTA"
    assert "benzina" not in log and "1,877" not in log and ADDRESS not in log


@pytest.mark.parametrize(
    "body",
    ["{", "[]", "null", '{"domanda": 3}', '{"domanda": "a"}', "x" * 20_000,
     json.dumps({"domanda": "a" * 301}), '{"domanda": "abc", "storia": [3]}',
     '{"domanda": "abc", "storia": 5}'],
)  # fmt: skip
def test_wrong_requests_never_reach_the_model(service, monkeypatch, body):
    assert call(service, monkeypatch, body=body) == (400, {"errore": "DOMANDA_NON_VALIDA"})


def test_failed_model_keeps_the_booking(service, monkeypatch, aws):
    status, body = call(service, monkeypatch, RuntimeError("Quanto costa la benzina?"))
    assert (status, body) == (503, {"errore": "NON_DISPONIBILE"})
    assert table(aws)[f"spesa#{datetime.now(UTC):%Y-%m}"] > 30_000


def test_spending_limit_stops_the_model(service, monkeypatch):
    monkeypatch.setattr(limits, "DAY_LIMIT", 0.01)
    assert call(service, monkeypatch) == (429, {"errore": "TETTO_GIORNO"})
