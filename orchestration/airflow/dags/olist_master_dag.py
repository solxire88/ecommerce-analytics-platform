from __future__ import annotations
from datetime import datetime
from airflow.decorators import dag
from airflow.operators.trigger_dagrun import TriggerDagRunOperator
from airflow.sensors.external_task import ExternalTaskSensor
from utils.dag_utils import DEFAULT_ARGS, DAILY_SCHEDULE, DAG_INGESTION, DAG_LOAD_BQ, DAG_DBT

@dag(
    dag_id="olist_master",
    schedule=DAILY_SCHEDULE,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["olist", "master", "orchestrator"],
)
def olist_master_dag():

    trigger_ingestion = TriggerDagRunOperator(
        task_id="trigger_ingestion",
        trigger_dag_id=DAG_INGESTION,
        wait_for_completion=True,
        reset_dag_run=True,
        poke_interval=30,
    )

    trigger_load_bq = TriggerDagRunOperator(
        task_id="trigger_load_bq",
        trigger_dag_id=DAG_LOAD_BQ,
        wait_for_completion=True,
        reset_dag_run=True,
        poke_interval=30,
    )

    trigger_dbt = TriggerDagRunOperator(
        task_id="trigger_dbt",
        trigger_dag_id=DAG_DBT,
        wait_for_completion=True,
        reset_dag_run=True,
        poke_interval=30,
    )

    trigger_ingestion >> trigger_load_bq >> trigger_dbt

olist_master_dag()
