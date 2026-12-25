"""Score a model on the questions: python -m assistant.eval.run --model ollama:qwen2.5:3b"""

import argparse
import re
import sys
from pathlib import Path

import anthropic
import httpx
import ollama
import yaml

from assistant.__main__ import ERRORS
from assistant.agent import ask
from assistant.eval.score import passed
from assistant.models import ModelError, explain, make_model
from assistant.prompts import BASELINE_PROMPT
from assistant.tools import Toolbox
from assistant.warehouse import Result, Warehouse

QUESTIONS_PATH = Path(__file__).with_name("questions.yaml")
RESULTS_DIR = Path(__file__).with_name("results")
# these would fail every question, so the score would say nothing about the model
STOP_ERRORS = (
    ModelError,
    ConnectionError,
    httpx.ConnectError,
    anthropic.APIConnectionError,
    anthropic.AuthenticationError,
    anthropic.PermissionDeniedError,
    anthropic.NotFoundError,
    anthropic.RateLimitError,
)


class BadReference(RuntimeError):
    """A reference query is broken."""


def load_questions() -> list[dict]:
    return yaml.safe_load(QUESTIONS_PATH.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m assistant.eval.run", description=__doc__)
    parser.add_argument("--model", required=True, help="ollama:<name> or claude:<name>")
    parser.add_argument("--mode", choices=("agent", "baseline"), default="agent")
    parser.add_argument(
        "--split", choices=("dev", "test", "all"), default="dev", help="default: %(default)s"
    )
    parser.add_argument("--db", default="data/olist.duckdb", help="default: %(default)s")
    args = parser.parse_args(argv)

    questions = [q for q in load_questions() if args.split in (q["split"], "all")]
    try:
        warehouse = Warehouse(args.db)
        expected = {q["id"]: _reference(q, warehouse) for q in questions}
        model = make_model(args.model)
    except (BadReference, *ERRORS) as error:
        print(explain(error, args.model), file=sys.stderr)
        return 1

    options = _baseline_options(warehouse) if args.mode == "baseline" else {}
    path = RESULTS_DIR / f"{re.sub('[:/]', '-', args.model)}-{args.mode}-{args.split}.yaml"
    report = {"model": args.model, "mode": args.mode, "split": args.split, "questions": []}
    toolbox = Toolbox(warehouse)
    for number, question in enumerate(questions, 1):
        try:
            entry = _evaluate(question, expected[question["id"]], model, toolbox, options)
        except KeyboardInterrupt:
            print(f"Stopped at {question['id']}.", file=sys.stderr)
            return 130
        except Exception as error:
            if _stops_run(error):
                reason = explain(error, args.model)
                print(f"Stopped at {question['id']}: {reason}", file=sys.stderr)
                return 1
            entry = _failed(question, error)
        report["questions"].append(entry)
        _save(path, report)
        mark = "pass" if entry["passed"] else "FAIL"
        print(f"{number}/{len(questions)} {mark} {question['id']} ({entry['status']})", flush=True)

    # only a complete run gets totals
    report["totals"] = _totals(report["questions"])
    _save(path, report)
    for group, total in report["totals"].items():
        print(f"{group}: {total['passed']}/{total['questions']}")
    print(f"Saved to {path}")
    return 0


def _reference(question: dict, warehouse: Warehouse) -> Result | None:
    """Run the reference query, or raise BadReference with the question id."""
    if question["group"] == "unanswerable":
        return None
    try:
        result = warehouse.run(question["reference_sql"])
    except Exception as error:
        raise BadReference(f"Reference query of {question['id']} failed: {error}") from error
    if not result.rows or result.truncated:
        raise BadReference(
            f"Reference query of {question['id']} must return 1 to {warehouse.max_rows} rows."
        )
    return result


def _baseline_options(warehouse: Warehouse) -> dict:
    """One prompt with every table description, and one query."""
    schema = "\n\n".join(warehouse.describe(table) for table in warehouse.tables())
    return {
        "system_prompt": BASELINE_PROMPT + schema,
        "tool_names": ("run_sql",),
        "max_tool_calls": 1,
    }


def _evaluate(question: dict, expected: Result | None, model, toolbox: Toolbox, options) -> dict:
    answer = ask(question["question"], model, toolbox, **options)
    return {
        "id": question["id"],
        "group": question["group"],
        "passed": passed(question, answer, expected),
        "status": answer.status,
        "sql": answer.sql,
        "tool_calls": len(answer.steps),
        "seconds": round(answer.seconds, 1),
        "tokens": answer.tokens,
    }


def _failed(question: dict, error: Exception) -> dict:
    return {
        "id": question["id"],
        "group": question["group"],
        "passed": False,
        "status": "error",
        "error": f"{type(error).__name__}: {error}",
    }


def _stops_run(error: Exception) -> bool:
    if isinstance(error, ollama.ResponseError):  # model missing, or it cannot use tools
        return error.status_code == 404 or "does not support tools" in str(error)
    return isinstance(error, STOP_ERRORS)


def _totals(entries: list[dict]) -> dict:
    groups = {entry["group"]: [] for entry in entries}
    for entry in entries:
        groups[entry["group"]].append(entry["passed"])
    groups["all"] = [entry["passed"] for entry in entries]
    return {
        group: {"passed": sum(results), "questions": len(results)}
        for group, results in groups.items()
    }


def _save(path: Path, report: dict) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(report, sort_keys=False, allow_unicode=True), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
