"""Build the public web page: static files, libraries and the data the browser needs.

Usage: uv run python scripts/esporta_pagina.py DATABASE OUTPUT
Only the tables listed in PUBLIC leave the database: user scenarios are never read.
"""

import argparse
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

import duckdb
from librerie_pagina import install

from tco.ingestion.scenari import COLUMNS

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/guida-query.md"
EXAMPLES = ROOT / "esempi/scenari.csv"
SEEDS = sorted(path.stem for path in (ROOT / "dbt/seeds").glob("*.csv"))

# Table -> published columns and order. Rejected prices lose the station: only counts are needed.
PUBLIC = {
    ("l3", "FT_PREZZO_CARBURANTE"): (
        "* exclude (ID_PREZZO_CARBURANTE_PROVINCIA)",
        "CD_CARBURANTE, FL_SELF, CD_PROVINCIA, CD_TIPO_IMPIANTO, DT_RILEVAZIONE",
    ),
    ("l3", "MT_PREZZO_CARBURANTE_REGIONE"): ("*", "ID_PREZZO_CARBURANTE_REGIONE"),
    ("l3", "DM_DATA"): ("*", "ID_DATA"),
    ("l3", "DM_REGIONE"): ("*", "CD_REGIONE"),
    ("l3", "DM_VEICOLO"): ("*", "CD_VEICOLO"),
    ("l3", "MT_PROFILO_COSTO_VEICOLO"): ("*", "all"),
    ("l2", "SC_ODS_MIMIT_PREZZO_CARBURANTE"): (
        "DT_RILEVAZIONE, CD_REGIONE, CD_CARBURANTE, FL_SELF, DE_MOTIVO_SCARTO",
        "all",
    ),
    ("l2", "SC_RF_VEICOLO_MIMIT"): ("*", "CD_VEICOLO"),
    ("l2", "WK_VEICOLO"): ("*", "CD_VEICOLO"),
    ("l2", "WK_VEICOLO_MIMIT"): ("*", "CD_VEICOLO"),
    **{("rf", seed): ("*", "all") for seed in SEEDS},
}
# Tables that keep the days already published, with the column that identifies the day.
HISTORY = {
    ("l3", "FT_PREZZO_CARBURANTE"): "DT_RILEVAZIONE",
    ("l2", "SC_ODS_MIMIT_PREZZO_CARBURANTE"): "DT_RILEVAZIONE",
    ("l3", "DM_DATA"): "NR_ANNO",
}
# The calculator runs these dbt models, in this order, on the values typed in the page.
STEPS = {
    "ODS_UTENTE_SCENARIO": "l1",
    "WK_SCENARIO_CONTROLLO": "l2",
    "WK_SCENARIO_FRINGE_BENEFIT": "l2",
    "WK_SCENARIO_NETTO": "l2",
    "MT_TCO_SCENARIO": "l3",
}
INPUT = '"calcolo"."l0"."T_UTENTE_SCENARIO"'
FUELS = ["BENZINA", "GASOLIO", "GPL", "METANO"]


class HistoryError(RuntimeError):
    """The published history cannot be merged: publishing would lose days."""


def _comments(con: duckdb.DuckDBPyConnection, schema: str, table: str) -> None:
    where = "database_name = 'origine' and schema_name = ? and table_name = ?"
    published = {
        name
        for (name,) in con.execute(
            "select column_name from duckdb_columns() where database_name = 'pagina'"
            " and schema_name = ? and table_name = ?",
            [schema, table],
        ).fetchall()
    }

    def write(target: str, text: str | None) -> None:
        if text:
            con.execute(f"comment on {target} is '{text.replace(chr(39), chr(39) * 2)}'")

    name = f"pagina.{schema}.{table}"
    for (text,) in con.execute(
        f"select comment from duckdb_tables() where {where}", [schema, table]
    ).fetchall():
        write(f"table {name}", text)
    for column, text in con.execute(
        f"select column_name, comment from duckdb_columns() where {where}", [schema, table]
    ).fetchall():
        if column in published:
            write(f"column {name}.{column}", text)


def _check_history(con: duckdb.DuckDBPyConnection) -> None:
    for schema, table in HISTORY:
        columns = PUBLIC[schema, table][0]
        new, old = (
            [
                row[:2]
                for row in con.execute(
                    f"describe select {select} from {db}.{schema}.{table}"
                ).fetchall()
            ]
            for db, select in (("origine", columns), ("storico", "*"))
        )
        if new != old:
            raise HistoryError(f"{table}: published columns {old}, new columns {new}")
    last_new, last_old = (
        con.execute(f"select max(DT_RILEVAZIONE) from {db}.l3.FT_PREZZO_CARBURANTE").fetchall()[0][
            0
        ]
        for db in ("origine", "storico")
    )
    if last_new is None or last_old is None or last_new < last_old:
        raise HistoryError(f"new data stop at {last_new}, published data at {last_old}")


def export_database(source: Path, target: Path, history: Path | None) -> None:
    """Copy the public tables, in the file format that the browser can read (DuckDB 1.5)."""
    target.unlink(missing_ok=True)
    with duckdb.connect() as con:
        con.execute(f"attach '{source}' as origine (read_only)")
        con.execute(f"attach '{target}' as pagina (storage_version 'v1.5.0')")
        if history:
            try:
                con.execute(f"attach '{history}' as storico (read_only)")
            except duckdb.Error as error:
                raise HistoryError(f"unreadable history: {error}") from error
            _check_history(con)
        for schema in sorted({schema for schema, _ in PUBLIC}):
            con.execute(f"create schema pagina.{schema}")
        for (schema, table), (columns, order) in PUBLIC.items():
            query = f"select {columns} from origine.{schema}.{table}"
            day = HISTORY.get((schema, table))
            if history and day:
                query += (
                    f" union all by name select * from storico.{schema}.{table} where {day}"
                    f" not in (select {day} from origine.{schema}.{table})"
                )
            con.execute(
                f"create table pagina.{schema}.{table} as select * from ({query}) order by {order}"
            )
            _comments(con, schema, table)


def prices(con: duckdb.DuckDBPyConnection, quarters: list[str]) -> dict:
    """Road network averages per day, weighted by the number of prices as in the marts."""
    rows = con.execute(
        """
        with modalita as (
            -- one mode per fuel, the most common: LPG is almost only served
            select CD_CARBURANTE, FL_SELF, any_value(CD_UNITA_MISURA) as CD_UNITA_MISURA
            from l3.FT_PREZZO_CARBURANTE
            where list_contains(?, CD_CARBURANTE) and CD_TIPO_IMPIANTO = 'STRADALE'
            group by CD_CARBURANTE, FL_SELF
            qualify row_number() over (
                partition by CD_CARBURANTE order by sum(NR_PREZZO_N) desc
            ) = 1
        )
        select
            f.CD_CARBURANTE, m.FL_SELF, m.CD_UNITA_MISURA,
            coalesce(r.CD_REGIONE, 'ITALIA'), f.DT_RILEVAZIONE::varchar,
            round(sum(f.IM_PREZZO_SOMMA_EUR) / sum(f.NR_PREZZO_N), 4)::double,
            sum(f.NR_PREZZO_N)::integer
        from l3.FT_PREZZO_CARBURANTE as f
        inner join modalita as m using (CD_CARBURANTE, FL_SELF)
        inner join l3.DM_REGIONE as r on f.FK_REGIONE = r.ID_REGIONE
        where f.CD_TIPO_IMPIANTO = 'STRADALE'
        group by grouping sets (
            (f.CD_CARBURANTE, m.FL_SELF, m.CD_UNITA_MISURA, r.CD_REGIONE, f.DT_RILEVAZIONE),
            (f.CD_CARBURANTE, m.FL_SELF, m.CD_UNITA_MISURA, f.DT_RILEVAZIONE)
        )
        """,
        [FUELS],
    ).fetchall()
    days = sorted({row[4] for row in rows})
    position = {day: i for i, day in enumerate(days)}
    fuels: dict[str, dict] = {}
    for fuel, is_self, unit, area, day, price, count in rows:
        entry = fuels.setdefault(fuel, {"self": is_self, "unita": unit, "serie": {}, "numero": {}})
        entry["serie"].setdefault(area, [None] * len(days))[position[day]] = price
        if day == days[-1]:
            entry["numero"][area] = count
    regions = con.execute("select CD_REGIONE, DE_REGIONE from l3.DM_REGIONE order by 2").fetchall()
    return {
        "giorni": days,
        "trimestri": sorted(quarters),
        "regioni": dict(regions),
        "carburanti": {fuel: fuels[fuel] for fuel in FUELS if fuel in fuels},
    }


def compile_calculator() -> list[dict]:
    """SQL of the scenario models as dbt compiles it: the page holds no copy of the rules."""
    with tempfile.TemporaryDirectory() as folder:
        env = {
            **os.environ,
            "DBT_PROFILES_DIR": str(ROOT / "dbt"),
            "DBT_TARGET": "locale",
            "TCO_SCENARI_ATTIVI": "true",
            "TCO_DUCKDB": f"{folder}/vuoto.duckdb",  # compiling reads no table
            "DBT_LOG_PATH": f"{folder}/logs",
        }
        command = ["dbt", "compile", "--target-path", f"{folder}/target", "--select", *STEPS]
        done = subprocess.run(command, cwd=ROOT / "dbt", env=env, capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(f"dbt compile failed:\n{done.stdout[-3000:]}{done.stderr[-2000:]}")
        compiled = {path.stem: path.read_text() for path in Path(folder).rglob("compiled/**/*.sql")}
    return [
        {"schema": schema, "nome": name, "sql": _relocate(compiled[name])}
        for name, schema in STEPS.items()
    ]


def _relocate(sql: str) -> str:
    """Scenario models live in the browser's memory, the other tables in the published file."""

    def move(match: re.Match) -> str:
        schema, table = match.groups()
        if table not in STEPS and (schema, table) not in PUBLIC:
            raise RuntimeError(f"the calculator needs {schema}.{table}, which is not published")
        return f'"{"calcolo" if table in STEPS else "tco"}"."{schema}"."{table}"'

    sql = re.sub(r"read_parquet\('[^']*/T_UTENTE_SCENARIO/[^)]*\)", INPUT, sql)
    sql = re.sub(r'"[^"]+"\."(l1|l2|l3|rf)"\."(\w+)"', move, sql)
    if "read_parquet" in sql:
        raise RuntimeError("the calculator still reads a file")
    return sql


def guide_queries(text: str) -> list[dict]:
    """Queries of the guide with a stable id: section name and position inside it."""
    result = []
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        title = section.split("\n", 1)[0]
        slug = re.sub(r"\W+", "-", title.lower()).strip("-")
        for i, sql in enumerate(re.findall(r"```sql\n(.*?)```", section, re.S), 1):
            local = "MT_TCO_SCENARIO" in sql or "UTENTE_SCENARIO" in sql
            result.append({"id": f"{slug}-{i}", "sql": sql.strip(), "locale": local})
    return result


def _write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def export_data(source: Path, data: Path, history: Path | None, quarters: list[str]) -> None:
    """Write the files that the page reads: prices, calculator, guide queries and database."""
    data.mkdir(parents=True)
    if history:
        published = json.loads((history / "prezzi.json").read_text(encoding="utf-8"))
        quarters = sorted({*published["trimestri"], *quarters})
    database = data / "tco.duckdb"
    export_database(source, database, history / "tco.duckdb" if history else None)
    with duckdb.connect(str(database), read_only=True) as con:
        _write_json(data / "prezzi.json", prices(con, quarters))
    header, first = EXAMPLES.read_text(encoding="utf-8").splitlines()[:2]
    example = dict(zip(header.split(","), first.split(","), strict=True))
    _write_json(
        data / "calcolo.json",
        {"colonne": COLUMNS, "esempio": example, "passi": compile_calculator()},
    )
    _write_json(data / "guida.json", guide_queries(GUIDE.read_text(encoding="utf-8")))
    with database.open("rb") as plain, gzip.open(data / "tco.duckdb.gz", "wb", 9) as packed:
        shutil.copyfileobj(plain, packed)
    database.unlink()


def connect_chat(page: Path, address: str) -> None:
    """Write the address of the chat in the page, and allow the browser to contact only that."""
    match = re.fullmatch(r"(https://[a-z0-9.-]+|http://127\.0\.0\.1:\d+)/[a-z]+", address)
    if not match:
        raise RuntimeError("TCO_CHAT is not the address of the chat")
    text = page.read_text(encoding="utf-8")
    for old, new in (
        ('<meta name="chat" content="">', f'<meta name="chat" content="{address}">'),
        ("connect-src 'self' blob:;", f"connect-src 'self' blob: {match[1]};"),
    ):
        if text.count(old) != 1:
            raise RuntimeError(f"index.html must contain once: {old}")
        text = text.replace(old, new)
    page.write_text(text, encoding="utf-8")


def assemble(output: Path, write_data: Callable[[Path], None]) -> None:
    """Page, libraries and data. A failure leaves the previous folder in place."""
    partial = output.with_name(f"{output.name}.part")
    shutil.rmtree(partial, ignore_errors=True)
    shutil.copytree(ROOT / "web", partial)
    write_data(partial / "dati")
    install(partial / "lib")
    if address := os.environ.get("TCO_CHAT"):  # without it the page has no chat
        connect_chat(partial / "index.html", address)
    shutil.rmtree(output, ignore_errors=True)
    partial.rename(output)


def export(source: Path, output: Path, history: Path | None, quarters: list[str]) -> None:
    assemble(output, lambda data: export_data(source, data, history, quarters))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--storico", type=Path, help="folder with the data already published")
    parser.add_argument("--trimestre", action="append", default=[], help="quarter just loaded")
    args = parser.parse_args()
    if not args.database.exists():
        print(f"Database non trovato: {args.database}. Crealo con ./scripts/build.sh")
        return 1
    try:
        export(args.database, args.output, args.storico, args.trimestre)
    except HistoryError as error:
        print(f"Storico non utilizzabile, non pubblico: {error}", file=sys.stderr)
        return 1
    for path in sorted(p for p in args.output.rglob("*") if p.stat().st_size > 100_000):
        print(f"{path.stat().st_size / 1e6:6.2f} MB  {path.relative_to(args.output)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
