"""Read-only access to the marts in the local DuckDB file."""

import threading
from dataclasses import dataclass
from pathlib import Path

import duckdb
import yaml

from assistant.sql_guard import SCHEMA, check_query

DOCS_PATH = (
    Path(__file__).resolve().parents[1]
    / "transformation/dbt/models/marts/serving/_serving__models.yml"
)
# text columns with up to this many values get them listed
MAX_VALUES = 30
BUILD_HINT = "Run `make local-load` then `make local-build`."


@dataclass
class Result:
    columns: list[str]
    rows: list[tuple]
    truncated: bool


class Warehouse:
    def __init__(
        self,
        db_path: Path,
        docs_path: Path = DOCS_PATH,
        max_rows: int = 200,
        timeout_s: float = 30,
    ):
        if not Path(db_path).is_file():
            raise FileNotFoundError(f"No database at {db_path}. {BUILD_HINT}")
        self.max_rows = max_rows
        self.timeout_s = timeout_s
        models = yaml.safe_load(Path(docs_path).read_text(encoding="utf-8"))["models"]
        self._docs = {model["name"]: model for model in models}
        # without external access off, a table name like mart_olist.csv reads a local file
        self._connection = duckdb.connect(
            str(db_path),
            read_only=True,
            config={"enable_external_access": False, "lock_configuration": True},
        )
        rows = self._fetch(
            "select table_name from information_schema.tables where table_schema = ?", [SCHEMA]
        ).rows
        # only documented marts are shown to the model
        self._marts = sorted(name for (name,) in rows if name in self._docs)
        if not self._marts:
            raise FileNotFoundError(f"The marts are not built in {db_path}. {BUILD_HINT}")

    def tables(self) -> dict[str, str]:
        """Return mart name: description."""
        return {name: _one_line(self._docs[name].get("description")) for name in self._marts}

    def describe(self, table: str) -> str:
        name = table.strip().lower().removeprefix(f"{SCHEMA}.")
        if name not in self._marts:
            raise ValueError(f"Unknown table: {table}. Tables: {', '.join(self._marts)}.")

        docs = {
            column["name"]: _one_line(column.get("description"))
            for column in self._docs[name].get("columns", [])
        }
        columns = self._fetch(
            "select column_name, data_type from information_schema.columns "
            "where table_schema = ? and table_name = ? order by ordinal_position",
            [SCHEMA, name],
        ).rows
        lines = [f"{SCHEMA}.{name}: {self.tables()[name]}", "Columns:"]
        for column, data_type in columns:
            line = f"- {column} ({data_type}): {docs.get(column, '')}"
            values = self._values(name, column) if data_type == "VARCHAR" else []
            if values:
                line += f" Values: {', '.join(values)}"
            lines.append(line)
        return "\n".join(lines)

    def run(self, sql: str) -> Result:
        """Check and run a query. Raises UnsafeQuery, TimeoutError or duckdb.Error."""
        return self._fetch(check_query(sql), limit=self.max_rows)

    def _values(self, table: str, column: str) -> list[str]:
        """Distinct values of a column, or nothing if there are too many."""
        rows = self._fetch(
            f'select distinct "{column}" from {SCHEMA}."{table}" '
            f'where "{column}" is not null order by 1 limit {MAX_VALUES + 1}'
        ).rows
        return [value for (value,) in rows] if len(rows) <= MAX_VALUES else []

    def _fetch(self, sql: str, params: list | None = None, limit: int | None = None) -> Result:
        # a cursor per query, so the timer can only stop its own query
        with self._connection.cursor() as cursor:
            timer = threading.Timer(self.timeout_s, cursor.interrupt)
            timer.start()
            try:
                cursor.execute(sql, params)
                columns = [column[0] for column in cursor.description]
                rows = cursor.fetchall() if limit is None else cursor.fetchmany(limit + 1)
            except duckdb.InterruptException as error:
                raise TimeoutError(
                    f"Query stopped: over the time limit of {self.timeout_s} seconds. "
                    "Send a simpler query."
                ) from error
            finally:
                timer.cancel()
                timer.join()  # never interrupt a closed cursor
        truncated = limit is not None and len(rows) > limit
        return Result(columns, rows[:limit], truncated)


def _one_line(text: str | None) -> str:
    return " ".join((text or "").split())
