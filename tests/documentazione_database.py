"""Check a freshly built database: every table and column has a comment, every guide query runs.

With --solo-commenti the queries are skipped: the invented EEA catalogue lacks the cars they look for.
"""

import re
import sys
from pathlib import Path

import duckdb

GUIDE = Path(__file__).resolve().parents[1] / "docs/guida-query.md"
OBJECTS = """
    select schema_name || '.' || table_name as name, comment from duckdb_tables()
    union all
    select schema_name || '.' || view_name, comment from duckdb_views() where not internal
    union all
    select schema_name || '.' || table_name || '.' || column_name, comment
    from duckdb_columns() where not internal
"""


def main() -> int:
    con = duckdb.connect(sys.argv[1], read_only=True)
    rows = con.execute(OBJECTS).fetchall()
    missing = sorted(name for name, comment in rows if not (comment or "").strip())
    queries = re.findall(r"```sql\n(.*?)```", GUIDE.read_text(encoding="utf-8"), re.S)
    if "--solo-commenti" in sys.argv:
        queries = []
    empty = [q for q in queries if not con.execute(q).fetchall()]
    for name in missing:
        print(f"no comment: {name}")
    for query in empty:
        print(f"no rows from:\n{query}")
    print(f"{len(rows) - len(missing)}/{len(rows)} comments")
    if queries:
        print(f"{len(queries) - len(empty)}/{len(queries)} queries")
    return int(bool(missing or empty or not rows))


if __name__ == "__main__":
    sys.exit(main())
