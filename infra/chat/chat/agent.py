"""Dialogue with the model: it may only query the database or refuse with a known reason."""

import re
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb

from .places import missing, provinces
from .sql import MAX_ROWS, QueryError, Result, run

INSTRUCTIONS = Path(__file__).with_name("istruzioni.md")
REASONS = [
    "VALORE_RESIDUO",
    "CANONE",
    "CLASSIFICA_ACQUISTO",
    "NOLEGGIATORI",
    "CASO_PERSONALE",
    "FUORI_TEMA",
    "DATO_ASSENTE",
]
MAX_CALLS = 6  # to the model, for one question
MAX_QUERIES = 3  # with some data
MAX_TOKENS = 1500  # of one answer of the model
ROWS_FOR_MODEL = 40
TEXT_FOR_MODEL = 6000  # characters of one result: they are paid at every later call
SECONDS_FOR_CALL = 13  # below this time left, no new call starts
# Work tables repeat the marts; technical columns do not help to answer.
HIDDEN_TABLES = "WK_"
HIDDEN_COLUMNS = {"TS_CARICAMENTO", "CD_RUN"}

# Reading the limits of a band in SQL is easy to get wrong, and the bands are at most four.
INCOME_BAND = re.compile(
    r"IM_REDDITO_(?:OLTRE|FINO)_EUR\s*(?:[<>=]|is\b|between\b|in\b)", re.IGNORECASE
)

TOOLS = [
    {
        "toolSpec": {
            "name": "interroga",
            "description": "Esegue una query SELECT sul database DuckDB e restituisce le righe.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"sql": {"type": "string", "description": "Query DuckDB."}},
                    "required": ["sql"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "rifiuta",
            "description": "Chiude la domanda senza rispondere, con il motivo.",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"motivo": {"type": "string", "enum": REASONS}},
                    "required": ["motivo"],
                }
            },
        }
    },
]


@dataclass
class Model:
    id: str
    input_price: float  # USD per million tokens
    output_price: float
    cached_price: float | None = None  # None: the model has no prompt cache

    def highest_cost(self) -> float:
        """More than any question can cost: booked before the first call."""
        return MAX_CALLS * (20_000 * self.input_price * 1.25 + MAX_TOKENS * self.output_price) / 1e6

    def cost(self, usage: dict) -> float:
        cached = usage.get("cacheReadInputTokens", 0)
        written = usage.get("cacheWriteInputTokens", 0)
        cached_price = self.input_price if self.cached_price is None else self.cached_price
        return (
            (usage["inputTokens"] + written) * self.input_price
            + cached * cached_price
            + usage["outputTokens"] * self.output_price
        ) / 1e6


@dataclass
class Answer:
    text: str | None = None
    reason: str | None = None  # why the question was refused
    sql: str | None = None
    result: Result | None = None
    cost: float = 0
    calls: int = 0
    failed: str | None = None  # error of the service that runs the model
    errors: list[str] = field(default_factory=list)


def describe(database: duckdb.DuckDBPyConnection) -> str:
    """The schema as the model reads it, taken from the comments stored in the database."""
    lines = []
    tables = database.execute("""
        select schema_name, table_name, comment from duckdb_tables()
        where schema_name in ('l2', 'l3', 'rf')
        order by schema_name != 'l3', schema_name, table_name""").fetchall()
    for schema, table, comment in tables:
        if table.startswith(HIDDEN_TABLES):
            continue
        lines.append(f"\n### {schema}.{table}\n{comment or ''}")
        for name, kind, note in database.execute(
            """select column_name, data_type, comment from duckdb_columns()
            where schema_name = ? and table_name = ? order by column_index""",
            [schema, table],
        ).fetchall():
            if name not in HIDDEN_COLUMNS:
                lines.append(f"- {name} {kind}: {note or ''}")
    return "\n".join(lines)


def system_prompt(database: duckdb.DuckDBPyConnection, guide: list[dict]) -> str:
    periods = database.execute("""
        with giorno as (select distinct DT_RILEVAZIONE as D from l3.FT_PREZZO_CARBURANTE),
        gruppo as (select D, D - cast(row_number() over (order by D) as integer) as G from giorno)
        select min(D), max(D) from gruppo group by G order by 1""").fetchall()
    covered = "; ".join(f"{a}" if a == b else f"dal {a} al {b}" for a, b in periods)
    regions = [
        r[0] for r in database.execute("select DE_REGIONE from l3.DM_REGIONE order by 1").fetchall()
    ]
    fuels = [
        r[0]
        for r in database.execute(
            "select distinct CD_CARBURANTE from l3.MT_PREZZO_CARBURANTE_REGIONE order by 1"
        ).fetchall()
    ]
    examples = "\n\n".join(
        item["sql"] for item in guide if not item["locale"] and "duckdb_" not in item["sql"]
    )
    return "\n".join(
        [
            INSTRUCTIONS.read_text(encoding="utf-8"),
            "## Contenuto del database",
            f"Giorni con i prezzi: {covered}. Gli altri mancano: se la domanda ne chiede uno, "
            f"rifiuta con `DATO_ASSENTE`. L'ultimo giorno disponibile è {periods[-1][1]}.",
            f"Regioni: {', '.join(regions)}.",
            f"Carburanti: {', '.join(fuels)}.",
            describe(database),
            "\n## Esempi di query corrette",
            examples,
        ]
    )


# Thousands may be separated by thin spaces, but "in 2026 2.032" holds two numbers.
NUMBER = r"\d{1,3}(?:[\u00a0\u202f']\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)*"


def _numbers(text: str) -> list[set[float]]:
    """Every number in a text, with all its readings: 1.234 may be 1234 or 1.234."""
    found = []
    for raw in re.findall(NUMBER, text):
        raw = re.sub(r"[\u00a0\u202f']", "", raw)
        readings = {raw.replace(",", ""), raw.replace(".", "").replace(",", ".")}
        numbers = set()
        for reading in readings:
            if reading.count(".") <= 1:
                numbers.add(float(reading))
        found.append(numbers)
    return found


def unknown_numbers(text: str, context: str, results: list[tuple[str, Result]]) -> list[float]:
    """Numbers written by the model that come neither from the data nor from the context.

    The context holds the question and the facts that are true for every answer.
    """
    known = set()
    for sql, result in results:
        known.add(float(len(result.rows)))
        known |= {n for readings in _numbers(sql) for n in readings}
        for value in (v for row in result.rows for v in row):
            if isinstance(value, bool) or value is None:
                continue
            if isinstance(value, int | float):
                known.add(abs(float(value)))
            else:
                known |= {n for readings in _numbers(value) for n in readings}
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", value):
                    day = date.fromisoformat(value[:10])
                    known |= {float(day.year), float(day.month), float(day.day)}
    known |= {n for readings in _numbers(context) for n in readings}
    unknown = []
    for match, readings in zip(re.findall(NUMBER, text), _numbers(text), strict=True):
        decimals = len(re.split(r"[.,]", match)[-1]) if re.search(r"[.,]", match) else 0
        tolerance = 0.5 * 10**-decimals + 1e-9
        if not any(abs(n - k) <= tolerance for n in readings for k in known):
            unknown.append(min(readings))
    return unknown


ENGLISH = set(
    re.findall(r"\w+", "the is of in for and at on are was what which how with to by from does")
)
ITALIAN = set(
    re.findall(r"\w+", "il la lo di è per del della in dei le sono con al nel da quanto che un")
)


def language(text: str, default: str = "it") -> str:
    """Language of a question, "it" or "en"; short questions keep that of the page."""
    words = re.findall(r"\w+", text.lower())
    english, italian = (sum(word in group for word in words) for group in (ENGLISH, ITALIAN))
    return default if english == italian else "en" if english > italian else "it"


def last_day(database: duckdb.DuckDBPyConnection) -> date:
    query = "select max(DT_RILEVAZIONE) from l3.FT_PREZZO_CARBURANTE"
    return database.cursor().execute(query).fetchone()[0]


def _plain_text(text: str) -> str:
    """The page shows plain text: drop the Markdown that some models add anyway.

    Tables go away whole: the page already shows the rows of the result.
    """
    text = re.sub(r"^[ \t]*\|.*(?:\n|$)", "", text, flags=re.MULTILINE)
    return re.sub(r"\*\*|__|`|^#+ ", "", text, flags=re.MULTILINE).strip()


def _for_model(result: Result) -> str:
    lines = [" | ".join(result.columns)]
    for row in result.rows[:ROWS_FOR_MODEL]:
        lines.append(" | ".join("" if value is None else str(value) for value in row))
    if len(result.rows) > ROWS_FOR_MODEL or result.truncated:
        lines.append(f"(altre righe non mostrate; limite {MAX_ROWS})")
    if result.empty:
        return "Nessun dato. Togli i filtri più stretti e guarda i valori presenti."
    text = "\n".join(lines)
    return text if len(text) <= TEXT_FOR_MODEL else text[:TEXT_FOR_MODEL] + "\n(tagliato)"


def _with_history(question: str, history: list[dict]) -> str:
    if not history:
        return question
    lines = ["Scambi precedenti, solo come contesto:"]
    for item in history:
        lines += [f"Domanda: {item['domanda']}", f"Risposta: {item['risposta']}"]
        if item.get("sql"):
            lines.append(f"Query: {item['sql']}")
    return "\n".join([*lines, "", f"Nuova domanda: {question}"])


def ask(
    client,
    model: Model,
    system: str,
    database,
    question: str,
    history=(),
    page: str = "it",
    deadline: float = float("inf"),
) -> Answer:
    """Answer one question. Numbers in the text always come from a query that was executed.

    The deadline is a time.monotonic() value.
    """
    answer = Answer()
    results: list[tuple[str, Result]] = []
    # Some models follow the language of the instructions unless they are told otherwise.
    tongue = "inglese (write in English)" if language(question, page) == "en" else "italiano"
    content = f"{_with_history(question, list(history))}\n\nLingua della risposta: {tongue}."
    named = provinces(question)
    if named:
        listed = ", ".join(f"{name}: CD_PROVINCIA = '{code}'" for code, name in named.items())
        content += (
            f"\nLuoghi nominati: {listed}. Per i prezzi usa la provincia in "
            "`l3.FT_PREZZO_CARBURANTE`, non la regione, e di' che il dato è della provincia."
        )
    messages = [{"role": "user", "content": [{"text": content}]}]
    blocks = [{"text": system}]
    if model.cached_price is not None:
        blocks.append({"cachePoint": {"type": "default"}})
    day = last_day(database)
    # Consumption is per 100 km, ACI costs are for 15,000 km a year; the others are the years
    # that separate the two fringe benefit regimes in the instructions.
    context = f"{content} {day.day} {day.month} {day.year} 100 15000 2020 2024 2025"
    corrected = False
    searched = False
    queries = 0
    while answer.calls < MAX_CALLS:
        if time.monotonic() > deadline - SECONDS_FOR_CALL:
            answer.errors.append("no time left")
            break
        try:
            response = client.converse(
                modelId=model.id,
                system=blocks,
                messages=messages,
                toolConfig={"tools": TOOLS},
                inferenceConfig={"maxTokens": MAX_TOKENS, "temperature": 0},
            )
        except Exception as error:  # the cost of the calls already made must not be lost
            answer.failed = type(error).__name__
            return answer
        answer.calls += 1
        answer.cost += model.cost(response["usage"])
        parts = [p for p in response["output"]["message"]["content"] if "reasoningContent" not in p]
        uses = [p["toolUse"] for p in parts if "toolUse" in p]
        text = _plain_text(" ".join(p["text"] for p in parts if "text" in p))

        if uses:
            messages.append({"role": "assistant", "content": parts})
            replies = []
            for use in uses:
                values = use["input"] if isinstance(use["input"], dict) else {}
                if use["name"] == "rifiuta":
                    reason = values.get("motivo")
                    # "No such data" must be the outcome of a search, not a guess.
                    if reason != "DATO_ASSENTE" or searched:
                        answer.reason = reason if reason in REASONS else "FUORI_TEMA"
                        answer.sql = answer.result = None
                        return answer
                status = "success"
                try:
                    if use["name"] == "rifiuta":
                        raise QueryError("look in the database with one query before refusing")
                    searched = True
                    if queries >= MAX_QUERIES:
                        raise QueryError("no more queries: answer with the results you have")
                    sql = str(values.get("sql", ""))
                    if codes := missing(sql, named):
                        raise QueryError(
                            f"the question names the province {', '.join(codes)}: "
                            "filter l3.FT_PREZZO_CARBURANTE on CD_PROVINCIA"
                        )
                    if INCOME_BAND.search(sql):
                        raise QueryError(
                            "do not filter on the income limits: select all the bands and "
                            "read the right one"
                        )
                    result = run(database, sql)
                    queries += not result.empty
                    results.append((sql, result))
                    reply = _for_model(result)
                except QueryError as error:
                    answer.errors.append(str(error))
                    status, reply = "error", str(error)
                replies.append(
                    {
                        "toolResult": {
                            "toolUseId": use["toolUseId"],
                            "content": [{"text": reply}],
                            "status": status,
                        }
                    }
                )
            messages.append({"role": "user", "content": replies})
            continue

        useful = [(sql, result) for sql, result in results if not result.empty]
        if useful and text:
            answer.sql, answer.result = useful[-1]
            unknown = unknown_numbers(text, context, results)
            if not unknown:
                answer.text = text
                return answer
            answer.errors.append(f"numbers not in the results: {unknown}")
            note = (
                f"Questi numeri non sono nei risultati: {unknown}. Calcolali con `interroga` "
                "oppure riscrivi la risposta senza."
            )
        elif useful:
            note = "Scrivi ora la risposta, con i dati dei risultati."
        else:
            note = "Usa uno strumento: `interroga` oppure `rifiuta`."
        if corrected:
            break
        corrected = True
        messages.append({"role": "assistant", "content": parts or [{"text": "…"}]})
        messages.append({"role": "user", "content": [{"text": note}]})

    # The table is still correct: it is shown without the words of the model.
    if answer.result is None:
        useful = [(sql, result) for sql, result in results if not result.empty]
        if useful:
            answer.sql, answer.result = useful[-1]
        else:
            if results:
                answer.reason = "DATO_ASSENTE"
            elif searched:
                answer.reason = "NON_RIUSCITA"
            else:
                answer.reason = "FUORI_TEMA"
    return answer
