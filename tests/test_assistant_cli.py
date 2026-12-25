import os
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("langgraph")

import anthropic  # noqa: E402
import httpx  # noqa: E402
import ollama  # noqa: E402
from assistant_fakes import ScriptedModel, call  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

from assistant import __main__ as cli  # noqa: E402
from assistant.__main__ import main  # noqa: E402
from assistant.models import ModelError, explain, make_model  # noqa: E402

SUM = "select sum(gmv) from mart_olist.mart_orders"


@pytest.fixture
def script(monkeypatch):
    """Replace the real model with scripted replies (or with an error)."""

    def set_replies(*replies):
        monkeypatch.setattr(cli, "make_model", lambda spec: ScriptedModel(list(replies)))

    return set_replies


def test_ollama_spec_keeps_the_tag():
    m = make_model("ollama:qwen2.5:3b")
    assert (m.model, m.temperature, m.num_ctx) == ("qwen2.5:3b", 0, 8192)


def test_claude_has_no_sampling_settings(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    m = make_model("claude:claude-opus-5-6")
    assert (m.model, m.max_tokens) == ("claude-opus-5-6", 8000)
    assert (m.temperature, m.top_p, m.top_k) == (None, None, None)


def test_claude_needs_a_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ModelError, match="ANTHROPIC_API_KEY"):
        make_model("claude:claude-opus-5-6")


@pytest.mark.parametrize("spec", ["gpt", "ollama:", "claude:", "openai:gpt"])
def test_unknown_spec(spec):
    with pytest.raises(ModelError, match="ollama:"):
        make_model(spec)


def test_blank_question(capsys):
    assert main(["   "]) == 2 and "question" in capsys.readouterr().err.lower()


def test_explain_ollama_down():
    assert "ollama serve" in explain(ConnectionError("refused"), "ollama:x")


def test_explain_model_not_pulled():
    assert "ollama pull x" in explain(ollama.ResponseError("model 'x' not found", 404), "ollama:x")


def test_explain_other_errors_on_one_line():
    request = httpx.Request("POST", "https://example.invalid")
    for error in (
        ollama.ResponseError("x does not support tools\nsecond line", 400),
        anthropic.APIConnectionError(message="no\nnetwork", request=request),
    ):
        line = explain(error, "ollama:x")
        assert "\n" not in line and "ollama pull" not in line


def test_prints_sql_rows_and_answer(db, script, capsys):
    script(call("run_sql", query=SUM), AIMessage("Total is 30."))
    assert main(["What is the total GMV?", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Status: answered\n")
    assert SUM in out and "30.0" in out and "Total is 30." in out
    assert "Steps:" not in out


def test_prints_steps_on_request(db, script, capsys):
    script(call("list_tables"), call("run_sql", query=SUM), AIMessage("Total is 30."))
    assert main(["GMV?", "--db", str(db), "--steps"]) == 0
    out = capsys.readouterr().out
    assert "Steps:" in out and "1. list_tables" in out and "2. run_sql" in out


def test_other_status_is_not_shown_as_an_answer(db, script, capsys):
    script(call("run_sql", query=SUM), *[call("list_tables") for _ in range(8)])
    assert main(["GMV?", "--db", str(db)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Status: gave_up (this is not an answer)\n")
    assert "Last query that ran (not an answer):" in out and SUM in out


def test_model_error_is_one_line(db, monkeypatch, capsys):
    def broken(spec):
        raise ConnectionError("refused")

    monkeypatch.setattr(cli, "make_model", broken)
    assert main(["GMV?", "--db", str(db), "--model", "ollama:x"]) == 1
    err = capsys.readouterr().err
    assert "ollama serve" in err and err.count("\n") == 1


def test_missing_database(tmp_path, capsys):
    assert main(["GMV?", "--db", str(tmp_path / "none.duckdb")]) == 1
    assert "make local-build" in capsys.readouterr().err


def test_ollama_down_with_the_real_client(db, monkeypatch, capsys):
    # nothing listens on port 1; the streaming client raises an httpx error here
    monkeypatch.setenv("OLLAMA_HOST", "127.0.0.1:1")
    assert main(["GMV?", "--db", str(db), "--model", "ollama:x"]) == 1
    err = capsys.readouterr().err
    assert "ollama serve" in err and err.count("\n") == 1


def test_explain_lost_connection():
    line = explain(httpx.ReadError("reset by peer"), "ollama:x")
    assert "reset by peer" in line and "ollama serve" not in line


def test_broken_database_is_one_line(tmp_path, capsys):
    path = tmp_path / "broken.duckdb"
    path.write_bytes(b"not a database" * 1000)
    assert main(["GMV?", "--db", str(path)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Cannot open the database: ") and err.count("\n") == 1
    assert "make local-build" in err


@pytest.mark.skipif(not shutil.which("make"), reason="needs make")
@pytest.mark.parametrize("from_env", [False, True])
def test_make_ask_keeps_the_question(tmp_path, from_env):
    question = """orders over R$100 $(HOME) ${x} $$ "quoted" 'too'"""
    stub = tmp_path / "python"
    stub.write_text('#!/bin/sh\nprintf %s "$3"\n')
    stub.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in ("Q", "MAKEFLAGS", "MAKELEVEL")}
    env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"
    command = ["make", "-s", "--no-print-directory", "ask"]
    if from_env:
        env["Q"] = question
    else:
        command.append(f"Q={question}")
    root = Path(__file__).resolve().parents[1]
    done = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, check=True)
    assert done.stdout == question


def test_ctrl_c(db, script, monkeypatch, capsys):
    def interrupted(*args):
        raise KeyboardInterrupt

    script()
    monkeypatch.setattr(cli, "ask", interrupted)
    assert main(["GMV?", "--db", str(db)]) == 130
    assert capsys.readouterr().err == "Stopped.\n"


def test_control_characters_are_removed(db, script, capsys):
    # ESC, BEL, carriage return, DEL and the one byte C1 form of ESC [
    bad = "\x1b[2J\x07\r\x7f\x9b"
    sql = f"select 'a{bad}b\tc' as x -- {bad}"
    script(call("run_sql", query=sql), AIMessage(f"Done{bad}.\nSecond\tline"))
    assert main(["GMV?", "--db", str(db), "--steps"]) == 0
    out = capsys.readouterr().out
    assert not [c for c in out if c not in "\n\t" and (ord(c) < 32 or 127 <= ord(c) < 160)]
    assert "Done[2J.\nSecond\tline" in out and "a[2Jb\tc" in out


def test_a_cell_stays_on_one_line(db, script, capsys):
    sql = "select 'one' || chr(10) || 'two' || chr(13) || chr(10) || 'three' as x, 1 as y"
    script(call("run_sql", query=sql), AIMessage("Done."))
    assert main(["GMV?", "--db", str(db)]) == 0
    assert "\nx | y\none two three | 1\n" in capsys.readouterr().out


def test_explain_model_without_tools():
    error = ollama.ResponseError("registry.ollama.ai/library/x does not support tools", 400)
    line = explain(error, "ollama:x")
    assert "`ollama show x`" in line and "tools" in line and "\n" not in line
