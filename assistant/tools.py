"""The three tools the model can call, and their specs."""

from assistant.sql_guard import SCHEMA
from assistant.warehouse import Result, Warehouse

TOOL_NAMES = ("list_tables", "describe_table", "run_sql")
# the model sees fewer rows than the user gets
SHOWN_ROWS = 50
# and less text, so one large value cannot fill its context
CELL_CHARS = 200
TEXT_CHARS = 8000


def _spec(name: str, description: str, **params: str) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {
                    key: {"type": "string", "description": text} for key, text in params.items()
                },
                "required": list(params),
            },
        },
    }


SPECS = {
    "list_tables": _spec("list_tables", "List the tables with a short description of each."),
    "describe_table": _spec(
        "describe_table",
        "Show the columns of one table: type, meaning and, for categories, the values.",
        table=f"Table name, for example {SCHEMA}.mart_orders",
    ),
    "run_sql": _spec(
        "run_sql",
        "Run one DuckDB SELECT query and return the rows.",
        query=f"A single SELECT. Write tables as {SCHEMA}.<table>.",
    ),
}


class Toolbox:
    def __init__(self, warehouse: Warehouse):
        self.warehouse = warehouse

    def specs(self, names: tuple[str, ...] = TOOL_NAMES) -> list[dict]:
        return [SPECS[name] for name in names]

    def run(self, name: str, args: dict) -> tuple[str, Result | None]:
        """Return the text for the model, and the result for run_sql. Errors become text."""
        try:
            if name == "list_tables":
                return _cap(self._list_tables()), None
            if name == "describe_table":
                return _cap(self.warehouse.describe(_text_arg(args, "table"))), None
            if name == "run_sql":
                result = self.warehouse.run(_text_arg(args, "query"))
                return _result_text(result), result
            return f"Error: unknown tool {name}. Tools: {', '.join(TOOL_NAMES)}.", None
        except Exception as error:  # the model gets the message and can try again
            return _cap(f"Error: {error}"), None

    def _list_tables(self) -> str:
        return "\n".join(
            f"{SCHEMA}.{name}: {description}"
            for name, description in self.warehouse.tables().items()
        )


def _text_arg(args: dict, key: str) -> str:
    value = args.get(key) if isinstance(args, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Send the argument '{key}' as text.")
    return value


def _cap(text: str, limit: int = TEXT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]}... (cut)"


def _result_text(result: Result) -> str:
    count = len(result.rows)
    if not count:
        return "0 rows. Nothing matched."
    lines = [" | ".join(_cap(column, CELL_CHARS) for column in result.columns)]
    lines += [
        " | ".join("null" if value is None else _cap(str(value), CELL_CHARS) for value in row)
        for row in result.rows[:SHOWN_ROWS]
    ]
    if result.truncated:
        total = f"More than {count} rows; only the first {count} were kept."
    else:
        total = f"{count} rows."
    if count > SHOWN_ROWS:
        total += f" Showing the first {SHOWN_ROWS}."
    # the row count stays even when the table is cut
    return f"{_cap(chr(10).join(lines))}\n{total}"
