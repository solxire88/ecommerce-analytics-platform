import duckdb
import pytest

from assistant.sql_guard import UnsafeQuery, check_query

ALLOWED = [
    "select * from mart_olist.mart_orders",
    "select * from mart_olist.mart_orders;",
    "with x as (select * from mart_olist.mart_orders) select count(*) from x",
    "select order_id from mart_olist.mart_orders union select order_id from mart_olist.mart_payments",
    "with a as (select * from mart_olist.mart_orders), b as (select * from A) select * from b",
    "with recursive r as (select 1 as n union all select n + 1 from r where n < 3) select * from r",
    "select * from unnest([1, 2])",
    "with recursive r as (with b as (select 1 as n) select n from b union all "
    "select n + 1 from r where n < 3) select * from r",
    "select order_id, row_number() over (partition by order_id order by order_id) "
    "from mart_olist.mart_orders",
    "select date_trunc('month', order_date), count(*) filter (where status = 'delivered') "
    "from mart_olist.mart_orders group by 1",
    "select * from mart_olist.mart_orders o where exists "
    "(select 1 from mart_olist.mart_payments p where p.order_id = o.order_id)",
    "select 1 -- a note",
]
REFUSED = [
    "", "not sql at all (", "select 1; select 2", "drop table mart_olist.mart_orders",
    "delete from mart_olist.mart_orders", "copy mart_olist.mart_orders to 'x.csv'",
    "attach 'x.db'", "set enable_external_access = true", "pragma database_list",
    "select * from raw_olist.orders", "select * from mart_orders",
    "select * from '/etc/passwd'", "select * from read_csv('x.csv')",
    "select * from duckdb_settings()", "select * from mart_olist.mart_orders, range(3)",
    "select * from memory.mart_olist.mart_orders",
    "with x as (select * from raw_olist.orders) select * from x",
    # DuckDB reads an unknown table name as a file path, so CTE names must be in scope
    'select * from (with "s.csv" as (select 1) select * from "s.csv") t, "s.csv"',
    'with "s.csv" as (select * from "s.csv") select * from "s.csv"',
    'with a as (select * from "s.csv"), "s.csv" as (select 1) select * from a',
    "with sqlite_master as (select * from sqlite_master) select * from sqlite_master",
    # table functions and SHOW forms that sqlglot does not see as tables
    "select * from mart_olist.mart_orders, lateral read_text('s.csv')",
    "select * from (summarize 's.csv')",
    "select * from (describe mart_olist.mart_orders)",
    # a nested WITH inside a recursive CTE must be checked too
    "with recursive b as (select 'q' n), r as (with b as (select q.x n from mart_olist.t, "
    "lateral query('select * from raw_olist.orders') q) select n from b "
    "union all select n from r where false) select * from r",
    "with recursive b as (select 'q' n), r as (with b as (select q.name n from mart_olist.t, "
    "lateral query('select * from sqlite_master') q) select n from b "
    "union all select n from r where false) select * from r",
    # DuckDB folds only ASCII, so a Kelvin sign is not a "k"
    'with "duc\u212adb_tables" as (select 1) select * from duckdb_tables',
    # input the parsers cannot handle
    "select " + "+".join(["1"] * 900),
    "select '\ud800'",
    "-- only a comment",
    "select 1; -- note\n select 2",
]

TRIMMED = [
    "select 1; -- note",
    "select 1 -- note",
    "select 1;\n/* note */",
    "select 1 ; /* a */ ; -- b",
    "  select 1;;  ",
]


@pytest.mark.parametrize("sql", ALLOWED)
def test_allowed(sql):
    assert not check_query(sql).endswith(";")


@pytest.mark.parametrize("sql", REFUSED)
def test_refused(sql):
    with pytest.raises(UnsafeQuery):
        check_query(sql)


@pytest.mark.parametrize("sql", TRIMMED)
def test_trailing_semicolons_and_comments_are_cut(sql):
    assert check_query(sql) == "select 1"


def test_semicolon_inside_a_string_is_kept():
    assert check_query("select 'a;';") == "select 'a;'"


def test_duckdb_error_is_unsafe_query(monkeypatch):
    def fail(*args, **kwargs):
        raise duckdb.Error("boom")

    monkeypatch.setattr(duckdb, "connect", fail)
    with pytest.raises(UnsafeQuery):
        check_query("select 1")
