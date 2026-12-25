"""Ask the data one question: python -m assistant "..." """

import argparse
import sys

import anthropic
import httpx
import ollama

from assistant.agent import Answer, ask
from assistant.models import DEFAULT_MODEL, ModelError, explain, make_model
from assistant.tools import Toolbox
from assistant.warehouse import Warehouse

ERRORS = (
    ModelError,
    FileNotFoundError,
    ConnectionError,
    httpx.HTTPError,
    ollama.ResponseError,
    anthropic.APIError,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m assistant", description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="default: %(default)s")
    parser.add_argument("--db", default="data/olist.duckdb", help="default: %(default)s")
    parser.add_argument("--steps", action="store_true", help="also show each tool call")
    args = parser.parse_args(argv)

    question = args.question.strip()
    if not question:
        print("Please ask a question.", file=sys.stderr)
        return 2
    try:
        toolbox = Toolbox(Warehouse(args.db))
        answer = ask(question, make_model(args.model), toolbox)
    except ERRORS as error:
        print(explain(error, args.model), file=sys.stderr)
        return 1
    _show(answer, args.steps)
    return 0


def _show(answer: Answer, with_steps: bool) -> None:
    answered = answer.status == "answered"
    # the status comes first: other replies can carry SQL and rows too
    print(f"Status: {answer.status}" + ("" if answered else " (this is not an answer)"))
    print(answer.text)
    if with_steps:
        print("\nSteps:")
        for number, step in enumerate(answer.steps, 1):
            print(f"{number}. {step.tool} {step.args}")
            print("   " + step.output.replace("\n", "\n   "))
    if answer.sql is not None:
        note = "" if answered else " that ran (not an answer)"
        print(f"\n{'SQL' if answered else 'Last query'}{note}:\n{answer.sql}")
    if answer.result is not None:
        print("\nRows:")
        print(" | ".join(answer.result.columns))
        for row in answer.result.rows:
            print(" | ".join(str(value) for value in row))
        if answer.result.truncated:
            print(f"(only the first {len(answer.result.rows)} rows)")
    print(f"\n{answer.seconds:.1f} s, {answer.tokens} tokens")


if __name__ == "__main__":
    sys.exit(main())
