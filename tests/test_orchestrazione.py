"""What Airflow relies on: exit codes, quarter choice and snapshot order."""

import runpy
from datetime import date
from pathlib import Path

import pytest
from sample import mimit_files

from tco.http import NotPublishedError, SourceUnavailableError
from tco.ingestion import cli, mimit
from tco.storage import RawStore

pending = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/estrazioni_da_storicizzare.py")
)["pending"]


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("TCO_DATI", str(tmp_path / "data"))
    monkeypatch.setattr(cli, "_today", lambda: date(2027, 1, 11))
    return tmp_path


@pytest.mark.parametrize(
    ("day", "options", "code"),
    [
        (date(2027, 1, 10), ["--require-fresh"], 0),
        (date(2027, 1, 9), ["--require-fresh"], cli.STALE),
        (date(2027, 1, 9), [], 0),
    ],
)
def test_an_old_daily_file_is_loaded_but_reported(workspace, monkeypatch, day, options, code):
    files = mimit_files(day=day)
    monkeypatch.setattr(
        mimit, "fetch_bytes", lambda url: (files[url.split("/")[-1].removesuffix(".csv")], "")
    )
    assert cli.main(["mimit-daily", *options]) == code
    store = RawStore(str(workspace / "data/raw"))
    assert store.extraction_dates("T_MIMIT_PREZZO_CARBURANTE") == [day.isoformat()]


@pytest.mark.parametrize(
    ("today", "quarter"),
    [
        (date(2027, 1, 1), (2026, 4)),
        (date(2027, 3, 31), (2026, 4)),
        (date(2027, 4, 1), (2027, 1)),
        (date(2027, 12, 31), (2027, 3)),
    ],
)
def test_last_closed_quarter(today, quarter):
    assert mimit.last_closed_quarter(today) == quarter


def test_a_quarter_is_loaded_once_and_retried_until_published(workspace, monkeypatch):
    calls = []

    def fake(_store, _run, year, quarter, _cache):
        calls.append((year, quarter))
        if len(calls) == 1:
            raise NotPublishedError("HTTP 404")
        if len(calls) == 2:
            raise SourceUnavailableError("connection lost")
        yield ("prezzo_alle_8", date(2026, 10, 1), 1, True)

    monkeypatch.setattr(mimit, "load_quarter", fake)
    command = ["mimit-quarter", "--cache", str(workspace)]
    # not published, network error, loaded, already loaded
    assert [cli.main(command) for _ in range(4)] == [cli.SKIPPED, 2, 0, cli.SKIPPED]
    assert calls == [(2026, 4)] * 3
    assert cli.main([*command, "--year", "2026", "--quarter", "4"]) == 0  # explicit: load again


@pytest.mark.parametrize(
    ("last", "expected"),
    [
        (("", ""), (["2026-07-01", "2026-10-01", "2026-12-22"], False)),
        (("2026-10-01", "r2"), (["2026-12-22"], False)),
        (("2026-12-22", "r3"), ([], False)),
        # October was loaded (r2) after December had entered the snapshot (r1)
        (("2026-12-22", "r1"), (["2026-07-01", "2026-10-01", "2026-12-22"], True)),
    ],
)
def test_a_late_registry_rebuilds_the_snapshot(last, expected):
    runs = {"2026-07-01": "r0", "2026-10-01": "r2", "2026-12-22": "r3" if last[1] != "r1" else "r1"}
    assert pending(runs, *last) == expected


def test_a_quarter_loads_the_registry_before_the_prices(tmp_path, monkeypatch):
    order = []
    monkeypatch.setattr(mimit, "download", lambda url, target: target)
    monkeypatch.setattr(
        mimit, "load_archive", lambda store, run, name, *rest: order.append(name) or iter(())
    )
    list(mimit.load_quarter(None, "run", 2026, 4, tmp_path))
    assert order == ["anagrafica_impianti_attivi", "prezzo_alle_8"]
