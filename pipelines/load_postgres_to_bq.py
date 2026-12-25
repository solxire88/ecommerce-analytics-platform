"""Copy PostgreSQL tables straight into BigQuery, without Cloud Storage.

Usage: GCP_PROJECT_ID=<project> python pipelines/load_postgres_to_bq.py

For the BigQuery sandbox, which needs no billing account. The Parquet conversion
is the same one postgres_to_gcs.py uses, so the raw tables get the same types.
Sign in first: gcloud auth application-default login
"""

import io
import os
import sys

from dotenv import load_dotenv
from google.cloud import bigquery

import postgres_to_gcs as export

load_dotenv()


def main():
    project = os.getenv("GCP_PROJECT_ID")
    if not project:
        sys.exit("Set GCP_PROJECT_ID to your Google Cloud project id")
    location = os.getenv("BQ_LOCATION", "asia-southeast1")
    dataset = os.getenv("BQ_DATASET_RAW", "raw_olist")

    client = bigquery.Client(project=project, location=location)
    target = bigquery.Dataset(f"{project}.{dataset}")
    target.location = location
    client.create_dataset(target, exists_ok=True)

    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )

    pg_conn = export.get_pg_connection()
    try:
        for table in export.TABLES:
            frame = export.read_table(pg_conn, export.PG_SCHEMA, table)
            if not export.validate_row_count(table, frame):
                sys.exit(f"Stopped: wrong row count in {table}")
            data = io.BytesIO(export.df_to_parquet_bytes(frame))
            table_id = f"{project}.{dataset}.{table}"
            client.load_table_from_file(data, table_id, job_config=job_config).result()
            export.log.info(f"  Loaded {client.get_table(table_id).num_rows:,} rows into {table_id}")
    finally:
        pg_conn.close()


if __name__ == "__main__":
    main()
