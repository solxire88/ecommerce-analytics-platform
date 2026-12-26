import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipelines"))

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
    import duckdb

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
    from assistant.warehouse import Warehouse

    return Warehouse(db, docs)


@pytest.fixture
def toolbox(warehouse):
    from assistant.tools import Toolbox

    return Toolbox(warehouse)
