"""The yearly ACI update, on invented files: it must stop whenever the archive looks wrong."""

import io
import runpy
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

aci = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/aggiorna_costi_aci.py"))
parse, update, UnexpectedArchiveError = aci["parse"], aci["update"], aci["UnexpectedArchiveError"]
SHARES = {"ELETTR": 0.10, "Plug-in": 0.20}
HEADINGS = {"Plug-in": "PLUG-IN BENZINA", "BZ-GPL": "BENZINA-GPL"}


def ods(rows: list[list]) -> bytes:
    def cell(value) -> str:
        if isinstance(value, float):
            return f'<t:table-cell o:value="{value}"/>'
        return f"<t:table-cell>{escape(str(value))}</t:table-cell>"

    body = "".join(f"<t:table-row>{''.join(map(cell, r))}</t:table-row>" for r in rows)
    names = "urn:oasis:names:tc:opendocument:xmlns"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(
            "content.xml", f'<d xmlns:t="{names}:table:1.0" xmlns:o="{names}:office:1.0">{body}</d>'
        )
    return out.getvalue()


def archive(extra: dict[str, list[list]] | None = None, skip: str = "") -> bytes:
    """One valid model per file; `extra` adds rows to a file."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("FB/Motoveicoli 2026.ods", b"ignored")
        for i, name in enumerate(aci["FILES"]):
            if name == skip:
                continue
            share = next((s for p, s in SHARES.items() if name.startswith(p)), 0.25)
            heading = next((h for p, h in HEADINGS.items() if name.startswith(p)), None)
            rows = [["ID Modello", "Marca", "Modello", "COSTO KM", "FRINGE"]]
            rows += [[heading]] if heading else []
            rows += [[1000 + i, "MARCA", f"MODELLO {i}", 0.5, 7500 * share]]
            rows += (extra or {}).get(name, [])
            z.writestr(f"FB/Autoveicoli {name} 2026.ods", ods(rows))
    return out.getvalue()


def test_models_get_their_category_and_validity():
    rows, without_code = parse(archive(), 2026)
    assert len(rows) == len(aci["FILES"]) and without_code == []
    by_fuel = {r["DE_ALIMENTAZIONE"]: r["CD_ALIMENTAZIONE"] for r in rows}
    assert by_fuel["ELETTRICA"] == "ELETTRICA" and by_fuel["PLUG-IN BENZINA"] == "PLUGIN"
    assert by_fuel["IBRIDO GASOLIO"] == by_fuel["BENZINA-GPL"] == "ALTRA"
    assert (rows[0]["IM_COSTO_ACI_EUR_KM"], rows[0]["DT_VALIDITA_A"]) == ("0.5000", "2026-12-31")


def test_a_model_without_code_is_reported_and_a_repeated_row_is_kept_once():
    extra = {"BZ IN": [["", "M", "SENZA", 0.4, 1500.0], [1000, "MARCA", "MODELLO 0", 0.5, 1875.0]]}
    rows, without_code = parse(archive(extra), 2026)
    assert len(rows) == len(aci["FILES"]) and without_code == ["M SENZA"]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"<html>Error</html>", "not a zip"),
        (archive(skip="GA OUT"), "missing files"),
        (archive({"BZ IN": [["VAPORE"]]}), "unknown heading"),
        (archive({"BZ IN": [[1, "M", "X", 0.5, 7500 * 0.5]]}), "benefit differ"),
        (archive({"BZ IN": [[1, "M", "X", "n.d.", 1.0]]}), "could not convert"),
        (archive({"BZ IN": [[1000, "MARCA", "MODELLO 0", 0.6, 2250.0]]}), "two different rows"),
        (archive({"BZ IN": [["A1", "M", "X", 0.5, 1875.0]]}), "invalid code"),
    ],
)
def test_an_unexpected_archive_is_refused(content, message):
    with pytest.raises(UnexpectedArchiveError, match=message):
        parse(content, 2026)


def test_updating_a_year_keeps_the_others(tmp_path):
    seed = tmp_path / "seed.csv"
    rows, _ = parse(archive(), 2026)
    old = [{**r, "DT_VALIDITA_DA": "2025-01-01", "DT_VALIDITA_A": "2025-12-31"} for r in rows]
    assert update(seed, old, 2025) == len(rows)
    assert update(seed, rows, 2026) == update(seed, rows, 2026) == 2 * len(rows)
