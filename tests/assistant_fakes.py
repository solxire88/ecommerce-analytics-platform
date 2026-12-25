"""A scripted stand-in for the chat model, so tests need no LLM."""

from itertools import count

from langchain_core.messages import AIMessage

_ids = count()


def call(name: str, **args) -> AIMessage:
    """A reply that asks for one tool."""
    tool_call = {"name": name, "args": args, "id": f"call_{next(_ids)}"}
    return AIMessage(content="", tool_calls=[tool_call])


class ScriptedModel:
    def __init__(self, replies: list[AIMessage]):
        self.replies = list(replies)
        self.tools: list[dict] = []
        self.calls: list[list] = []

    def bind_tools(self, tools: list[dict]) -> "ScriptedModel":
        self.tools = tools
        return self

    def invoke(self, messages: list) -> AIMessage:
        self.calls.append(list(messages))
        return self.replies.pop(0)
