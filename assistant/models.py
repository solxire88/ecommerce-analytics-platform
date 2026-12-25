"""Create the chat model from a short spec and explain its errors."""

import os

import anthropic
import duckdb
import httpx
import ollama
from langchain_anthropic import ChatAnthropic
from langchain_ollama import ChatOllama

DEFAULT_MODEL = os.environ.get("ASSISTANT_MODEL") or "ollama:qwen2.5:3b"


class ModelError(RuntimeError):
    """The model spec or its settings are not usable."""


def make_model(spec: str):
    """Return the chat model for 'ollama:<name>' or 'claude:<name>'."""
    provider, _, name = spec.partition(":")  # the name may hold a ':' tag
    if provider == "ollama" and name:
        return ChatOllama(model=name, temperature=0, num_ctx=8192)
    if provider == "claude" and name:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise ModelError("Set ANTHROPIC_API_KEY to use a Claude model.")
        # no sampling settings: some Claude models refuse them
        return ChatAnthropic(model=name, max_tokens=8000)
    raise ModelError(f"Unknown model: {spec}. Use ollama:<name> or claude:<name>.")


def explain(error: Exception, spec: str) -> str:
    """One line that tells the user what to do."""
    name = spec.partition(":")[2]
    message = " ".join(str(error).split())
    if isinstance(error, ollama.ResponseError):
        if error.status_code == 404:
            return f"Model {name} is not available. Run `ollama pull {name}`."
        if "does not support tools" in message:
            return (
                f"Model {name} cannot use tools. "
                f"Use a model whose `ollama show {name}` lists tools."
            )
        return f"Ollama error: {message}"
    if isinstance(error, duckdb.Error):
        return (
            f"Cannot open the database: {message.rstrip('.')}. "
            "Close other programs using it, or rebuild with make local-build."
        )
    if isinstance(error, anthropic.APIError):
        return f"Claude API error: {message}"
    # the streaming client raises the httpx error, other calls raise ConnectionError
    if isinstance(error, (ConnectionError, httpx.ConnectError)):
        return "Cannot reach Ollama. Start it with `ollama serve`."
    if isinstance(error, httpx.HTTPError):
        return f"Lost the connection to the model: {message}"
    return message
