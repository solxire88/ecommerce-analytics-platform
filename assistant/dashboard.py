"""Ask the data in a browser: make ask-ui

Model replies and database values are untrusted. They are only shown with elements that do not
read markdown or HTML (st.text, st.code, st.dataframe and charts), so they cannot load images or
show links.
"""

import os
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
import streamlit as st

from assistant.__main__ import ERRORS
from assistant.agent import Answer, ask
from assistant.models import DEFAULT_MODEL, explain, make_model
from assistant.tools import Toolbox
from assistant.warehouse import Result, Warehouse

# the Feira logo files. They are fixed files of this repository, never model or database text.
BRAND = Path(__file__).parent / "brand"
# the local models with results in assistant/eval/results
LOCAL_MODELS = ("ollama:qwen2.5:3b", "ollama:granite4:3b")
# more text in one cell would only slow the browser down
CELL_CHARS = 2000
CHART_ROWS = 50
# chart libraries read some characters in column names as syntax
PLAIN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_ ]*")


def main() -> None:
    st.set_page_config(page_title="Ask the market | Feira", page_icon=BRAND / "favicon.svg")
    _header()
    db_path = os.environ.get("ASSISTANT_DB") or "data/olist.duckdb"

    with st.form("ask"):
        question = st.text_input("Question", placeholder="How many valid orders were placed in 2017?")
        model = st.selectbox(
            "Model",
            list(dict.fromkeys((DEFAULT_MODEL, *LOCAL_MODELS))),
            accept_new_options=True,
            help="ollama:<name> runs on this machine. claude:<name> sends the question and "
            "query results to Anthropic and needs ANTHROPIC_API_KEY.",
        )
        submitted = st.form_submit_button("Ask", type="primary")

    if submitted:
        # an old answer must not stay under a new question
        st.session_state.pop("reply", None)
        if question.strip():
            st.session_state.reply = _reply(question.strip(), model or DEFAULT_MODEL, db_path)
        else:
            st.warning("Please ask a question.")

    reply = st.session_state.get("reply")
    if reply is None:
        return
    asked, used, answer, error = reply
    st.text(f"Question: {asked}\nModel: {used}")
    if error is not None:
        st.error("The question could not be answered.")
        st.text(error)
    else:
        _show(answer)


def _header() -> None:
    mark = "mark-dark.svg" if st.context.theme.type == "dark" else "mark.svg"
    st.image(BRAND / "awning.svg", width="stretch")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.image(BRAND / mark, width=48)
        st.title("Ask the market", anchor=False, width="content")
    st.caption("The model can be wrong. Check the SQL before you use a number.")
    st.caption("Feira answers from the public Olist dataset.")


def _reply(question: str, spec: str, db_path: str) -> tuple:
    """Return (question, model, answer, error text). One of the last two is None."""
    warehouse = None
    try:
        warehouse = Warehouse(db_path)
        with st.spinner("Working. A local model can take minutes."):
            answer = ask(question, make_model(spec), Toolbox(warehouse))
        return question, spec, answer, None
    except ERRORS as error:
        return question, spec, None, explain(error, spec)
    except Exception as error:  # Streamlit would render the message of an uncaught error
        return question, spec, None, f"Unexpected error: {type(error).__name__}: {error}"
    finally:
        if warehouse is not None:
            warehouse.close()  # so the database can be rebuilt while the page is open


def _show(answer: Answer) -> None:
    answered = answer.status == "answered"
    # the status comes first: other replies can carry SQL and rows too
    if answered:
        st.subheader("Answer")
    elif answer.status == "refused":
        st.warning("Status: refused (this is not an answer)")
    elif answer.status == "gave_up":
        st.warning("Status: gave_up (this is not an answer)")
    else:
        st.warning("Status: no_query (this is not an answer)")
    st.text(answer.text)

    if answer.sql is not None:
        st.subheader("SQL" if answered else "Last query that ran (not an answer)")
        st.code(answer.sql, language="sql", wrap_lines=True)
    if answer.result is not None:
        st.subheader("Rows")
        _show_rows(answer.result, chart=answered)

    with st.expander("Steps"):
        for number, step in enumerate(answer.steps, 1):
            st.code(f"{number}. {step.tool} {step.args}\n{step.output}", language=None)
    st.caption(f"{answer.seconds:.1f} s, {answer.tokens} tokens")


def _show_rows(result: Result, chart: bool) -> None:
    if not result.rows:
        st.text("0 rows. Nothing matched.")
        return
    frame = _frame(result)
    if chart:
        _show_chart(frame)
    st.dataframe(frame, hide_index=True)
    if result.truncated:
        st.caption(f"Only the first {len(result.rows)} rows.")


def _frame(result: Result) -> pd.DataFrame:
    names = []
    for column in result.columns:
        name, number = column, 1
        while name in names:  # a query can repeat a name, a table cannot
            number += 1
            name = f"{column} ({number})"
        names.append(name)
    rows = [[_value(value) for value in row] for row in result.rows]
    return pd.DataFrame(rows, columns=names)


def _value(value):
    """Keep numbers and dates, and turn anything else into limited text."""
    if value is None or isinstance(value, (bool, float, date, datetime)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, int) and -(2**63) <= value < 2**63:
        return value
    return str(value)[:CELL_CHARS]


def _show_chart(frame: pd.DataFrame) -> None:
    """A chart only for the plain case: one label or date column and one number column."""
    if len(frame.columns) != 2 or not 2 <= len(frame) <= CHART_ROWS:
        return
    x, y = frame.columns
    if not (PLAIN_NAME.fullmatch(x) and PLAIN_NAME.fullmatch(y)):
        return
    values = frame[y]
    if not pd.api.types.is_numeric_dtype(values) or pd.api.types.is_bool_dtype(values):
        return
    labels = frame[x]
    if labels.duplicated().any():
        return
    if all(isinstance(label, date) and not pd.isna(label) for label in labels):
        st.line_chart(frame, x=x, y=y)
    elif all(isinstance(label, str) for label in labels):
        st.bar_chart(frame, x=x, y=y, sort=False)  # keep the order of the query


if __name__ == "__main__":
    main()
