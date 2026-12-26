import shutil
import tomllib
from pathlib import Path

import duckdb
import pytest

pytest.importorskip("langgraph")
pytest.importorskip("streamlit")

from assistant_fakes import ScriptedModel, call  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from assistant import models  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "assistant" / "dashboard.py")
BY_STATE = "select customer_state, sum(gmv) as gmv from mart_olist.mart_orders group by 1 order by 2"


@pytest.fixture
def script(monkeypatch, db):
    """Point the page at the test database and replace the model with scripted replies."""
    monkeypatch.setenv("ASSISTANT_DB", str(db))
    specs = []

    def set_replies(*replies):
        def make(spec):
            specs.append(spec)
            return ScriptedModel(list(replies))

        monkeypatch.setattr(models, "make_model", make)
        return specs

    return set_replies


def ask_page(question="GMV by state?", model=None) -> AppTest:
    page = AppTest.from_file(APP, default_timeout=60).run()
    page.text_input[0].set_value(question)
    if model:
        page.selectbox[0].set_value(model)
    page.button[0].click().run()
    assert not page.exception
    return page


def texts(page) -> str:
    return "\n".join(element.value for element in page.text)


def charts(page) -> int:
    return len(page.get("vega_lite_chart")) + len(page.get("arrow_vega_lite_chart"))


def test_shows_answer_sql_rows_and_chart(script):
    script(call("run_sql", query=BY_STATE), AIMessage("RJ has the most."))
    page = ask_page()
    assert "RJ has the most." in texts(page)
    assert page.code[0].value == BY_STATE
    assert page.dataframe[0].value.to_dict("list") == {
        "customer_state": ["SP", "RJ"],
        "gmv": [10.0, 20.0],
    }
    assert charts(page) == 1
    assert not page.warning and not page.error


def test_one_number_has_no_chart(script):
    script(call("run_sql", query="select 1 as x"), AIMessage("One."))
    assert charts(ask_page()) == 0


def test_model_and_data_text_is_never_markdown(script):
    bad = "![x](https://example.invalid/a.png) [link](https://example.invalid) <img src=x>"
    sql = f"select '{bad}' as \"{bad}\""
    script(call("describe_table", table=bad), call("run_sql", query=sql), AIMessage(bad))
    page = ask_page(question=bad)
    assert bad in texts(page)
    assert page.dataframe[0].value.iloc[0, 0] == bad
    rendered = [*page.markdown, *page.caption, *page.warning, *page.error, *page.subheader]
    assert not [element for element in rendered if "example.invalid" in element.value]
    assert not [element for element in page.expander if "example.invalid" in element.label]


def test_refusal_is_not_shown_as_an_answer(script):
    script(AIMessage("CANNOT ANSWER: there is no cost data."))
    page = ask_page("What is the profit?")
    assert "refused (this is not an answer)" in page.warning[0].value
    assert "there is no cost data" in texts(page)
    assert not page.dataframe and "Answer" not in [s.value for s in page.subheader]


def test_gave_up_shows_the_last_query_without_a_chart(script):
    script(call("run_sql", query=BY_STATE), *[call("list_tables") for _ in range(8)])
    page = ask_page()
    assert "gave_up (this is not an answer)" in page.warning[0].value
    assert "Last query that ran (not an answer)" in [s.value for s in page.subheader]
    assert charts(page) == 0


def test_write_query_is_refused_by_the_guard(script, db):
    script(call("run_sql", query="delete from mart_olist.mart_orders"), AIMessage("Done."))
    page = ask_page()
    assert any("Only SELECT queries are allowed" in code.value for code in page.code)
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("select count(*) from mart_olist.mart_orders").fetchone() == (2,)


def test_repeated_names_and_odd_values(script):
    sql = "select 1 as x, [1, 2] as x, repeat('a', 5000) as y, 2::hugeint << 80 as z"
    script(call("run_sql", query=sql), AIMessage("Done."))
    row = ask_page().dataframe[0].value
    assert list(row.columns) == ["x", "x (2)", "y", "z"]
    assert len(row["y"][0]) == 2000 and row["z"][0] == str(2 << 80)


def test_long_result_says_it_is_cut(script):
    sql = "select unnest(range(500)) as n"
    script(call("run_sql", query=sql), AIMessage("Many."))
    page = ask_page()
    assert len(page.dataframe[0].value) == 200
    assert "Only the first 200 rows." in [c.value for c in page.caption]


def test_uses_the_chosen_model(script):
    specs = script(AIMessage("CANNOT ANSWER: no."))
    ask_page(model="ollama:granite4:3b")
    assert specs == ["ollama:granite4:3b"]


def test_blank_question(script):
    specs = script()
    page = ask_page("   ")
    assert page.warning[0].value == "Please ask a question." and not specs


@pytest.mark.parametrize(
    "error, expected",
    [
        (ConnectionError("refused"), "ollama serve"),
        (ZeroDivisionError("![x](https://example.invalid)"), "Unexpected error: ZeroDivisionError"),
    ],
)
def test_model_errors_are_explained(script, monkeypatch, error, expected):
    script()

    def broken(spec):
        raise error

    monkeypatch.setattr(models, "make_model", broken)
    page = ask_page()
    assert page.error[0].value == "The question could not be answered."
    assert expected in texts(page)


def test_missing_database(script, monkeypatch, tmp_path):
    script()
    monkeypatch.setenv("ASSISTANT_DB", str(tmp_path / "none.duckdb"))
    assert "make local-build" in texts(ask_page())


def test_database_is_released_after_the_answer(script, db):
    script(call("run_sql", query="select 1 as x"), AIMessage("One."))
    ask_page()
    # a writer can only open the file when no connection of this process is left
    with duckdb.connect(str(db)) as con:
        con.execute("insert into mart_olist.mart_orders values ('c', 'MG', 1.0)")


@pytest.mark.skipif(not shutil.which("make"), reason="needs make")
def test_make_target_and_config_stay_local():
    root = Path(APP).parents[1]
    assert "python -m streamlit run assistant/dashboard.py" in (root / "Makefile").read_text()
    assert 'address = "127.0.0.1"' in (root / ".streamlit" / "config.toml").read_text()


def test_theme_fonts_are_served_from_the_repository():
    root = Path(APP).parents[1]
    config = tomllib.loads((root / ".streamlit" / "config.toml").read_text())
    urls = [face["url"] for face in config["theme"]["fontFaces"]]
    assert urls and all(url.startswith("app/static/") for url in urls)
    assert all((root / "assistant" / url.removeprefix("app/")).is_file() for url in urls)
    assert config["server"]["enableStaticServing"]
