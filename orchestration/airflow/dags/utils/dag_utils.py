from datetime import timedelta

DEFAULT_ARGS = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(hours=2),
}

DAILY_SCHEDULE  = "0 2 * * *"
MANUAL_SCHEDULE = None

DAG_INGESTION = "olist_ingestion"
DAG_LOAD_BQ   = "olist_load_bq"
DAG_DBT       = "olist_dbt"
DAG_MASTER    = "olist_master"

SCRIPTS_DIR = "/opt/airflow/scripts"
DBT_DIR     = "/opt/airflow/dbt"
