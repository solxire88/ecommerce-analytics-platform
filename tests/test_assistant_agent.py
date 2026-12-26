import pytest

pytest.importorskip("langgraph")

from assistant_fakes import ScriptedModel, call  # noqa: E402
from langchain_core.messages import AIMessage, ToolMessage  # noqa: E402

from assistant.agent import REFUSAL_PREFIX, ask  # noqa: E402

SUM = "select sum(gmv) from mart_olist.mart_orders"


def run(toolbox, *replies, **options):
    model = ScriptedModel(list(replies))
    return ask("What is the total GMV?", model, toolbox, **options), model


def tool_messages(model, invoke: int) -> list[ToolMessage]:
    return [m for m in model.calls[invoke] if isinstance(m, ToolMessage)]


def test_explores_then_answers(toolbox):
    answer, model = run(
        toolbox,
        call("list_tables"),
        call("describe_table", table="mart_olist.mart_orders"),
        call("run_sql", query=SUM),
        AIMessage("Total is 30."),
    )
    assert (answer.status, answer.text, answer.sql) == ("answered", "Total is 30.", SUM)
    assert answer.result.rows == [(30.0,)]
    assert [s.tool for s in answer.steps] == ["list_tables", "describe_table", "run_sql"]
    assert answer.steps[2].args == {"query": SUM}
    assert "30.0" in answer.steps[2].output
    assert model.calls[0][0].type == "system" and answer.seconds >= 0


def test_fixes_its_own_error(toolbox):
    answer, model = run(
        toolbox,
        call("run_sql", query="select nope from mart_olist.mart_orders"),
        call("run_sql", query=SUM),
        AIMessage("Total is 30."),
    )
    assert answer.status == "answered" and answer.sql == SUM
    assert tool_messages(model, 1)[0].content.startswith("Error:")


def test_refusal(toolbox):
    answer, _ = run(toolbox, AIMessage(f"{REFUSAL_PREFIX} no cost data."))
    assert (answer.status, answer.sql, answer.result) == ("refused", None, None)


def test_refusal_after_exploring(toolbox):
    answer, _ = run(toolbox, call("list_tables"), AIMessage(f"{REFUSAL_PREFIX} no cost data."))
    assert answer.status == "refused"


def test_stops_at_the_limit(toolbox):
    answer, model = run(toolbox, *[call("list_tables") for _ in range(9)])
    assert answer.status == "gave_up" and answer.text
    assert len(answer.steps) == 8 and len(model.calls) == 9


def test_many_calls_in_one_reply(toolbox):
    many = AIMessage("", tool_calls=[call("list_tables").tool_calls[0] for _ in range(10)])
    answer, model = run(toolbox, many, call("list_tables"))
    assert answer.status == "gave_up" and len(answer.steps) == 8
    # every call is answered, also the ones that did not run
    replies = tool_messages(model, 1)
    assert [m.tool_call_id for m in replies] == [c["id"] for c in many.tool_calls]
    assert all("limit reached" in m.content for m in replies[8:])


def test_tool_call_written_as_text(toolbox):
    answer, _ = run(toolbox, AIMessage('{"name": "run_sql", "arguments": {"query": "select 1"}}'))
    assert answer.status == "no_query" and answer.steps == []


def test_empty_result_is_an_answer(toolbox):
    query = "select * from mart_olist.mart_orders where customer_state = 'ZZ'"
    answer, _ = run(toolbox, call("run_sql", query=query), AIMessage("Nothing matched."))
    assert answer.status == "answered" and answer.result.rows == []


def test_only_chosen_tools_are_offered(toolbox):
    answer, model = run(toolbox, call("list_tables"), AIMessage("."), tool_names=("run_sql",))
    assert [t["function"]["name"] for t in model.tools] == ["run_sql"]
    # a tool that was not offered does not run
    assert answer.steps[0].output.startswith("Error:")


def test_tokens_are_summed(toolbox):
    first = call("list_tables")
    first.usage_metadata = {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7}
    last = AIMessage(
        "Done.", usage_metadata={"input_tokens": 9, "output_tokens": 1, "total_tokens": 10}
    )
    answer, _ = run(toolbox, first, last)
    assert answer.tokens == 17


def test_larger_limit_is_reached(toolbox):
    replies = [call("list_tables") for _ in range(21)]
    answer, _ = run(toolbox, *replies, max_tool_calls=20)
    assert answer.status == "gave_up" and len(answer.steps) == 20


BAD_CALL = {"name": "run_sql", "args": "{", "id": "bad", "error": "bad JSON"}
BROKEN_REPLIES = [
    AIMessage(""),
    AIMessage("", invalid_tool_calls=[BAD_CALL]),
    AIMessage("Let me check.", invalid_tool_calls=[BAD_CALL]),
    AIMessage('{"name": "run_sql", "arguments": {"query": "select 1"}}'),
    AIMessage('<tool_call>{"name": "run_sql"}</tool_call>'),
]


@pytest.mark.parametrize("reply", BROKEN_REPLIES)
def test_broken_reply_after_a_query_is_not_an_answer(toolbox, reply):
    answer, _ = run(toolbox, call("run_sql", query=SUM), reply)
    assert answer.status == "gave_up" and answer.sql == SUM
    assert answer.text == "The model gave no usable answer."


@pytest.mark.parametrize("reply", BROKEN_REPLIES)
def test_broken_first_reply(toolbox, reply):
    answer, _ = run(toolbox, reply)
    assert answer.status == "no_query"
    assert answer.text == "The model gave no usable answer."


@pytest.mark.parametrize("text", ['{"name": "Olist"}', "[1, 2]", '{"name": ["run_sql"]}'])
def test_other_json_is_an_answer(toolbox, text):
    answer, _ = run(toolbox, call("run_sql", query=SUM), AIMessage(text))
    assert (answer.status, answer.text) == ("answered", text)


@pytest.mark.parametrize(
    "text",
    [
        "**CANNOT ANSWER:** no cost data.",
        "## Cannot answer: no cost data.",
        "\"'cannot answer: no cost data.'\"",
    ],
)
def test_refusal_with_markup(toolbox, text):
    answer, _ = run(toolbox, AIMessage(text))
    assert (answer.status, answer.text) == ("refused", text)


def test_tool_call_without_an_id(toolbox):
    first = AIMessage(
        "", tool_calls=[{"name": "list_tables", "args": {}, "id": None} for _ in range(2)]
    )
    answer, model = run(toolbox, first, AIMessage("Done."))
    assert len(answer.steps) == 2
    ids = [c["id"] for c in model.calls[1][-3].tool_calls]
    assert all(ids) and len(set(ids)) == 2
    assert [m.tool_call_id for m in tool_messages(model, 1)] == ids
