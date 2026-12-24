from __future__ import annotations
from datetime import datetime
from airflow.decorators import dag
from airflow.operators.bash import BashOperator
from utils.dag_utils import DEFAULT_ARGS, MANUAL_SCHEDULE, DBT_DIR

DBT_CMD   = f"cd {DBT_DIR} && dbt"
DBT_FLAGS = "--profiles-dir . --no-write-json"

@dag(
    dag_id="olist_dbt",
    schedule=MANUAL_SCHEDULE,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["olist", "dbt", "transform"],
)
def olist_dbt_dag():

    dbt_deps         = BashOperator(task_id="dbt_deps",         bash_command=f"{DBT_CMD} deps {DBT_FLAGS}")
    dbt_staging      = BashOperator(task_id="dbt_run_staging",  bash_command=f"{DBT_CMD} run  --select staging {DBT_FLAGS}")
    dbt_test_staging = BashOperator(task_id="dbt_test_staging", bash_command=f"{DBT_CMD} test --select staging {DBT_FLAGS}")
    dbt_marts        = BashOperator(task_id="dbt_run_marts",    bash_command=f"{DBT_CMD} run  --select marts {DBT_FLAGS}")
    dbt_test_marts   = BashOperator(task_id="dbt_test_marts",   bash_command=f"{DBT_CMD} test --select marts {DBT_FLAGS}")
    dbt_docs         = BashOperator(task_id="dbt_generate_docs",bash_command=f"{DBT_CMD} docs generate {DBT_FLAGS}")

    (
        dbt_deps
        >> dbt_staging >> dbt_test_staging
        >> dbt_marts   >> dbt_test_marts
        >> dbt_docs
    )

olist_dbt_dag()
