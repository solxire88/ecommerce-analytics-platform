"""Read-only access to the marts in the local DuckDB file."""

import pickle
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import duckdb
import yaml

from assistant import query_process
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
        self.db_path = str(Path(db_path).resolve())
        self.max_rows = max_rows
        self.timeout_s = timeout_s
        models = yaml.safe_load(Path(docs_path).read_text(encoding="utf-8"))["models"]
        self._docs = {model["name"]: model for model in models}
        # for our own metadata queries; model queries run in a child process
        self._connection = query_process.connect(self.db_path)
        rows = self._fetch(
            "select table_name from information_schema.tables where table_schema = ?", [SCHEMA]
        )
        # only documented marts are shown to the model
        self._marts = sorted(name for (name,) in rows if name in self._docs)
        if not self._marts:
            raise FileNotFoundError(f"The marts are not built in {db_path}. {BUILD_HINT}")

    def close(self) -> None:
        """Release the database file."""
        self._connection.close()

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
        )
        lines = [f"{SCHEMA}.{name}: {self.tables()[name]}", "Columns:"]
        for column, data_type in columns:
            line = f"- {column} ({data_type}): {docs.get(column, '')}"
            values = self._values(name, column) if data_type == "VARCHAR" else []
            if values:
                line += f" Values: {', '.join(values)}"
            lines.append(line)
        return "\n".join(lines)

    def run(self, sql: str) -> Result:
        """Check and run a query.

        Raises UnsafeQuery, TimeoutError, MemoryError, RuntimeError or duckdb.Error.
        """
        columns, rows = self._run_in_child(check_query(sql))
        return Result(columns, rows[: self.max_rows], len(rows) > self.max_rows)

    def _run_in_child(self, sql: str) -> tuple[list[str], list[tuple]]:
        try:
            child = subprocess.run(  # kills the child when the time is up
                [sys.executable, query_process.__file__],
                input=pickle.dumps((self.db_path, sql, self.max_rows)),
                capture_output=True,
                timeout=self.timeout_s,
            )
        except subprocess.TimeoutExpired as error:
            raise TimeoutError(
                f"Query stopped: over the time limit of {self.timeout_s} seconds. "
                "Send a simpler query."
            ) from error
        if child.returncode != 0 or not child.stdout:
            raise RuntimeError(
                "The query process stopped, probably out of memory. Send a smaller query."
            )
        reply = pickle.loads(child.stdout)
        if reply[0] == "ok":
            return reply[1], reply[2]
        raise _error(*reply[1:])

    def _values(self, table: str, column: str) -> list[str]:
        """Distinct values of a column, or nothing if there are too many."""
        rows = self._fetch(
            f'select distinct "{column}" from {SCHEMA}."{table}" '
            f'where "{column}" is not null order by 1 limit {MAX_VALUES + 1}',
            [],
        )
        return [value for (value,) in rows] if len(rows) <= MAX_VALUES else []

    def _fetch(self, sql: str, params: list) -> list[tuple]:
        with self._connection.cursor() as cursor:
            return cursor.execute(sql, params).fetchall()


def _error(name: str, message: str) -> Exception:
    """Rebuild an error sent by the child process."""
    kind = getattr(duckdb, name, None)
    if name in ("MemoryError", "OutOfMemoryException") or "bad_alloc" in message:
        message = f"Query needs too much memory. Send a smaller query. {message}".strip()
        kind = kind or MemoryError
    if not (isinstance(kind, type) and issubclass(kind, Exception)):
        kind = ValueError if name == "ValueError" else RuntimeError
    return kind(message)


def _one_line(text: str | None) -> str:
    return " ".join((text or "").split())
