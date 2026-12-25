"""AWS Lambda behind API Gateway: one question of the web page, one answer.

Request (JSON sent as text/plain, so that browsers need no preflight request):
    {"domanda": "...", "lingua": "it", "storia": [{"domanda", "risposta", "sql"}]}
Neither questions nor answers nor addresses are logged: only outcome, time and cost.
"""

import base64
import gzip
import json
import os
import shutil
import time
from pathlib import Path

import boto3
from botocore.config import Config

from .agent import ask, last_day, system_prompt
from .limits import LimitError, Limits
from .models import MODELS
from .sql import open_database

SECONDS = 24  # with one last slow query it still ends before API Gateway stops waiting, at 30
MAX_BODY = 10_000
MAX_QUESTION = 300
MAX_HISTORY = 2
REFRESH = 600  # seconds between two looks for newer data
STATUS = {"DOMANDA_NON_VALIDA": 400, "NON_DISPONIBILE": 503, "OCCUPATA": 503}

_region = os.environ.get("AWS_REGION", "eu-north-1")
# No automatic retries of the model: a second long wait would pass the time limit.
_bedrock = boto3.client(
    "bedrock-runtime",
    region_name=_region,
    config=Config(retries={"total_max_attempts": 1}, connect_timeout=3, read_timeout=12),
)
_quick = Config(retries={"total_max_attempts": 3}, connect_timeout=2, read_timeout=5)
_s3 = boto3.client("s3", region_name=_region, config=_quick)
_dynamo = boto3.client("dynamodb", region_name=_region, config=_quick)
_state: dict = {}


class RequestError(ValueError):
    pass


def parse(event: dict) -> tuple[str, str, list[dict]]:
    """Question, page language and earlier exchanges; anything unexpected is refused."""
    body = event.get("body") or ""
    if len(body) > MAX_BODY:
        raise RequestError
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    data = json.loads(body)
    question = " ".join(data["domanda"].split())
    if not 3 <= len(question) <= MAX_QUESTION:
        raise RequestError
    history = [
        {
            "domanda": str(item["domanda"])[:MAX_QUESTION],
            "risposta": str(item.get("risposta") or "")[:600],
            "sql": str(item.get("sql") or "")[:1500],
        }
        for item in list(data.get("storia") or [])[-MAX_HISTORY:]
    ]
    return question, "en" if data.get("lingua") == "en" else "it", history


def load() -> dict:
    """Database and instructions of the latest result, looked for again every ten minutes."""
    if _state and time.monotonic() - _state["checked"] < REFRESH:
        return _state
    bucket = os.environ["TCO_BUCKET"]

    def read(name: str):
        return _s3.get_object(Bucket=bucket, Key=f"pagina/{name}")["Body"]

    folder = json.loads(read("ultimo.json").read())["cartella"]
    if _state.get("folder") != folder:
        path = Path(f"/tmp/{folder.rsplit('/', 1)[-1]}.duckdb")
        with gzip.open(read(f"{folder}/tco.duckdb.gz")) as packed, path.open("wb") as plain:
            shutil.copyfileobj(packed, plain)
        guide = json.loads(read(f"{folder}/guida.json").read())
        database = open_database(path)
        system = system_prompt(database, guide)
        if _state:
            _state["database"].close()
            _state["path"].unlink(missing_ok=True)
        _state.update(folder=folder, path=path, database=database, system=system)
    _state["checked"] = time.monotonic()
    return _state


def respond(event: dict, log: dict) -> dict:
    deadline = time.monotonic() + SECONDS
    try:
        question, language, history = parse(event)
    except (ValueError, KeyError, TypeError, AttributeError):
        raise LimitError("DOMANDA_NON_VALIDA") from None
    model = MODELS[os.environ["TCO_MODELLO"]]
    limits = Limits(_dynamo, os.environ["TCO_TABELLA"])
    limits.visitor(event["requestContext"]["http"]["sourceIp"])
    state = load()
    booked = model.highest_cost()
    moment = limits.book(booked)
    # If ask() breaks, the booking stays: the real cost is unknown.
    answer = ask(
        _bedrock, model, state["system"], state["database"], question, history, language, deadline
    )
    # A failed call may have been charged even if no answer arrived.
    limits.settle(booked, booked if answer.failed else answer.cost, moment)
    log |= {
        "chiamate": answer.calls,
        "usd": round(answer.cost, 5),
        "correzioni": len(answer.errors),
    }
    if answer.failed:
        log["servizio"] = answer.failed
        raise LimitError("NON_DISPONIBILE")
    log["esito"] = answer.reason or ("RISPOSTA" if answer.text else "SOLO_TABELLA")
    result = answer.result
    return {
        "testo": answer.text,
        "motivo": answer.reason,
        "sql": answer.sql,
        "colonne": result.columns if result else [],
        "righe": result.rows if result else [],
        "tagliato": bool(result and result.truncated),
        "giorno": last_day(state["database"]).isoformat(),
    }


def handler(event: dict, _context: object) -> dict:
    start = time.monotonic()
    log: dict = {}
    status = 200
    try:
        body = respond(event, log)
    except LimitError as error:
        log["esito"] = str(error)
        status = STATUS.get(str(error), 429)
        body = {"errore": str(error)}
    except Exception as error:  # the message could hold a part of the question
        log |= {"esito": "ERRORE", "servizio": type(error).__name__}
        status, body = 503, {"errore": "NON_DISPONIBILE"}
    log["secondi"] = round(time.monotonic() - start, 1)
    print(json.dumps(log))
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", "cache-control": "no-store"},
        "body": json.dumps(body, ensure_ascii=False),
    }
