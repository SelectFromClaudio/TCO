import json
import re
import sys
from pathlib import Path

import aggiorna_pagina
import duckdb
import esporta_pagina as page
import pytest

from tco.http import SourceUnavailableError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra/chat"))
from chat.agent import REASONS  # noqa: E402

TEXTS = {
    language: json.loads((page.ROOT / f"web/testi/{language}.json").read_text(encoding="utf-8"))
    for language in ("it", "en")
}


def database(path, days, price=1.8, extra=""):
    """Minimal database with every public table; only prices have real columns."""
    with duckdb.connect(str(path)) as con:
        for schema in ("l2", "l3", "rf"):
            con.execute(f"create schema {schema}")
        for schema, table in page.PUBLIC:
            con.execute(
                f"create table {schema}.{table} (CD_REGIONE varchar, CD_VEICOLO varchar,"
                " ID_DATA integer, ID_PREZZO_CARBURANTE_REGIONE varchar, NR_ANNO integer)"
            )
        con.execute("create or replace table l3.DM_DATA as select 2026 as NR_ANNO, 1 as ID_DATA")
        listed = ", ".join(f"date '{day}'" for day in days)
        con.execute(f"""
            create or replace table l3.FT_PREZZO_CARBURANTE as
            select 'x' as ID_PREZZO_CARBURANTE_PROVINCIA, unnest([{listed}]) as DT_RILEVAZIONE,
                'BENZINA' as CD_CARBURANTE, true as FL_SELF, 'NA' as CD_PROVINCIA,
                'STRADALE' as CD_TIPO_IMPIANTO, {price} as IM_PREZZO_MEDIO_EUR {extra}""")
        con.execute(
            "comment on column l3.FT_PREZZO_CARBURANTE.FL_SELF is 'Vero, l''utente fa da sé'"
        )
        con.execute("""
            create or replace table l2.SC_ODS_MIMIT_PREZZO_CARBURANTE as
            select DT_RILEVAZIONE, 'IT-72' as CD_REGIONE, 'GPL' as CD_CARBURANTE, true as FL_SELF,
                'X' as DE_MOTIVO_SCARTO, '99' as EK_MIMIT_IMPIANTO
            from l3.FT_PREZZO_CARBURANTE""")
        con.execute("create table l3.MT_TCO_SCENARIO as select 1 as IM_RAL_EUR")
    return path


def published(path):
    with duckdb.connect(str(path), read_only=True) as con:
        return con.execute(
            "select DT_RILEVAZIONE::varchar, IM_PREZZO_MEDIO_EUR::double"
            " from l3.FT_PREZZO_CARBURANTE order by 1"
        ).fetchall()


def test_only_listed_tables_are_published(tmp_path):
    target = tmp_path / "out.duckdb"
    page.export_database(database(tmp_path / "in.duckdb", ["2026-06-01"]), target, None)
    with duckdb.connect(str(target), read_only=True) as con:
        tables = con.execute("select schema_name, table_name from duckdb_tables()").fetchall()
        columns = {c for (c,) in con.execute("select column_name from duckdb_columns()").fetchall()}
        comment = con.execute(
            "select comment from duckdb_columns() where column_name = 'FL_SELF'"
            " and table_name = 'FT_PREZZO_CARBURANTE'"
        ).fetchall()
    assert set(tables) == set(page.PUBLIC)
    assert not any("SCENARIO" in table for _, table in tables)
    assert "EK_MIMIT_IMPIANTO" not in columns
    assert comment == [("Vero, l'utente fa da sé",)]


def test_history_keeps_old_days_and_replaces_repeated_ones(tmp_path):
    first, second, third = (tmp_path / f"{n}.duckdb" for n in ("a", "b", "c"))
    page.export_database(
        database(tmp_path / "1.duckdb", ["2026-06-01", "2026-06-02"], 1.8), first, None
    )
    new = database(tmp_path / "2.duckdb", ["2026-06-02", "2026-06-03"], 1.9)
    page.export_database(new, second, first)
    expected = [("2026-06-01", 1.8), ("2026-06-02", 1.9), ("2026-06-03", 1.9)]
    assert published(second) == expected
    page.export_database(new, third, second)
    assert published(third) == expected


def test_unusable_history_stops_the_export(tmp_path):
    old = tmp_path / "old.duckdb"
    page.export_database(database(tmp_path / "1.duckdb", ["2026-06-05"]), old, None)
    earlier = database(tmp_path / "2.duckdb", ["2026-06-01"])
    with pytest.raises(page.HistoryError, match="new data stop"):
        page.export_database(earlier, tmp_path / "x.duckdb", old)
    changed = database(tmp_path / "3.duckdb", ["2026-06-06"], extra=", 1 as NR_NUOVO")
    with pytest.raises(page.HistoryError, match="published columns"):
        page.export_database(changed, tmp_path / "x.duckdb", old)
    broken = tmp_path / "broken.duckdb"
    broken.write_bytes(b"not a database" * 1000)
    with pytest.raises(page.HistoryError, match="unreadable"):
        page.export_database(earlier, tmp_path / "x.duckdb", broken)


@pytest.mark.parametrize("answer", [SourceUnavailableError("HTTP 404"), (b"<html>", "text/html")])
def test_history_not_downloaded_stops_the_job(tmp_path, monkeypatch, answer):
    def fetch(_url):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(aggiorna_pagina, "fetch_bytes", fetch)
    with pytest.raises(page.HistoryError):
        aggiorna_pagina.read_history("https://example.com", tmp_path / "storico")


def test_calculator_reads_only_published_tables():
    sql = page._relocate(
        """select * from "x"."l1"."ODS_UTENTE_SCENARIO", "x"."rf"."RF_COSTO_ACI",
        read_parquet('/a/raw/T_UTENTE_SCENARIO/*/*.parquet', hive_partitioning = true)"""
    )
    assert '"calcolo"."l1"."ODS_UTENTE_SCENARIO"' in sql
    assert '"tco"."rf"."RF_COSTO_ACI"' in sql
    assert page.INPUT in sql
    with pytest.raises(RuntimeError, match="not published"):
        page._relocate('select * from "x"."l2"."WK_PREZZO_CARBURANTE_GIORNO"')


def test_texts_cover_both_languages():
    assert TEXTS["it"].keys() == TEXTS["en"].keys()
    for key, text in TEXTS["it"].items():
        if isinstance(text, str):
            places = re.compile(r"\{\w+\}")
            assert set(places.findall(text)) == set(places.findall(TEXTS["en"][key])), key
    assert len(TEXTS["it"]["informazioni"]) == len(TEXTS["en"]["informazioni"])


def test_texts_cover_guide_queries_fuels_and_reasons():
    used = {
        f"guida.{q['id']}"
        for q in page.guide_queries(page.GUIDE.read_text("utf-8"))
        if not q["locale"]
    }
    seed = (page.ROOT / "dbt/seeds/RF_CARBURANTE.csv").read_text("utf-8").splitlines()[1:]
    fuels = {line.split(",")[-4] for line in seed} - {"NON_CLASSIFICATO"}
    used |= {f"carburante.{fuel}" for fuel in fuels}
    for model in ("intermediate/WK_SCENARIO_CONTROLLO", "marts/MT_TCO_SCENARIO"):
        sql = (page.ROOT / f"dbt/models/{model}.sql").read_text("utf-8")
        reasons = re.findall(r"then\s+'([A-Z_]+)'", sql)
        used |= {f"motivo.{r}" for r in reasons if r not in ("UTENTE", "TABELLA")}
    for source in ("limits", "handler"):
        code = (page.ROOT / f"infra/chat/chat/{source}.py").read_text("utf-8")
        used |= {f"chat.errore.{r}" for r in re.findall(r'LimitError\("([A-Z_]+)"\)', code)}
    used |= {f"rifiuto.{reason}" for reason in [*REASONS, "NON_RIUSCITA"]}
    script = "".join(path.read_text("utf-8") for path in (page.ROOT / "web").glob("*.js"))
    html = (page.ROOT / "web/index.html").read_text("utf-8")
    used |= set(re.findall(r'\bt\("([\w.]+)"', script)) | set(
        re.findall(r'data-t(?:-label)?="([^"]+)"', html)
    )
    assert len(used) > 60
    assert used <= TEXTS["it"].keys(), used - TEXTS["it"].keys()


def test_chat_address_opens_the_page_only_to_it(tmp_path):
    html = tmp_path / "index.html"
    html.write_text((page.ROOT / "web/index.html").read_text("utf-8"), "utf-8")
    page.connect_chat(html, "https://abc123.execute-api.eu-north-1.amazonaws.com/chiedi")
    text = html.read_text("utf-8")
    assert "connect-src 'self' blob: https://abc123.execute-api.eu-north-1.amazonaws.com;" in text
    for wrong in ("http://example.com/x", 'https://a.it/x"><script>', "https://a.it; img-src *"):
        with pytest.raises(RuntimeError, match="TCO_CHAT"):
            page.connect_chat(html, wrong)


def test_every_region_has_one_tile_on_the_map():
    seed = (page.ROOT / "dbt/seeds/RF_PROVINCIA.csv").read_text("utf-8").splitlines()[1:]
    script = (page.ROOT / "web/prezzi.js").read_text("utf-8")
    tiles = re.findall(r'"(IT-\w\w)": \["(\w+)", (\d), (\d)\]', script)
    assert sorted(tile[0] for tile in tiles) == sorted({line.split(",")[1] for line in seed})
    assert len({tile[2:] for tile in tiles}) == len({tile[1] for tile in tiles}) == len(tiles)
