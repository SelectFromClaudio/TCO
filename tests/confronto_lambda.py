"""The data files built inside the Lambda image must equal those of the normal build.

Usage: uv run python tests/confronto_lambda.py DATABASE L0_ROOT
DATABASE is the normal build; L0_ROOT/pagina holds the result of the image, on the same L0.
"""

import gzip
import json
import sys
import tempfile
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from esporta_pagina import PUBLIC, export_data  # noqa: E402

IGNORED = {"TS_CARICAMENTO"}  # time of the build


def main() -> int:
    database, root = Path(sys.argv[1]), Path(sys.argv[2])
    result = json.loads((root / "pagina/ultimo.json").read_text("utf-8"))
    image = root / "pagina" / result["cartella"]
    problems = []
    with tempfile.TemporaryDirectory() as folder:
        normal = Path(folder) / "dati"
        export_data(database, normal, None, [])
        for name in ("prezzi.json", "calcolo.json", "guida.json"):
            one, two = (
                json.loads((source / name).read_text("utf-8")) for source in (normal, image)
            )
            if one != two:
                problems.append(name)
        with duckdb.connect() as con:
            for alias, source in (("normale", normal), ("immagine", image)):
                plain = Path(folder) / f"{alias}.duckdb"
                plain.write_bytes(gzip.decompress((source / "tco.duckdb.gz").read_bytes()))
                con.execute(f"attach '{plain}' as {alias} (read_only)")
            rows = 0
            for schema, table in PUBLIC:
                columns = ", ".join(
                    f'"{name}"'
                    for name, *_ in con.execute(f"describe normale.{schema}.{table}").fetchall()
                    if name not in IGNORED
                )
                one, two = (
                    f"select {columns} from {alias}.{schema}.{table}"
                    for alias in ("normale", "immagine")
                )
                different = con.execute(
                    f"select count(*) from (({one} except all {two}) union all"
                    f" ({two} except all {one}))"
                ).fetchall()[0][0]
                rows += con.execute(f"select count(*) from ({one})").fetchall()[0][0]
                if different:
                    problems.append(f"{schema}.{table}: {different} different rows")
            extra = con.execute(
                "select count(*) from duckdb_tables() where database_name = 'immagine'"
            ).fetchall()[0][0] - len(PUBLIC)
            if extra:
                problems.append(f"{extra} tables outside the public list")
    print(f"{len(PUBLIC)} tables, {rows} rows compared, {len(problems)} problems")
    print("\n".join(problems))
    return 1 if problems or not rows else 0


if __name__ == "__main__":
    sys.exit(main())
