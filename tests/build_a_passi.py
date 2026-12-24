"""Run build.sh one step at a time, as Airflow does, and compare it with the build just made.

Usage: after `./scripts/build.sh [options]`, with the same environment:
`uv run python tests/build_a_passi.py [same options]`
"""

import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
STEPS = ("rf", "snapshot", "l1", "l2", "l3")


def nodes(target: Path) -> list[str]:
    results = json.loads((target / "run_results.json").read_text())["results"]
    return [r["unique_id"] for r in results if not r["unique_id"].startswith("snapshot.")]


def main() -> None:
    whole_db = ROOT / "dbt" / os.environ.get("TCO_DUCKDB", "../data/tco.duckdb")
    whole = nodes(ROOT / "dbt" / os.environ.get("DBT_TARGET_PATH", "target"))
    done: Counter[str] = Counter()
    with tempfile.TemporaryDirectory() as folder:
        steps_db = Path(folder) / "passi.duckdb"
        for step in STEPS:
            target = Path(folder) / step
            env = os.environ | {"TCO_DUCKDB": str(steps_db), "DBT_TARGET_PATH": str(target)}
            command = ["./scripts/build.sh", step, *sys.argv[1:]]
            subprocess.run(command, cwd=ROOT, env=env, check=True)
            done.update(nodes(target))
        assert done == Counter(whole), (
            f"only in the whole build: {set(whole) - set(done)}; "
            f"more than once: {[n for n, times in done.items() if times > 1]}"
        )
        with duckdb.connect(str(steps_db), read_only=True) as connection:
            connection.execute(f"attach '{whole_db}' as intera (read_only)")
            query = """
                select schema_name || '."' || table_name || '"', list(column_name)
                from duckdb_columns()
                where database_name = 'passi' and not internal
                    -- load time and dbt bookkeeping change at every build
                    and column_name <> 'TS_CARICAMENTO' and column_name not ilike 'dbt_%'
                group by all
            """
            tables = connection.execute(query).fetchall()
            for table, columns in tables:
                names = ", ".join(f'"{c}"' for c in columns)
                a, b = (f"select {names} from {db}.{table}" for db in ("passi", "intera"))
                different = connection.execute(
                    f"select count(*) from (({a} except all {b}) union all ({b} except all {a}))"
                ).fetchall()[0][0]
                assert different == 0, f"{table}: {different} different rows"
    print(f"Build by steps: {len(done)} nodes and {len(tables)} tables, same as the whole build")


if __name__ == "__main__":
    main()
