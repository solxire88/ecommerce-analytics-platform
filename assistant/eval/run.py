"""Score a model on the questions: python -m assistant.eval.run --model ollama:qwen2.5:3b"""

import argparse
import hashlib
import json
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
from assistant.prompts import BASELINE_PROMPT, SYSTEM_PROMPT
from assistant.tools import Toolbox
from assistant.warehouse import Result, Warehouse

QUESTIONS_PATH = Path(__file__).with_name("questions.yaml")
RESULTS_DIR = Path(__file__).with_name("results")
# the model or its server failed: a score would say nothing about the model
STOP_ERRORS = (
    ModelError,
    ConnectionError,
    httpx.HTTPError,
    ollama.ResponseError,
    anthropic.APIError,
)
# Ollama's error when the model writes a tool call that is not valid: that is a wrong answer
BAD_TOOL_CALL = "error parsing tool call: raw="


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
    parser.add_argument(
        "--resume", action="store_true", help="keep the finished questions of a stopped run"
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

    schema = "\n\n".join(warehouse.describe(table) for table in warehouse.tables())
    options, prompt = {}, SYSTEM_PROMPT
    if args.mode == "baseline":  # every table description in the prompt, and one query
        prompt = BASELINE_PROMPT + schema
        options = {"system_prompt": prompt, "tool_names": ("run_sql",), "max_tool_calls": 1}
    prints = {q["id"]: _fingerprint(q, prompt, schema) for q in questions}

    path = RESULTS_DIR / f"{re.sub('[:/]', '-', args.model)}-{args.mode}-{args.split}.yaml"
    header = {"model": args.model, "mode": args.mode, "split": args.split}
    entries = _start(path, header, prints, args.resume)
    toolbox = Toolbox(warehouse)
    for number, question in enumerate(questions, 1):
        name = question["id"]
        if name in entries:
            print(f"{number}/{len(questions)} kept {name}")
            continue
        try:
            entry = _evaluate(question, expected[name], model, toolbox, options)
        except KeyboardInterrupt:
            print(f"Stopped at {name}. Continue with --resume.", file=sys.stderr)
            return 130
        except Exception as error:
            if _stops_run(error):
                reason = explain(error, args.model)
                print(f"Stopped at {name}: {reason}\nContinue with --resume.", file=sys.stderr)
                return 1
            entry = _failed(question, error)
        entries[name] = entry | {"fingerprint": prints[name]}
        # question order, also when a resumed run fills a gap
        entries = {key: entries[key] for key in prints if key in entries}
        _save(path, header, entries)
        mark = "pass" if entry["passed"] else "FAIL"
        print(f"{number}/{len(questions)} {mark} {name} ({entry['status']})", flush=True)

    totals = _totals(list(entries.values()))
    _save(path, header, entries, totals)
    for group, total in totals.items():
        print(f"{group}: {total['passed']}/{total['questions']}")
    print(f"Saved to {path}")
    return 0


def _fingerprint(question: dict, prompt: str, schema: str) -> str:
    """Changes when the question, its reference query or what the model is told changes."""
    text = json.dumps([question, prompt, schema], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _start(path: Path, header: dict, prints: dict, resume: bool) -> dict[str, dict]:
    """Start the results file and return the entries to keep."""
    old = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else {}
    entries = {}
    # two model names can give the same file name
    if resume and all(old.get(key) == value for key, value in header.items()):
        found = {entry["id"]: entry for entry in old["questions"]}
        entries = {
            name: found[name]
            for name, fingerprint in prints.items()
            if name in found
            and found[name].get("fingerprint") == fingerprint
            and found[name]["status"] != "error"
        }
    # a run takes hours, so entries that are not kept are not thrown away
    if len(entries) < len(old.get("questions", [])):
        path.replace(path.with_suffix(".previous.yaml" if old["complete"] else ".partial.yaml"))
    _save(path, header, entries)
    return entries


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
    return isinstance(error, STOP_ERRORS) and BAD_TOOL_CALL not in str(error)


def _totals(entries: list[dict]) -> dict:
    groups = {entry["group"]: [] for entry in entries}
    for entry in entries:
        groups[entry["group"]].append(entry["passed"])
    groups["all"] = [entry["passed"] for entry in entries]
    return {
        group: {"passed": sum(results), "questions": len(results)}
        for group, results in groups.items()
    }


def _save(path: Path, header: dict, entries: dict, totals: dict | None = None) -> None:
    """Only a complete run has totals."""
    report = header | {"complete": totals is not None, "questions": list(entries.values())}
    if totals:
        report["totals"] = totals
    path.parent.mkdir(exist_ok=True)
    # replace the file in one step, so a stop while writing cannot damage it
    draft = path.with_suffix(".tmp")
    draft.write_text(yaml.safe_dump(report, sort_keys=False, allow_unicode=True), encoding="utf-8")
    draft.replace(path)


if __name__ == "__main__":
    sys.exit(main())
