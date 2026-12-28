import json
import os
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import assembla_pagina
import botocore.session
import dati_da_aws
import esporta_pagina
import pyarrow as pa
import pytest

from tco.storage import RawStore

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra/lambda"))
import handler as job  # noqa: E402

FILES = {"prezzi.json": json.dumps({"giorni": ["2026-06-01"]}), "tco.duckdb.gz": "db"}


def store(root):
    return RawStore(f"{root}/raw")


@pytest.fixture
def commands(tmp_path, monkeypatch):
    """Run the handler on local folders, with a fake job that only writes its files."""
    seen = []

    def fake(command, cwd, env, check):
        seen.append((command, env))
        output = Path(command[4])
        output.mkdir()
        for name, text in FILES.items():
            (output / name).write_text(text)
        if "--da-zero" not in command:
            store(job.NEW_L0).append(
                "T_MIMIT_IMPIANTO", date(2026, 6, 1), "run", pa.table({"A": [1]}), "same"
            )

    for name in ("PROJECT", "HOME"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(job, name, tmp_path / name)
    monkeypatch.setattr(job, "WORK", tmp_path / "work")
    monkeypatch.setattr(job, "NEW_L0", tmp_path / "work/l0")
    monkeypatch.setattr(job.subprocess, "run", fake)
    monkeypatch.setenv("TCO_DATI", str(tmp_path / "l0"))
    monkeypatch.setenv("TCO_SITO", "https://example.com")
    monkeypatch.setenv("TCO_COMMIT", "abc")
    return seen


def test_first_run_starts_from_the_site_then_from_the_last_result(commands, tmp_path):
    first = job.handler({"richiesta": "1"}, None)
    second = job.handler(None, None)
    assert "--sito" in commands[0][0] and "--storico" in commands[1][0]
    assert first["cartella"] != second["cartella"]
    latest = json.loads((tmp_path / "l0/pagina/ultimo.json").read_text())
    assert latest == second
    # The outcome of a run survives the runs that follow.
    assert json.loads((tmp_path / "l0/pagina/esecuzioni/1.json").read_text()) == first
    for name, text in FILES.items():
        assert (tmp_path / "l0/pagina" / second["cartella"] / name).read_text() == text


def test_original_files_reach_l0_once(commands, tmp_path):
    job.handler(None, None)
    job.handler(None, None)
    assert commands[0][1]["TCO_DATI"] == str(tmp_path / "work/l0")
    files = [p for p in (tmp_path / "l0/raw").rglob("*") if p.is_file()]
    assert [p.name for p in files] == ["run.parquet"]
    assert store(tmp_path / "l0").latest_hash("T_MIMIT_IMPIANTO", date(2026, 6, 1)) == "same"


def test_expired_result_falls_back_to_the_site(commands, tmp_path):
    result = job.handler(None, None)
    (tmp_path / "l0/pagina" / result["cartella"] / "prezzi.json").unlink()
    job.handler(None, None)
    assert "--sito" in commands[1][0]


def test_scenarios_are_never_computed(commands):
    job.handler({"da_zero": True}, None)
    command, env = commands[0]
    assert env["TCO_SCENARI_ATTIVI"] == "false"
    assert "--da-zero" in command and "--solo-dati" in command
    assert env["TCO_DATI"] == os.environ["TCO_DATI"]  # the whole L0


def test_failure_leaves_the_last_result_in_place(commands, tmp_path, monkeypatch):
    good = job.handler(None, None)

    def broken(*_args, **_kwargs):
        raise subprocess.CalledProcessError(2, "uv")

    monkeypatch.setattr(job.subprocess, "run", broken)
    with pytest.raises(subprocess.CalledProcessError):
        job.handler({"richiesta": "2"}, None)
    folder = tmp_path / "l0/pagina"
    assert json.loads((folder / "ultimo.json").read_text()) == good
    failed = json.loads((folder / "esecuzioni/2.json").read_text())
    assert (failed["richiesta"], failed["errore"]) == ("2", "CalledProcessError")


@pytest.mark.parametrize(
    ("created", "commit", "expected"),
    [
        ("2026-06-02T08:16:00+00:00", "abc", True),
        ("2026-06-01T22:30:00+00:00", "abc", True),  # 00:30 of June 2 in Rome
        ("2026-06-01T08:16:00+00:00", "abc", False),
        ("2026-06-02T08:16:00+00:00", "old", False),
    ],
)
def test_only_results_of_today_and_of_this_commit_are_current(created, commit, expected):
    now = datetime(2026, 6, 2, 10, 37, tzinfo=dati_da_aws.ROME)
    assert dati_da_aws.is_current({"creato": created, "commit": commit}, "abc", now) is expected
    assert not dati_da_aws.is_current(None, "abc", now)


def test_failed_function_stops_the_publication(monkeypatch):
    sent = {}

    def fake(*arguments, **_options):
        if arguments[0] == "lambda":
            sent.update(json.loads(arguments[arguments.index("--payload") + 1]))
            return subprocess.CompletedProcess(arguments, 0, "", "")
        assert arguments[2].endswith(f"/esecuzioni/{sent['richiesta']}.json")
        text = json.dumps({"richiesta": sent["richiesta"], "errore": "CalledProcessError"})
        return subprocess.CompletedProcess(arguments, 0, text, "")

    monkeypatch.setattr(dati_da_aws, "aws", fake)
    monkeypatch.setattr(dati_da_aws, "PAUSE", 0)
    with pytest.raises(dati_da_aws.JobError, match="failed"):
        dati_da_aws.run("bucket", False)


def test_days_online_cannot_disappear():
    online = {"giorni": ["2026-06-01", "2026-06-02"], "trimestri": ["2026-1"]}
    more = {"giorni": [*online["giorni"], "2026-06-03"], "trimestri": ["2026-1"]}
    assembla_pagina.check_nothing_lost(online, more)
    with pytest.raises(esporta_pagina.HistoryError, match="2026-06-03"):
        assembla_pagina.check_nothing_lost(more, online)


@pytest.mark.parametrize(
    ("script", "sid"),
    [("rilascia_lambda", "AggiornaEdEsegueLaFunzione"), ("rilascia_chat", "AggiornaLaChat")],
)
def test_release_scripts_call_only_what_their_policy_allows(script, sid):
    root = Path(__file__).resolve().parents[1]
    policy = (root / "infra/terraform/github.tf").read_text("utf-8")
    block = re.search(rf'"{sid}".*?actions\s*=\s*\[(.*?)\]', policy, re.DOTALL)[1]
    allowed = set(re.findall(r'"lambda:(\w+)"', block))
    waiters = botocore.session.get_session().get_waiter_model("lambda")
    called = set()
    text = (root / f"scripts/{script}.sh").read_text("utf-8")
    for wait, command in re.findall(r"aws lambda (wait )?([\w-]+)", text):
        name = "".join(word.capitalize() for word in command.split("-"))
        called.add(waiters.get_waiter(name).operation if wait else name)
    assert called and called <= allowed, called - allowed


def test_chat_switch_calls_only_what_its_policy_allows():
    root = Path(__file__).resolve().parents[1]
    policy = (root / "infra/terraform/github.tf").read_text("utf-8")
    block = re.search(r'"AccendeESpegneLaChat".*?actions\s*=\s*\[(.*?)\]', policy, re.DOTALL)[1]
    allowed = set(re.findall(r'"apigateway:(\w+)"', block))
    service = botocore.session.get_session().get_service_model("apigatewayv2")
    text = (root / "scripts/interruttore_chat.sh").read_text("utf-8")
    commands = re.findall(r"aws apigatewayv2 ([\w-]+)", text)
    names = ["".join(word.capitalize() for word in command.split("-")) for command in commands]
    called = {service.operation_model(name).http["method"] for name in names}
    assert called and called <= allowed, called - allowed


@pytest.mark.parametrize(
    ("command", "stays_off", "code"),
    [("spegni", "True", 0), ("accendi", "False", 0), ("spegni", "False", 1), ("altro", "True", 2)],
)
def test_chat_switch_reports_the_real_state(tmp_path, command, stays_off, code):
    fake = tmp_path / "aws"
    fake.write_text(f'#!/bin/sh\necho "$@" >> {tmp_path}/calls\necho {stays_off}\n')
    fake.chmod(0o755)
    script = Path(__file__).resolve().parents[1] / "scripts/interruttore_chat.sh"
    address = "https://abc123.execute-api.eu-north-1.amazonaws.com/chiedi"
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "TCO_CHAT": address}
    result = subprocess.run([script, command], env=env, capture_output=True, text=True)
    assert result.returncode == code, result.stdout + result.stderr
    calls = tmp_path / "calls"
    if code == 2:
        assert not calls.exists()
        return
    flag = "--disable" if command == "spegni" else "--no-disable"
    assert f"update-api --api-id abc123 {flag}-execute-api-endpoint" in calls.read_text()
