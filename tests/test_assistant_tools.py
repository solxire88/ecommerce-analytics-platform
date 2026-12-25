import pickle
import subprocess
import sys

import duckdb
import pytest

from assistant import query_process
from assistant.tools import TOOL_NAMES, Toolbox
from assistant.warehouse import Warehouse

DOCS = """
version: 2
models:
  - name: mart_orders
    description: One row per order
    columns:
      - name: order_id
        description: Order key
      - name: customer_state
        description: Two letter state
      - name: gmv
        description: Item value plus freight
"""


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("create schema mart_olist")
        con.execute("create schema raw_olist")
        con.execute(
            "create table mart_olist.mart_orders"
            "(order_id varchar, customer_state varchar, gmv double)"
        )
        con.execute("insert into mart_olist.mart_orders values ('a','SP',10.0), ('b','RJ',20.0)")
        con.execute("create table mart_olist.fact_orders (order_id varchar)")
        con.execute("create table raw_olist.orders (order_id varchar)")
    return path


@pytest.fixture
def docs(tmp_path):
    path = tmp_path / "docs.yml"
    path.write_text(DOCS)
    return path


@pytest.fixture
def warehouse(db, docs):
    return Warehouse(db, docs)


@pytest.fixture
def toolbox(warehouse):
    return Toolbox(warehouse)


def test_run_returns_rows(warehouse):
    r = warehouse.run("select sum(gmv) as total from mart_olist.mart_orders")
    assert (r.columns, r.rows, r.truncated) == (["total"], [(30.0,)], False)


def test_rows_are_capped(db, docs):
    r = Warehouse(db, docs, max_rows=1).run("select * from mart_olist.mart_orders")
    assert len(r.rows) == 1 and r.truncated


def test_slow_query_is_stopped(db, docs):
    # small lists: range() is built in one step that uses memory and cannot be stopped
    warehouse = Warehouse(db, docs, timeout_s=1)
    text, result = Toolbox(warehouse).run("run_sql", {"query":
        "with a as (select unnest(range(100000)) x), b as (select unnest(range(100000)) y) "
        "select count(*) from a, b where x + y < 0"})
    assert result is None and "time limit" in text
    # the next query still works
    assert warehouse.run("select count(*) from mart_olist.mart_orders").rows == [(2,)]


def _error_then_works(warehouse, query):
    text, result = Toolbox(warehouse).run("run_sql", {"query": query})
    assert result is None and text.startswith("Error:") and "memory" in text.lower()
    assert warehouse.run("select count(*) from mart_olist.mart_orders").rows == [(2,)]


def test_big_sort_runs_out_of_memory(warehouse):
    _error_then_works(warehouse,
        "with a as (select unnest(range(100000)) x), b as (select unnest(range(100000)) y) "
        "select x, y from a, b order by x + y desc")


# the hard process limit only exists on Linux
@pytest.mark.skipif(sys.platform != "linux", reason="needs RLIMIT_AS")
def test_big_range_runs_out_of_memory(warehouse):
    # one large step, which memory_limit does not count; fails at once under the process limit
    _error_then_works(warehouse, "select count(*) from (select unnest(range(150000000)) x)")


@pytest.mark.skipif(sys.platform != "linux", reason="needs RLIMIT_AS")
def test_query_script_limits_its_memory(db):
    code = (
        "import resource, runpy, sys; runpy.run_path(sys.argv[1], run_name='__main__'); "
        "sys.stderr.write(str(resource.getrlimit(resource.RLIMIT_AS)[0]))"
    )
    child = subprocess.run(
        [sys.executable, "-c", code, query_process.__file__],
        input=pickle.dumps((str(db), "select 1", 5)),
        capture_output=True,
        timeout=30,
        check=True,
    )
    assert 0 < int(child.stderr) <= query_process.PROCESS_BYTES
    assert pickle.loads(child.stdout) == ("ok", ["1"], [(1,)])


@pytest.mark.skipif(sys.platform != "linux", reason="needs RLIMIT_AS")
def test_parent_limit_is_not_changed(warehouse):
    import resource

    before = resource.getrlimit(resource.RLIMIT_AS)
    warehouse.run("select count(*) from mart_olist.mart_orders")
    assert resource.getrlimit(resource.RLIMIT_AS) == before


def test_runs_where_the_limit_cannot_be_set(monkeypatch):
    resource = pytest.importorskip("resource")

    def refuse(*args):
        raise ValueError("not supported")

    monkeypatch.setattr(resource, "setrlimit", refuse)
    query_process.limit_memory()
    monkeypatch.setitem(sys.modules, "resource", None)  # as on Windows
    query_process.limit_memory()


def test_dead_query_process_is_an_error(toolbox, tmp_path, monkeypatch):
    script = tmp_path / "die.py"
    script.write_text("import os\nos._exit(1)\n")
    with monkeypatch.context() as patch:
        patch.setattr(query_process, "__file__", str(script))
        text, result = toolbox.run("run_sql", {"query": "select 1"})
    assert result is None and text.startswith("Error:") and "stopped" in text
    assert toolbox.run("run_sql", {"query": "select 1"})[1].rows == [(1,)]


def test_huge_result_is_refused(toolbox):
    query = "select repeat('a', 1000000) from (select unnest(range(100)) x)"
    text, result = toolbox.run("run_sql", {"query": query})
    assert result is None and "too large" in text


def test_long_values_are_cut_in_the_text(toolbox):
    query = "select repeat('a', 100000) as long, 'short' as s"
    text, result = toolbox.run("run_sql", {"query": query})
    assert len(text) < 400 and "cut" in text and "short" in text and "1 rows" in text
    assert result.rows == [("a" * 100000, "short")]


def test_whole_text_is_capped(toolbox):
    columns = ", ".join(f"repeat('b', 150) as c{i}" for i in range(20))
    query = f"select {columns} from (select unnest(range(40)) x)"
    text, result = toolbox.run("run_sql", {"query": query})
    assert len(text) <= 8200 and "cut" in text and "40 rows" in text
    assert len(result.rows) == 40


def test_long_error_is_capped(toolbox):
    text, _ = toolbox.run("describe_table", {"table": "x" * 100000})
    assert text.startswith("Error:") and len(text) <= 8200 and "cut" in text


def test_local_files_cannot_be_read(toolbox, tmp_path, monkeypatch):
    # this name passes the guard, and DuckDB would open it as a file
    monkeypatch.chdir(tmp_path)
    (tmp_path / "mart_olist.csv").write_text("secret\nhunter2\n")
    text, result = toolbox.run("run_sql", {"query": "select * from mart_olist.csv"})
    assert result is None and text.startswith("Error:") and "hunter2" not in text


@pytest.mark.parametrize("sql", [
    "set enable_external_access = true",
    "set threads = 1",
    "create table mart_olist.t (x int)",
])
def test_connection_is_locked_down(warehouse, sql):
    # checked below the guard, on the connection itself
    with pytest.raises(duckdb.Error):
        warehouse._connection.execute(sql)


def test_connection_limits(warehouse):
    # model queries use the same connect()
    row = warehouse._connection.execute(
        "select current_setting('memory_limit'), current_setting('threads'), "
        "current_setting('temp_directory')"
    ).fetchone()
    assert row == ("953.6 MiB", 2, "")


def test_describe_has_columns_docs_and_values(warehouse):
    text = warehouse.describe("mart_orders")
    assert "customer_state" in text and "SP" in text and "One row per order" in text
    assert "Item value plus freight" in text
    assert warehouse.describe("mart_olist.mart_orders") == text


def test_describe_skips_values_of_large_columns(db, docs):
    with duckdb.connect(str(db)) as con:
        con.execute(
            "insert into mart_olist.mart_orders "
            "select 'id' || i, 'SP', 1.0 from range(40) t(i)"
        )
    text = Warehouse(db, docs).describe("mart_orders")
    assert "id39" not in text and "RJ, SP" in text


def test_tables_lists_only_marts(warehouse):
    assert list(warehouse.tables()) == ["mart_orders"]


def test_list_tables_text(toolbox):
    text, result = toolbox.run("list_tables", {})
    assert result is None and "mart_olist.mart_orders: One row per order" in text


def test_run_sql_text(toolbox):
    text, result = toolbox.run("run_sql", {"query": "select * from mart_olist.mart_orders"})
    assert len(result.rows) == 2
    assert "order_id | customer_state | gmv" in text and "a | SP | 10.0" in text
    assert "2 rows" in text


def test_run_sql_text_is_capped(toolbox):
    query = "select unnest(range(120)) as n from mart_olist.mart_orders limit 120"
    text, result = toolbox.run("run_sql", {"query": query})
    assert len(result.rows) == 120
    assert "120 rows" in text and "first 50" in text
    assert "\n49\n" in text and "\n50\n" not in text


def test_run_sql_text_says_when_rows_were_cut(db, docs):
    toolbox = Toolbox(Warehouse(db, docs, max_rows=1))
    text, _ = toolbox.run("run_sql", {"query": "select * from mart_olist.mart_orders"})
    assert "More than 1 rows" in text


def test_specs(toolbox):
    assert [s["function"]["name"] for s in toolbox.specs()] == list(TOOL_NAMES)
    (spec,) = toolbox.specs(("run_sql",))
    assert spec["type"] == "function"
    assert spec["function"]["parameters"]["required"] == ["query"]


@pytest.mark.parametrize("name,args", [
    ("run_sql", {"query": "select * from raw_olist.orders"}),
    ("run_sql", {"query": "select nope from mart_olist.mart_orders"}),
    ("run_sql", {}), ("describe_table", {"table": "raw_olist.orders"}), ("no_such_tool", {}),
    ("run_sql", {"query": 5}), ("describe_table", {}), ("run_sql", None),
])
def test_tool_errors_come_back_as_text(toolbox, name, args):
    text, result = toolbox.run(name, args)
    assert result is None and text.startswith("Error:")


def test_missing_database(tmp_path, docs):
    with pytest.raises(FileNotFoundError, match="make local-load"):
        Warehouse(tmp_path / "none.duckdb", docs)


def test_database_without_marts(tmp_path, docs):
    path = tmp_path / "raw_only.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("create schema raw_olist")
    with pytest.raises(FileNotFoundError, match="make local-build"):
        Warehouse(path, docs)
