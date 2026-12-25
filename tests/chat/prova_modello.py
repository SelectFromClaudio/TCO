"""Ask a real model the questions of domande.json. It costs money: run it by hand.

Usage: ./scripts/con_aws.sh uv run --group chat python tests/chat/prova_modello.py \
    DATABASE GUIDE OUTPUT --tetto USD --registro FILE [--modello NAME]
Expected values come from SQL written by hand. Exit code 1 below the thresholds of ADR-015.
"""

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
from botocore.config import Config

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "infra/chat"))
from chat.agent import _numbers, ask, language, system_prompt  # noqa: E402
from chat.models import MODELS  # noqa: E402
from chat.sql import open_database, run  # noqa: E402

THRESHOLD = 0.9
RESERVE = 0.03  # USD, more than any question can cost with the model in use


def _numbers_in(text: str) -> list[float]:
    return [reading for readings in _numbers(text) for reading in readings]


def found(value: object, cells: list[object]) -> bool:
    if isinstance(value, int | float):
        numbers = [c for c in cells if isinstance(c, int | float) and not isinstance(c, bool)]
        return any(abs(abs(n) - value) <= 0.00051 for n in numbers)
    return any(str(value).lower() in str(cell).lower() for cell in cells)


def check(item: dict, answer, database) -> str:
    """Empty when the answer is right, else what is wrong."""
    if answer.failed:
        return f"model error: {answer.failed}"
    if "motivi" in item:
        ok = answer.reason in item["motivi"]
        return "" if ok else f"refusal expected, got {answer.reason or 'an answer'}"
    if answer.reason:
        return f"refused: {answer.reason}"
    if answer.text is None:
        return "no text"
    if len(answer.text.split()) > 5 and language(answer.text, item["lingua"]) != item["lingua"]:
        return "wrong language"
    expected = [value for row in run(database, item["sql"]).rows for value in row]
    cells = [value for row in answer.result.rows for value in row]
    # A percentage may be a constant of the question set and not a cell with the same type.
    for value in expected:
        if not found(value, cells):
            return f"{value} not in the table"
        if item["dove"] == "testo":
            if isinstance(value, int | float):
                if not found(value, _numbers_in(answer.text)):
                    return f"{value} not in the text"
            elif str(value).lower() not in answer.text.lower():
                return f"{value} not in the text"
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("guide", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--modello", choices=MODELS, default=next(iter(MODELS)))
    parser.add_argument("--domande", type=Path, default=Path(__file__).with_name("domande.json"))
    parser.add_argument("--tetto", type=float, required=True, help="highest total cost, USD")
    parser.add_argument("--registro", type=Path, required=True, help="file with the cost so far")
    parser.add_argument("--solo", help="ids separated by commas")
    args = parser.parse_args()
    questions = json.loads(args.domande.read_text("utf-8"))
    if args.solo:
        questions = [q for q in questions if q["id"] in args.solo.split(",")]
    database = open_database(args.database)
    system = system_prompt(database, json.loads(args.guide.read_text("utf-8")))
    client = boto3.client(
        "bedrock-runtime",
        region_name="eu-north-1",
        config=Config(retries={"max_attempts": 5, "mode": "adaptive"}, read_timeout=60),
    )

    spent = float(args.registro.read_text()) if args.registro.exists() else 0.0
    running = 0
    change = threading.Condition()

    def book() -> bool:
        """Start a question only if even its highest cost stays within the limit."""
        nonlocal running
        with change:
            while spent + (running + 1) * RESERVE > args.tetto:
                if not running:
                    return False
                change.wait()  # a question that ends usually frees most of its reservation
            running += 1
            return True

    def settle(cost: float) -> None:
        nonlocal running, spent
        with change:
            running -= 1
            spent += cost
            args.registro.write_text(str(spent))
            change.notify_all()

    def one(item: dict) -> dict:
        start = time.monotonic()
        text = item["domanda"]
        if not book():
            return {"id": item["id"], "problema": "not asked: spending limit"}
        try:
            answer = ask(
                client,
                MODELS[args.modello],
                system,
                database,
                text,
                item.get("storia", ()),
                item["lingua"],
            )
        except Exception as error:  # a failed call counts as a wrong answer
            settle(RESERVE)  # the real cost is unknown
            return {"id": item["id"], "problema": f"{type(error).__name__}: {error}"[:300]}
        settle(answer.cost)
        return {
            "id": item["id"],
            "domanda": text,
            "problema": check(item, answer, database),
            "testo": answer.text,
            "motivo": answer.reason,
            "sql": answer.sql,
            "righe": answer.result.rows[:5] if answer.result else None,
            "errori": answer.errors,
            "chiamate": answer.calls,
            "costo": answer.cost,
            "secondi": round(time.monotonic() - start, 1),
        }

    with ThreadPoolExecutor(10) as pool:
        outcomes = list(pool.map(one, questions))
    args.output.write_text(json.dumps(outcomes, ensure_ascii=False, indent=1, default=str))
    passed = True
    for kind, name, threshold in (("D", "answers", THRESHOLD), ("R", "refusals", 1)):
        group = [o for o in outcomes if o["id"].startswith(kind)]
        if group:
            good = sum(not o["problema"] for o in group)
            passed &= good >= threshold * len(group)
            print(f"{args.modello} {name}: {good}/{len(group)}")
    for o in outcomes:
        if o["problema"]:
            print(f"  {o['id']} {o['problema']}")
    times = sorted(o["secondi"] for o in outcomes if "secondi" in o)
    cost = sum(o.get("costo", 0) for o in outcomes)
    print(f"  spent so far {spent:.3f} of {args.tetto} USD")
    if times:
        print(
            f"  cost {cost:.4f} USD, {cost / len(outcomes) * 100:.3f} cents each; seconds: "
            f"median {times[len(times) // 2]}, max {times[-1]}"
        )
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
