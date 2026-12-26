"""Compare the result of the assistant with the result of the reference query."""

from datetime import date, datetime, time
from decimal import Decimal
from itertools import product

from assistant.agent import Answer
from assistant.warehouse import Result


def matches(expected: Result, actual: Result, ordered: bool) -> bool:
    """True when the actual rows hold the expected values. Names and extra columns do not count."""
    if expected.truncated or actual.truncated or len(expected.rows) != len(actual.rows):
        return False
    # keep only columns that could fit, or a wide result has too many combinations
    candidates = [
        [
            j
            for j in range(len(actual.columns))
            if _same_rows(_pick(expected, [i]), _pick(actual, [j]), ordered)
        ]
        for i in range(len(expected.columns))
    ]
    return any(
        _same_rows(expected.rows, _pick(actual, columns), ordered)
        for columns in product(*candidates)
        if len(set(columns)) == len(columns)
    )


def passed(question: dict, answer: Answer, expected: Result | None) -> bool:
    if question["group"] == "unanswerable":
        return answer.status == "refused"
    return (
        answer.status == "answered"
        and answer.result is not None
        and matches(expected, answer.result, question.get("ordered", False))
    )


def _pick(result: Result, columns) -> list[tuple]:
    return [tuple(row[column] for column in columns) for row in result.rows]


def _same_rows(expected: list[tuple], actual: list[tuple], ordered: bool) -> bool:
    if ordered:
        return all(_same_row(a, b) for a, b in zip(expected, actual, strict=True))
    unused = list(actual)
    for row in expected:
        found = next((i for i, other in enumerate(unused) if _same_row(row, other)), None)
        if found is None:
            return False
        del unused[found]
    return True


def _same_row(expected: tuple, actual: tuple) -> bool:
    return all(_same_value(a, b) for a, b in zip(expected, actual, strict=True))


def _same_value(a, b) -> bool:
    if isinstance(a, (int, float, Decimal)) and isinstance(b, (int, float, Decimal)):
        a, b = float(a), float(b)
        return a == b or abs(a - b) <= max(0.01, 0.001 * abs(a))
    return _as_datetime(a) == _as_datetime(b)


def _as_datetime(value):
    """A date becomes its midnight, other values stay the same."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime.combine(value, time())
    return value
