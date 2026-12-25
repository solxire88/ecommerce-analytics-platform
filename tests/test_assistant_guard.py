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
]


@pytest.mark.parametrize("sql", ALLOWED)
def test_allowed(sql):
    assert not check_query(sql).endswith(";")


@pytest.mark.parametrize("sql", REFUSED)
def test_refused(sql):
    with pytest.raises(UnsafeQuery):
        check_query(sql)
