from __future__ import annotations
import os
from datetime import datetime
from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator
from utils.dag_utils import DEFAULT_ARGS, MANUAL_SCHEDULE, SCRIPTS_DIR

TABLES = [
    "orders", "customers", "order_items", "order_payments",
    "order_reviews", "products", "sellers", "product_category_translation",
]

@dag(
    dag_id="olist_ingestion",
    schedule=MANUAL_SCHEDULE,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["olist", "ingestion", "layer:raw"],
)
def olist_ingestion_dag():

    check_postgres = BashOperator(
        task_id="check_postgres_connection",
        bash_command="python /opt/airflow/scripts/check_connections.py --check postgres",
        env={
            "POSTGRES_HOST":     os.getenv("POSTGRES_HOST",     "olist-postgres"),
            "POSTGRES_PORT":     os.getenv("POSTGRES_PORT",     "5432"),
            "POSTGRES_DB":       os.getenv("POSTGRES_DB",       "olist_db"),
            "POSTGRES_USER":     os.getenv("POSTGRES_USER",     "olist_user"),
            "POSTGRES_PASSWORD": os.getenv("POSTGRES_PASSWORD", "olist_pass"),
        },
    )

    check_gcs = BashOperator(
        task_id="check_gcs_connection",
        bash_command="python /opt/airflow/scripts/check_connections.py --check gcs",
        env={
            "GCP_PROJECT_ID": os.getenv("GCP_PROJECT_ID", "olist-platform"),
            "GCS_BUCKET_RAW": os.getenv("GCS_BUCKET_RAW", "olist-raw-dev"),
            "GOOGLE_APPLICATION_CREDENTIALS": os.getenv("GOOGLE_APPLICATION_CREDENTIALS", ""),
        },
    )

    run_ingestion = BashOperator(
        task_id="run_postgres_to_gcs",
        bash_command="python /opt/airflow/scripts/postgres_to_gcs.py --date {{ ds }}",
        env={
            "POSTGRES_HOST":                 os.getenv("POSTGRES_HOST",     "olist-postgres"),
            "POSTGRES_PORT":                 os.getenv("POSTGRES_PORT",     "5432"),
            "POSTGRES_DB":                   os.getenv("POSTGRES_DB",       "olist_db"),
            "POSTGRES_USER":                 os.getenv("POSTGRES_USER",     "olist_user"),
            "POSTGRES_PASSWORD":             os.getenv("POSTGRES_PASSWORD", "olist_pass"),
            "GCP_PROJECT_ID":                os.getenv("GCP_PROJECT_ID",    "olist-platform"),
            "GCS_BUCKET_RAW":                os.getenv("GCS_BUCKET_RAW",    "olist-raw-dev"),
            "GOOGLE_APPLICATION_CREDENTIALS": os.getenv("GOOGLE_APPLICATION_CREDENTIALS", ""),
        },
    )

    @task
    def validate_gcs_files(execution_date=None) -> bool:
        from google.cloud import storage
        date_str    = execution_date.strftime("%Y-%m-%d")
        project     = os.getenv("GCP_PROJECT_ID", "olist-platform")
        bucket_name = os.getenv("GCS_BUCKET_RAW", "olist-raw-dev")
        client      = storage.Client(project=project)
        bucket      = client.bucket(bucket_name)
        missing = [
            t for t in TABLES
            if not bucket.blob(
                f"raw/olist/{t}/ingestion_date={date_str}/{t}.parquet"
            ).exists()
        ]
        if missing:
            raise ValueError(f"Missing GCS files: {missing}")
        print(f"All {len(TABLES)} files verified in GCS for {date_str}")
        return True

    [check_postgres, check_gcs] >> run_ingestion >> validate_gcs_files()

olist_ingestion_dag()
