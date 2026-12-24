"""Every DAG file must import cleanly and have the expected shape."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("airflow")

from airflow.models import DagBag  # noqa: E402

DAGS = Path(__file__).resolve().parents[1] / "dags"
# DAG files import "utils.dag_utils", which Airflow finds because the dags folder is on its path
sys.path.insert(0, str(DAGS))


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder=str(DAGS), include_examples=False)


def test_no_import_errors(dagbag):
    assert dagbag.import_errors == {}


def test_expected_dags_exist(dagbag):
    assert set(dagbag.dag_ids) == {"olist_master", "olist_ingestion", "olist_load_bq", "olist_dbt"}


def test_only_master_is_scheduled(dagbag):
    assert dagbag.get_dag("olist_master").schedule_interval == "0 2 * * *"
    for dag_id in ("olist_ingestion", "olist_load_bq", "olist_dbt"):
        assert dagbag.get_dag(dag_id).schedule_interval is None


def test_master_runs_stages_in_order(dagbag):
    master = dagbag.get_dag("olist_master")
    assert master.get_task("trigger_ingestion").downstream_task_ids == {"trigger_load_bq"}
    assert master.get_task("trigger_load_bq").downstream_task_ids == {"trigger_dbt"}


def test_dbt_dag_tests_follow_runs(dagbag):
    dbt = dagbag.get_dag("olist_dbt")
    assert "dbt_test_staging" in dbt.get_task("dbt_run_staging").downstream_task_ids
    assert "dbt_test_marts" in dbt.get_task("dbt_run_marts").downstream_task_ids


def test_defaults(dagbag):
    for dag in dagbag.dags.values():
        assert dag.default_args["retries"] == 2
