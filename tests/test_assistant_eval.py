from collections import Counter
from datetime import date, datetime
from decimal import Decimal

import pytest
import yaml

pytest.importorskip("langgraph")

import anthropic  # noqa: E402
import httpx  # noqa: E402
import ollama  # noqa: E402
from assistant_fakes import ScriptedModel, call  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

from assistant.agent import Answer  # noqa: E402
from assistant.eval import run as runner  # noqa: E402
from assistant.eval.score import matches, passed  # noqa: E402
from assistant.models import ModelError  # noqa: E402
from assistant.sql_guard import check_query  # noqa: E402
from assistant.warehouse import Result  # noqa: E402

QUESTIONS = runner.load_questions()
SUM = "select sum(gmv) from mart_olist.mart_orders"
REQUEST = httpx.Request("POST", "https://example.com")
COUNT = "select count(*) from mart_olist.mart_orders"


def R(cols, rows):
    return Result(cols, rows, False)


def test_column_names_and_extra_columns_are_ignored():
    assert matches(R(["n"], [(5,)]), R(["total", "note"], [(5, "x")]), False)
    assert matches(R(["s", "n"], [("SP", 1)]), R(["n", "s"], [(1, "SP")]), False)


def test_missing_columns_fail():
    assert not matches(R(["s", "n"], [("SP", 1)]), R(["s"], [("SP",)]), False)
    # one column cannot stand for two
    assert not matches(R(["a", "b"], [(1, 1)]), R(["a", "b"], [(1, 2)]), False)


def test_small_numeric_tolerance():
    assert matches(R(["a"], [(6.77,)]), R(["a"], [(6.7741,)]), False)
    assert not matches(R(["a"], [(6.77,)]), R(["a"], [(0.0677,)]), False)
    assert matches(R(["a"], [(Decimal("1000.500"),)]), R(["a"], [(1001.0,)]), False)


def test_row_order_counts_only_when_asked():
    a, b = R(["s"], [("SP",), ("RJ",)]), R(["s"], [("RJ",), ("SP",)])
    assert matches(a, b, False) and not matches(a, b, True)
    assert matches(a, a, True)


def test_values_must_stay_in_the_same_row():
    a = R(["s", "n"], [("SP", 1), ("RJ", 2)])
    b = R(["s", "n"], [("SP", 2), ("RJ", 1)])
    assert not matches(a, b, False)


def test_each_row_is_used_once():
    assert not matches(R(["n"], [(1,), (1,)]), R(["n"], [(1,), (2,)]), False)


def test_date_matches_midnight_timestamp():
    day = R(["d"], [(date(2017, 1, 1),)])
    assert matches(day, R(["d"], [(datetime(2017, 1, 1),)]), False)
    assert not matches(day, R(["d"], [(datetime(2017, 1, 1, 5),)]), False)


def test_null_and_text_are_not_numbers():
    assert matches(R(["n"], [(None,)]), R(["n"], [(None,)]), False)
    assert not matches(R(["n"], [(0,)]), R(["n"], [(None,)]), False)
    assert not matches(R(["n"], [(0,)]), R(["n"], [("0",)]), False)
    assert not matches(R(["n"], [(1,)]), R(["n"], [(float("nan"),)]), False)


def test_extra_rows_or_truncation_fail():
    assert not matches(R(["n"], [(1,)]), R(["n"], [(1,), (2,)]), False)
    assert not matches(R(["n"], [(1,)]), Result(["n"], [(1,)], True), False)


def test_wide_result_is_scored_quickly():
    names = [str(i) for i in range(25)]
    wide = R(names, [tuple(range(row, row + 25)) for row in range(200)])
    assert not matches(R(["a", "b", "c", "d"], [(-1, -2, -3, -4)] * 200), wide, False)


def answer(status, result=None):
    return Answer(status, "", None, result, [], 0, 0.0)


def test_passed():
    five, six = R(["n"], [(5,)]), R(["n"], [(6,)])
    asked = {"group": "single"}
    assert passed(asked, answer("answered", five), five)
    assert not passed(asked, answer("answered", six), five)
    for status in ("refused", "gave_up", "no_query"):
        assert not passed(asked, answer(status, five), five)

    impossible = {"group": "unanswerable"}
    assert passed(impossible, answer("refused"), None)
    assert not passed(impossible, answer("answered", five), None)


def test_question_file():
    assert len(QUESTIONS) == len({q["id"] for q in QUESTIONS}) == 40
    assert Counter(q["group"] for q in QUESTIONS) == {"single": 18, "multi": 14, "unanswerable": 8}
    test_split = [q["group"] for q in QUESTIONS if q["split"] == "test"]
    assert Counter(test_split) == {"single": 4, "multi": 4, "unanswerable": 2}
    assert {q["split"] for q in QUESTIONS} == {"dev", "test"}
    for q in QUESTIONS:
        assert set(q) <= {"id", "group", "split", "question", "reference_sql", "ordered"}
        assert q["question"].strip()
        assert ("reference_sql" in q) == (q["group"] != "unanswerable")
        if "reference_sql" in q:
            check_query(q["reference_sql"])


# --- runner ---


def item(name, sql=None, split="dev"):
    group = "single" if sql else "unanswerable"
    question = {"id": name, "group": group, "split": split, "question": f"{name}?"}
    return question | ({"reference_sql": sql} if sql else {})


@pytest.fixture
def evaluate(monkeypatch, tmp_path, warehouse):
    """Run the runner with a scripted model and a small database."""

    def start(questions, replies, *options):
        model = ScriptedModel(replies)
        monkeypatch.setattr(runner, "load_questions", lambda: questions)
        monkeypatch.setattr(runner, "make_model", lambda spec: model)
        monkeypatch.setattr(runner, "Warehouse", lambda path: warehouse)
        monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path / "results")
        code = runner.main(["--model", "ollama:a/b:3b", *options])
        files = list((tmp_path / "results").glob("*"))
        # a rerun can leave a .previous or .partial copy next to the results file,
        # and glob gives no fixed order
        current = [f for f in files if f.suffixes == [".yaml"]]
        assert len(current) <= 1
        saved = yaml.safe_load(current[0].read_text(encoding="utf-8")) if current else None
        return code, model, saved, [f.name for f in files]

    return start


def test_run_saves_results_and_totals(evaluate):
    refusal = AIMessage("CANNOT ANSWER: no cost data.")
    code, _, saved, names = evaluate(
        [item("total", SUM), item("orders", COUNT), item("cost")],
        [call("run_sql", query=SUM), AIMessage("30."), refusal, refusal],
    )
    assert code == 0 and names == ["ollama-a-b-3b-agent-dev.yaml"]
    first = saved["questions"][0]
    assert first.pop("seconds") >= 0 and first.pop("fingerprint")
    assert first == {
        "id": "total",
        "group": "single",
        "passed": True,
        "status": "answered",
        "sql": SUM,
        "tool_calls": 1,
        "tokens": 0,
    }
    assert [q["passed"] for q in saved["questions"]] == [True, False, True]
    assert saved["complete"]
    assert saved["totals"] == {
        "single": {"passed": 1, "questions": 2},
        "unanswerable": {"passed": 1, "questions": 1},
        "all": {"passed": 2, "questions": 3},
    }


def test_split_selects_questions(evaluate):
    questions = [item("a"), item("b", split="test")]
    replies = [AIMessage("CANNOT ANSWER: no.")] * 2
    _, _, saved, _ = evaluate(questions, replies, "--split", "test")
    assert [q["id"] for q in saved["questions"]] == ["b"]


def test_baseline_gets_the_schema_and_one_query(evaluate):
    replies = [call("run_sql", query=SUM), AIMessage("30.")]
    _, model, saved, names = evaluate([item("total", SUM)], replies, "--mode", "baseline")
    assert names == ["ollama-a-b-3b-baseline-dev.yaml"]
    assert [tool["function"]["name"] for tool in model.tools] == ["run_sql"]
    assert "- customer_state (VARCHAR): Two letter state" in model.calls[0][0].content
    assert saved["questions"][0]["passed"]


def test_a_crash_fails_one_question(evaluate, monkeypatch):
    real, calls = runner.ask, []

    def ask(question, *args, **options):
        calls.append(question)
        if len(calls) == 1:
            raise ValueError("boom")
        return real(question, *args, **options)

    monkeypatch.setattr(runner, "ask", ask)
    code, _, saved, _ = evaluate([item("a"), item("b")], [AIMessage("CANNOT ANSWER: no.")])
    assert code == 0
    assert [q["passed"] for q in saved["questions"]] == [False, True]
    assert saved["questions"][0]["error"] == "ValueError: boom"
    assert saved["questions"][0]["status"] == "error"


@pytest.mark.parametrize(
    "error",
    [
        ModelError("no key"),
        ConnectionError("down"),
        httpx.ConnectError("down"),
        ollama.ResponseError("not found", 404),
        ollama.ResponseError("server error", 500),
        httpx.ReadError("lost"),
        httpx.RemoteProtocolError("lost"),
        httpx.ReadTimeout("slow"),
        anthropic.APIConnectionError(request=REQUEST),
        anthropic.BadRequestError(
            "no credit", response=httpx.Response(400, request=REQUEST), body=None
        ),
        anthropic.InternalServerError(
            "down", response=httpx.Response(500, request=REQUEST), body=None
        ),
    ],
)
def test_model_problem_stops_the_run(evaluate, monkeypatch, capsys, error):
    real, calls = runner.ask, []

    def ask(question, *args, **options):
        calls.append(question)
        if len(calls) == 2:
            raise error
        return real(question, *args, **options)

    monkeypatch.setattr(runner, "ask", ask)
    questions = [item("a"), item("b"), item("c")]
    code, _, saved, _ = evaluate(questions, [AIMessage("CANNOT ANSWER: no.")] * 3)
    assert code == 1 and len(calls) == 2
    # the finished question is kept, but there are no totals for a partial run
    assert [q["id"] for q in saved["questions"]] == ["a"]
    assert "totals" not in saved and saved["complete"] is False
    assert "Stopped at b" in capsys.readouterr().err


@pytest.mark.parametrize(
    "sql",
    [
        "select nope from mart_olist.mart_orders",
        "select 1 from mart_olist.mart_orders where gmv < 0",
        "select unnest(range(300))",
    ],
)
def test_bad_reference_query_stops_before_the_model(evaluate, capsys, sql):
    code, model, saved, _ = evaluate([item("ok", SUM), item("broken", sql)], [])
    assert code == 1 and model.calls == [] and saved is None
    assert "broken" in capsys.readouterr().err


REFUSE = AIMessage("CANNOT ANSWER: no.")
DOWN = ConnectionError("down")


class FlakyModel(ScriptedModel):
    """Raises a reply that is an error."""

    def invoke(self, messages):
        reply = super().invoke(messages)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def flaky(evaluate, monkeypatch):
    monkeypatch.setitem(globals(), "ScriptedModel", FlakyModel)
    return evaluate


def asked(model):
    return [messages[-1].content for messages in model.calls]


def test_resume_runs_only_the_rest(flaky):
    questions = [item("a"), item("b"), item("c")]
    assert flaky(questions, [REFUSE, DOWN])[0] == 1
    code, model, saved, names = flaky(questions, [REFUSE] * 2, "--resume")
    assert code == 0 and asked(model) == ["b?", "c?"] and len(names) == 1
    assert [q["id"] for q in saved["questions"]] == ["a", "b", "c"]
    assert saved["complete"] and saved["totals"]["all"] == {"passed": 3, "questions": 3}


def test_resume_without_a_file_runs_everything(flaky):
    _, model, _, _ = flaky([item("a")], [REFUSE], "--resume")
    assert asked(model) == ["a?"]


def test_resume_runs_changed_questions_again(flaky):
    replies = [call("run_sql", query=SUM), AIMessage("30."), REFUSE, REFUSE]
    flaky([item("sql", SUM), item("text"), item("same")], replies)
    changed = [item("sql", COUNT), item("text") | {"question": "new?"}, item("same")]
    _, model, saved, _ = flaky(changed, [REFUSE, REFUSE], "--resume")
    assert asked(model) == ["sql?", "new?"]
    assert [q["passed"] for q in saved["questions"]] == [False, True, True]


def test_resume_runs_everything_again_after_a_prompt_change(flaky, monkeypatch):
    flaky([item("a")], [REFUSE])
    monkeypatch.setattr(runner, "SYSTEM_PROMPT", "new prompt")
    _, model, _, _ = flaky([item("a")], [REFUSE], "--resume")
    assert asked(model) == ["a?"]


def test_resume_runs_crashed_questions_again(flaky):
    flaky([item("a"), item("b")], [ValueError("boom"), REFUSE])
    _, model, saved, _ = flaky([item("a"), item("b")], [REFUSE], "--resume")
    assert asked(model) == ["a?"]
    assert [q["passed"] for q in saved["questions"]] == [True, True]


def test_resume_keeps_later_entries_when_it_stops_again(flaky):
    flaky([item("a"), item("b")], [ValueError("boom"), REFUSE])
    code, _, saved, _ = flaky([item("a"), item("b")], [DOWN], "--resume")
    assert code == 1 and [q["id"] for q in saved["questions"]] == ["b"]


def test_resume_ignores_a_file_of_another_model(flaky, tmp_path):
    flaky([item("a")], [REFUSE])
    path = tmp_path / "results/ollama-a-b-3b-agent-dev.yaml"
    path.write_text(path.read_text().replace("ollama:a/b:3b", "ollama:a-b:3b"))
    _, model, _, _ = flaky([item("a")], [REFUSE], "--resume")
    assert asked(model) == ["a?"]


def test_stopped_rerun_does_not_look_complete(flaky, tmp_path):
    flaky([item("a")], [REFUSE])
    code, _, _, names = flaky([item("a")], [DOWN])
    folder = tmp_path / "results"
    saved = yaml.safe_load((folder / "ollama-a-b-3b-agent-dev.yaml").read_text())
    assert code == 1 and saved["questions"] == [] and saved["complete"] is False
    # the older complete run is kept under another name
    older = yaml.safe_load((folder / "ollama-a-b-3b-agent-dev.previous.yaml").read_text())
    assert older["complete"] and len(names) == 2


def test_rerun_keeps_a_copy_of_a_partial_run(flaky, tmp_path):
    folder = tmp_path / "results"
    flaky([item("a"), item("b")], [REFUSE] * 2)
    flaky([item("a"), item("b")], [REFUSE, DOWN])
    flaky([item("a"), item("b")], [DOWN])
    partial = yaml.safe_load((folder / "ollama-a-b-3b-agent-dev.partial.yaml").read_text())
    assert [q["id"] for q in partial["questions"]] == ["a"] and not partial["complete"]
    # it does not replace the copy of the last complete run
    older = yaml.safe_load((folder / "ollama-a-b-3b-agent-dev.previous.yaml").read_text())
    assert older["complete"] and len(older["questions"]) == 2


def test_a_bad_tool_call_fails_one_question(flaky):
    error = ollama.ResponseError("error parsing tool call: raw='{', err=unexpected end", 500)
    code, _, saved, _ = flaky([item("a"), item("b")], [error, REFUSE])
    assert code == 0
    assert [q["passed"] for q in saved["questions"]] == [False, True]
