"""Copy the database into the DuckDB 1.5 file format. Usage: copia_per_vista.py SOURCE TARGET"""

import sys
from pathlib import Path

import duckdb


def main(source: Path, target: Path) -> int:
    if not source.exists():
        print(f"Database non trovato: {source}. Crealo con ./scripts/build.sh", file=sys.stderr)
        return 1
    # Written aside and then renamed: a failed copy leaves the previous one in place.
    partial = target.with_name(f"{target.name}.part")
    partial.unlink(missing_ok=True)
    with duckdb.connect() as connection:
        try:
            connection.execute(f"attach '{source}' as origine (read_only)")
        except duckdb.IOException as error:
            if "lock" not in str(error).lower():
                raise
            print("Database occupato: aspetta la fine della build e riprova", file=sys.stderr)
            return 1
        connection.execute(f"attach '{partial}' as vista (storage_version 'v1.5.0')")
        connection.execute("copy from database origine to vista")
    Path(f"{target}.wal").unlink(missing_ok=True)  # belongs to the copy being replaced
    partial.replace(target)
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
