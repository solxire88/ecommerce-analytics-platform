from __future__ import annotations
import os
from datetime import datetime
from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator
from utils.dag_utils import DEFAULT_ARGS, MANUAL_SCHEDULE, SCRIPTS_DIR

@dag(
    dag_id="olist_load_bq",
    schedule=MANUAL_SCHEDULE,
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["olist", "load", "layer:raw", "bigquery"],
)
def olist_load_bq_dag():

    run_load = BashOperator(
        task_id="run_gcs_to_bq",
        bash_command="python /opt/airflow/scripts/load_gcs_to_bq.py --date {{ ds }}",
        env={
            "GCP_PROJECT_ID": os.getenv("GCP_PROJECT_ID", "olist-platform"),
            "GCS_BUCKET_RAW": os.getenv("GCS_BUCKET_RAW", "olist-raw-dev"),
            "BQ_DATASET_RAW": os.getenv("BQ_DATASET_RAW", "raw_olist"),
            "GOOGLE_APPLICATION_CREDENTIALS": os.getenv("GOOGLE_APPLICATION_CREDENTIALS", ""),
        },
    )

    @task
    def validate_bq_tables() -> bool:
        from google.oauth2 import service_account
        from google.cloud import bigquery
        project = os.getenv("GCP_PROJECT_ID", "olist-platform")
        dataset = os.getenv("BQ_DATASET_RAW", "raw_olist")
        tables  = [
            "orders", "customers", "order_items", "order_payments",
            "order_reviews", "products", "sellers", "product_category_translation",
        ]
        creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
        if creds_path:
            creds  = service_account.Credentials.from_service_account_file(creds_path)
            client = bigquery.Client(project=project, credentials=creds)
        else:
            client = bigquery.Client(project=project)
        empty = []
        for t in tables:
            ref = client.get_table(f"{project}.{dataset}.{t}")
            if ref.num_rows == 0:
                empty.append(t)
            else:
                print(f"  {t}: {ref.num_rows:,} rows")
        if empty:
            raise ValueError(f"Empty BQ tables: {empty}")
        print(f"All {len(tables)} BQ tables validated")
        return True

    run_load >> validate_bq_tables()

olist_load_bq_dag()
