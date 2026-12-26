"""Run one query in a child process with limited memory, so model SQL cannot exhaust the machine.

The child runs this file as a script: the request comes in on stdin and the reply goes to stdout.
It imports little, because every query starts a new process. multiprocessing is not used, as it
would run the parent's main script again in every child.
"""

import pickle
import sys

import duckdb

# hard limit for the whole child process (Linux)
PROCESS_BYTES = 2_000_000_000
# the parent has no limit, so it only accepts results up to this size
RESULT_BYTES = 50_000_000
CONFIG = {
    # without external access off, a table name like mart_olist.csv reads a local file
    "enable_external_access": False,
    "lock_configuration": True,
    "memory_limit": "1GB",
    "threads": 2,
    "temp_directory": "",  # never spill to disk
}


def connect(db_path: str) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(db_path, read_only=True, config=CONFIG)


def limit_memory() -> None:
    """Only for the child. Does nothing where the limit is not available."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (PROCESS_BYTES, PROCESS_BYTES))
    except (ImportError, ValueError, OSError):  # Windows, macOS
        pass


def run(db_path: str, sql: str, max_rows: int) -> bytes:
    """Return a pickled ('ok', columns, rows) or ('error', class name, message)."""
    try:
        with connect(db_path) as connection:
            connection.execute(sql)
            columns = [column[0] for column in connection.description]
            reply = pickle.dumps(("ok", columns, connection.fetchmany(max_rows + 1)))
        if len(reply) > RESULT_BYTES:
            raise ValueError("The result is too large. Select fewer or shorter values.")
    except Exception as error:
        reply = pickle.dumps(("error", type(error).__name__, str(error)[:2000]))
    return reply


if __name__ == "__main__":
    limit_memory()
    sys.stdout.buffer.write(run(*pickle.load(sys.stdin.buffer)))
