"""Run SQL written by a language model: only one SELECT, on public data, with tight limits."""

import threading
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import duckdb

MAX_ROWS = 100
MAX_SECONDS = 5
MAX_LENGTH = 4000  # characters of SQL
MAX_TEXT = 300  # characters of one value


class QueryError(ValueError):
    """The query cannot run; the message goes back to the model."""


@dataclass
class Result:
    columns: list[str]
    rows: list[list]
    truncated: bool

    @property
    def empty(self) -> bool:
        return all(value is None for row in self.rows for value in row)


def open_database(path: Path | str) -> duckdb.DuckDBPyConnection:
    """No writes, no files, no network, no extensions; the settings cannot be changed later."""
    return duckdb.connect(
        str(path),
        read_only=True,
        config={
            "enable_external_access": "false",
            "autoinstall_known_extensions": "false",
            "autoload_known_extensions": "false",
            "memory_limit": "512MB",
            "max_temp_directory_size": "0B",
            "threads": "2",
            "lock_configuration": "true",
        },
    )


def _plain(value: object) -> object:
    if value is None or isinstance(value, bool | int):
        return value
    if isinstance(value, Decimal | float):
        # The noise of binary fractions would confuse both the model and the reader.
        number = round(float(value), 4)
        return number if number == number and abs(number) != float("inf") else None
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "…"


def run(database: duckdb.DuckDBPyConnection, sql: str) -> Result:
    if len(sql) > MAX_LENGTH:
        raise QueryError("query too long")
    cursor = database.cursor()
    timer = threading.Timer(MAX_SECONDS, cursor.interrupt)
    try:
        statements = cursor.extract_statements(sql)
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise QueryError("write exactly one SELECT statement")
        timer.start()
        cursor.execute(statements[0])
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(MAX_ROWS + 1)
    except duckdb.InterruptException as error:
        raise QueryError(f"query stopped after {MAX_SECONDS} seconds: make it simpler") from error
    except duckdb.Error as error:
        raise QueryError(str(error)[:600]) from error
    finally:
        timer.cancel()
        cursor.close()
    plain = [[_plain(value) for value in row] for row in rows[:MAX_ROWS]]
    return Result(columns, plain, len(rows) > MAX_ROWS)
