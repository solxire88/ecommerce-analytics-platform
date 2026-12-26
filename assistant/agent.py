"""The agent loop: the model calls tools until it can answer."""

import json
import operator
import time
import uuid
from dataclasses import dataclass
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from assistant.prompts import REFUSAL_PREFIX, SYSTEM_PROMPT
from assistant.tools import TOOL_NAMES, Toolbox
from assistant.warehouse import Result

MAX_TOOL_CALLS = 8
NO_ANSWER = "The model gave no usable answer."


@dataclass
class Step:
    tool: str
    args: dict
    output: str


@dataclass
class Answer:
    status: str  # answered, refused, gave_up or no_query
    text: str
    sql: str | None
    result: Result | None
    steps: list[Step]
    tokens: int
    seconds: float


class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    steps: Annotated[list[Step], operator.add]
    sql: str | None
    result: Result | None


def ask(
    question: str,
    model,
    toolbox: Toolbox,
    *,
    system_prompt: str = SYSTEM_PROMPT,
    tool_names: tuple = TOOL_NAMES,
    max_tool_calls: int = MAX_TOOL_CALLS,
) -> Answer:
    """Answer one question. Errors of the model itself are not caught."""
    started = time.monotonic()
    graph = _build_graph(
        model.bind_tools(toolbox.specs(tool_names)), toolbox, tool_names, max_tool_calls
    )
    state = graph.invoke(
        {
            "messages": [SystemMessage(system_prompt), HumanMessage(question)],
            "steps": [],
            "sql": None,
            "result": None,
        },
        # each tool call takes at most two graph steps
        {"recursion_limit": 2 * max_tool_calls + 5},
    )

    reply = state["messages"][-1]
    text = str(reply.text).strip()
    if reply.tool_calls:
        status = "gave_up"
        text = f"Stopped after {max_tool_calls} tool calls without an answer."
    elif text.lstrip("*#\"' ").upper().startswith(REFUSAL_PREFIX):
        status = "refused"
    elif not text or reply.invalid_tool_calls or _is_tool_call(text):
        status = "no_query" if state["result"] is None else "gave_up"
        text = NO_ANSWER
    elif state["result"] is None:
        status = "no_query"
    else:
        status = "answered"

    return Answer(
        status=status,
        text=text,
        sql=state["sql"],
        result=state["result"],
        steps=state["steps"],
        # only model replies have usage_metadata
        tokens=sum(
            (getattr(m, "usage_metadata", None) or {}).get("total_tokens", 0)
            for m in state["messages"]
        ),
        seconds=time.monotonic() - started,
    )


def _is_tool_call(text: str) -> bool:
    """True when the model wrote a tool call as plain text."""
    if text.startswith("<tool_call>"):
        return True
    try:
        data = json.loads(text)
    except ValueError:
        return False
    return isinstance(data, dict) and data.get("name") in TOOL_NAMES


def _build_graph(model, toolbox: Toolbox, tool_names: tuple, max_tool_calls: int):
    def call_model(state: State) -> dict:
        reply = model.invoke(state["messages"])
        # some models send no id, but each call and its reply must share one
        for request in reply.tool_calls:
            request["id"] = request["id"] or f"call_{uuid.uuid4().hex}"
        return {"messages": [reply]}

    def call_tools(state: State) -> dict:
        messages, steps, update = [], [], {}
        # every call gets a reply, or the next model request is not valid
        for request in state["messages"][-1].tool_calls:
            name, args = request["name"], request["args"]
            if len(state["steps"]) + len(steps) >= max_tool_calls:
                output = "Not run: tool call limit reached."
            else:
                if name in tool_names:
                    output, result = toolbox.run(name, args)
                    if result is not None:
                        update = {"sql": args["query"], "result": result}
                else:
                    output = f"Error: unknown tool {name}. Tools: {', '.join(tool_names)}."
                steps.append(Step(name, args, output))
            messages.append(ToolMessage(output, tool_call_id=request["id"], name=name))
        return {"messages": messages, "steps": steps, **update}

    def next_node(state: State) -> str:
        if state["messages"][-1].tool_calls and len(state["steps"]) < max_tool_calls:
            return "tools"
        return END

    graph = StateGraph(State)
    graph.add_node("model", call_model)
    graph.add_node("tools", call_tools)
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", next_node, ["tools", END])
    graph.add_edge("tools", "model")
    return graph.compile()
