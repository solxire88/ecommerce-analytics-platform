"""The same table list appears in several places. Keep them in step."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _list_after(path, name):
    text = (ROOT / path).read_text()
    block = re.search(rf"^{name}\s*=\s*\[(.*?)\]", text, re.S | re.M).group(1)
    return re.findall(r'"([a-z_]+)"', block)


def _expected_rows(path):
    text = (ROOT / path).read_text()
    block = re.search(r"^EXPECTED_ROWS\s*=\s*\{(.*?)\}", text, re.S | re.M).group(1)
    return {k: int(v) for k, v in re.findall(r'"([a-z_]+)":\s*([0-9]+)', block)}


def test_ingest_and_load_use_the_same_tables():
    a = _list_after("pipelines/postgres_to_gcs.py", "TABLES")
    b = _list_after("pipelines/load_gcs_to_bq.py", "TABLES")
    assert sorted(a) == sorted(b)
    assert len(a) == 8


def test_expected_rows_match_between_scripts():
    a = _expected_rows("pipelines/postgres_to_gcs.py")
    b = _expected_rows("pipelines/load_gcs_to_bq.py")
    assert a == b


def test_every_table_has_an_expected_row_count():
    tables = _list_after("pipelines/postgres_to_gcs.py", "TABLES")
    assert set(tables) == set(_expected_rows("pipelines/postgres_to_gcs.py"))


def test_tables_exist_in_source_schema():
    sql = (ROOT / "database/init_schema.sql").read_text()
    for table in _list_after("pipelines/postgres_to_gcs.py", "TABLES"):
        assert f"olist.{table}" in sql, table


def test_tables_are_declared_as_dbt_sources():
    path = ROOT / "transformation/dbt/models/staging/_staging__sources.yml"
    sources = yaml.safe_load(path.read_text())["sources"][0]["tables"]
    declared = {t["name"] for t in sources}
    assert declared == set(_list_after("pipelines/postgres_to_gcs.py", "TABLES"))


def test_local_loader_covers_the_same_tables():
    text = (ROOT / "pipelines/load_csv_to_duckdb.py").read_text()
    loaded = re.findall(r'^    "([a-z_]+)": \(', text, re.M)
    assert sorted(loaded) == sorted(_list_after("pipelines/postgres_to_gcs.py", "TABLES"))
