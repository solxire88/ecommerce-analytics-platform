"""Load Parquet files from GCS into BigQuery (raw_olist).

Each run replaces the table (WRITE_TRUNCATE), so it is safe to re-run.
"""
import argparse
import logging
import os
import sys
from datetime import date
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
log = logging.getLogger(__name__)

PROJECT    = os.getenv("GCP_PROJECT_ID", "olist-platform")
BUCKET     = os.getenv("GCS_BUCKET_RAW", "olist-raw-dev")
BQ_DATASET = os.getenv("BQ_DATASET_RAW", "raw_olist")
GCS_PREFIX = "raw/olist"

TABLES = [
    "orders", "customers", "order_items", "order_payments",
    "order_reviews", "products", "sellers", "product_category_translation",
]

EXPECTED_ROWS = {
    "orders": 99441, "customers": 99441, "order_items": 112650,
    "order_payments": 103886, "order_reviews": 99224, "products": 32951,
    "sellers": 3095, "product_category_translation": 71,
}


def load_table(client, table, partition, dry_run=False):
    gcs_uri  = f"gs://{BUCKET}/{GCS_PREFIX}/{table}/ingestion_date={partition}/{table}.parquet"
    bq_table = f"{PROJECT}.{BQ_DATASET}.{table}"
    log.info(f"\n{chr(9472)*60}")
    log.info(f"Processing: {table}")
    log.info(f"  Source : {gcs_uri}")
    log.info(f"  Target : {bq_table}")

    result = {"table": table, "status": "failed", "rows": 0, "error": None}

    if dry_run:
        log.info(f"  [DRY RUN] Would load → {bq_table}")
        result["status"] = "success"
        return result

    try:
        job_config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            autodetect=True,
        )
        load_job = client.load_table_from_uri(gcs_uri, bq_table, job_config=job_config)
        load_job.result()

        bq_ref    = client.get_table(bq_table)
        row_count = bq_ref.num_rows
        expected  = EXPECTED_ROWS.get(table, 0)
        ok        = row_count >= expected * 0.98

        if ok:
            log.info(f"  ✅ Loaded {row_count:,} rows")
        else:
            log.error(f"  ❌ Row count mismatch: {row_count:,} vs expected ~{expected:,}")

        result["status"] = "success" if ok else "failed"
        result["rows"]   = row_count

    except Exception as e:
        log.error(f"  ❌ Failed: {e}")
        result["error"] = str(e)

    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--table",   default=None)
    parser.add_argument("--date",    default=date.today().isoformat())
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    partition     = args.date
    tables_to_run = [args.table] if args.table else TABLES

    log.info("=" * 60)
    log.info("GCS → BigQuery Load")
    log.info("=" * 60)
    log.info(f"  Project   : {PROJECT}")
    log.info(f"  Dataset   : {BQ_DATASET}")
    log.info(f"  Partition : ingestion_date={partition}")
    log.info(f"  Tables    : {tables_to_run}")
    log.info(f"  Dry run   : {args.dry_run}")
    log.info("=" * 60)

    client  = bigquery.Client(project=PROJECT)
    results = [load_table(client, t, partition, args.dry_run) for t in tables_to_run]

    log.info("\n" + "=" * 60)
    log.info("LOAD SUMMARY")
    log.info("=" * 60)

    success = sum(1 for r in results if r["status"] == "success")
    failed  = sum(1 for r in results if r["status"] == "failed")

    for r in results:
        if r["status"] == "success":
            log.info(f"  ✅ {r['table']:<45} {r['rows']:>8,} rows")
        else:
            log.error(f"  ❌ {r['table']:<45} FAILED: {r['error']}")

    log.info("=" * 60)
    log.info(f"  Total: {success} success | {failed} failed")

    if failed > 0:
        sys.exit(1)
    log.info(f"All tables loaded to {PROJECT}.{BQ_DATASET}")


if __name__ == "__main__":
    main()
