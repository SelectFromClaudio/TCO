from datetime import date

import pyarrow.parquet as pq
import pytest
from sample import eea_rows, fake_discodata, mimit_files

from tco import http
from tco.http import SourceUnavailableError
from tco.ingestion import eea, mimit
from tco.storage import RawStore


@pytest.mark.parametrize("separator", ["|", ";"])
def test_separator_and_date_come_from_the_file(separator):
    source = mimit.parse_file(mimit_files(separator)["prezzo_alle_8"])
    assert source.separator == separator
    assert source.extraction_date == date(2026, 6, 1)
    assert len(source.lines) == 400


def test_lines_are_stored_untouched(tmp_path):
    content = mimit_files()["anagrafica_impianti_attivi"]
    mimit.load_content(RawStore(str(tmp_path)), "anagrafica_impianti_attivi", content, "r1")
    file = tmp_path / "T_MIMIT_IMPIANTO" / "DT_ESTRAZIONE=2026-06-01" / "r1.parquet"
    stored = pq.ParquetFile(file).read().column("DE_RIGA").to_pylist()
    assert stored == content.decode().split("\n")[2:-1]


def test_same_content_is_loaded_once_and_changes_are_appended(tmp_path):
    store = RawStore(str(tmp_path))
    content = mimit_files()["prezzo_alle_8"]
    changed = content + b"1|Benzina|1.9|1|x\n"
    results = [
        mimit.load_content(store, "prezzo_alle_8", body, run)[2]
        for body, run in [(content, "r1"), (content, "r2"), (changed, "r3")]
    ]
    assert results == [True, False, True]
    files = sorted(p.name for p in tmp_path.rglob("*") if p.is_file())
    assert files == ["r1.parquet", "r3.parquet"]
    assert store.extraction_dates("T_MIMIT_PREZZO_CARBURANTE") == ["2026-06-01"]
    assert store.extraction_dates("T_ASSENTE") == []


@pytest.mark.parametrize("content", [b"<html>errore</html>", b"Estrazione del 2026-06-01\na\n1\n"])
def test_unexpected_file_is_refused(content):
    with pytest.raises(SourceUnavailableError):
        mimit.parse_file(content)


def test_eea_disruption_page_is_refused():
    with pytest.raises(SourceUnavailableError, match="JSON"):
        eea.fetch_rows("t", "IT", lambda _url: (b"<!doctype html>", "text/html"))


def test_eea_reads_every_page(monkeypatch):
    monkeypatch.setattr(eea, "PAGE_SIZE", len(eea_rows()))
    pages = iter([fake_discodata(""), fake_discodata(""), (b'{"results": []}', "")])
    assert len(eea.fetch_rows("t", "IT", lambda _url: next(pages))) == 2 * len(eea_rows())


def test_eea_missing_column_is_refused():
    rows = [{k: v for k, v in r.items() if k != "EP_KW"} for r in eea_rows()]
    with pytest.raises(SourceUnavailableError, match="EP_KW"):
        eea.to_table(rows, "t", "IT", "r1", "EEA")


def test_eea_query_rejects_injection():
    with pytest.raises(ValueError):
        eea.build_query("t]; DROP TABLE x", "IT")


class FakeResponse:
    def __init__(self, status, body, length):
        self.status, self.body, self.headers = status, body, {"Content-Length": str(length)}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, _size):
        body, self.body = self.body, b""
        return body


def test_download_resumes_after_a_dropped_connection(tmp_path, monkeypatch):
    offsets = []
    responses = iter([FakeResponse(200, b"abc", 6), FakeResponse(206, b"def", 3)])

    def fake_open(_url, offset, _timeout):
        offsets.append(offset)
        return next(responses)

    monkeypatch.setattr(http, "_open", fake_open)
    monkeypatch.setattr(http.time, "sleep", lambda _s: None)
    assert http.download("u", tmp_path / "f").read_bytes() == b"abcdef"
    assert offsets == [0, 3]
