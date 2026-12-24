"""Copy PostgreSQL tables (schema olist) to GCS as Parquet.

Usage:
  python pipelines/postgres_to_gcs.py
  python pipelines/postgres_to_gcs.py --date 2025-01-15
  python pipelines/postgres_to_gcs.py --table orders
  python pipelines/postgres_to_gcs.py --dry-run

Safe to re-run: a file in the same date folder is overwritten.
"""

import argparse
import io
import logging
import os
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import psycopg2
import pyarrow as pa
import pyarrow.parquet as pq
from dotenv import load_dotenv
from google.cloud import storage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

load_dotenv()

# Config
PG_CONFIG = {
    "host":     os.getenv("POSTGRES_HOST", "localhost"),
    "port":     int(os.getenv("POSTGRES_PORT", "5433")),
    "dbname":   os.getenv("POSTGRES_DB", "olist_db"),
    "user":     os.getenv("POSTGRES_USER", "olist_user"),
    "password": os.getenv("POSTGRES_PASSWORD", "olist_pass"),
}

GCS_PROJECT    = os.getenv("GCP_PROJECT_ID", "olist-platform")
GCS_BUCKET     = os.getenv("GCS_BUCKET_RAW", "olist-raw-dev")
GCS_BASE_PATH  = "raw/olist"
PG_SCHEMA      = "olist"

# Tables to copy
TABLES = [
    "orders",
    "customers",
    "order_items",
    "order_payments",
    "order_reviews",
    "products",
    "sellers",
    "product_category_translation",
]

# Expected row counts, used to check each read
EXPECTED_ROWS = {
    "orders":                             99441,
    "customers":                          99441,
    "order_items":                       112650,
    "order_payments":                    103886,
    "order_reviews":                      99224,
    "products":                           32951,
    "sellers":                             3095,
    "product_category_translation":     71,
}


def get_pg_connection():
    """Open a PostgreSQL connection."""
    return psycopg2.connect(**PG_CONFIG)


def read_table(conn, schema: str, table: str) -> pd.DataFrame:
    """Read one table into a DataFrame."""
    query = f'SELECT * FROM "{schema}"."{table}"'
    log.info(f"  Reading: {schema}.{table} ...")
    df = pd.read_sql(query, conn)
    log.info(f"  → {len(df):,} rows | {len(df.columns)} columns")
    return df


def validate_row_count(table: str, df: pd.DataFrame, tolerance: float = 0.02) -> bool:
    """Check the row count is within 2% of expected."""
    expected = EXPECTED_ROWS.get(table)
    if expected is None:
        log.warning(f"  ⚠️  No expected row count for {table} — skipping validation")
        return True

    actual = len(df)
    diff   = abs(actual - expected) / expected

    if diff <= tolerance:
        log.info(f"  ✅ Row count OK: {actual:,} (expected ~{expected:,})")
        return True
    else:
        log.error(f"  ❌ Row count mismatch: {actual:,} vs expected {expected:,} ({diff:.1%} diff)")
        return False


def df_to_parquet_bytes(df: pd.DataFrame) -> bytes:
    """Convert a DataFrame to Parquet bytes."""
    table  = pa.Table.from_pandas(df, preserve_index=False)
    buffer = io.BytesIO()
    pq.write_table(table, buffer, compression="snappy")
    buffer.seek(0)
    return buffer.read()


def upload_to_gcs(
    client: storage.Client,
    bucket_name: str,
    gcs_path: str,
    data: bytes,
    dry_run: bool = False,
) -> str:
    """Upload bytes to GCS and return the gs:// URI."""
    uri = f"gs://{bucket_name}/{gcs_path}"
    if dry_run:
        log.info(f"  [DRY RUN] Would upload → {uri}")
        return uri

    bucket = client.bucket(bucket_name)
    blob   = bucket.blob(gcs_path)
    blob.upload_from_string(data, content_type="application/octet-stream")
    log.info(f"  ✅ Uploaded → {uri} ({len(data) / 1024 / 1024:.1f} MB)")
    return uri


def ingest_table(
    pg_conn,
    gcs_client: storage.Client,
    table: str,
    ingestion_date: str,
    dry_run: bool = False,
) -> dict:
    """Copy one table: read, check row count, convert, upload. Returns a result dict."""
    log.info(f"\n{'─'*60}")
    log.info(f"Processing: {table}")
    log.info(f"{'─'*60}")

    result = {
        "table":          table,
        "status":         "failed",
        "rows":           0,
        "gcs_uri":        None,
        "error":          None,
    }

    try:
        # Read
        df = read_table(pg_conn, PG_SCHEMA, table)
        result["rows"] = len(df)

        # Check row count
        if not validate_row_count(table, df):
            result["error"] = "Row count validation failed"
            return result

        # Convert
        log.info(f"  Converting to Parquet (snappy compression)...")
        parquet_bytes = df_to_parquet_bytes(df)
        log.info(f"  → {len(parquet_bytes) / 1024 / 1024:.1f} MB")

        # Path: raw/olist/<table>/ingestion_date=YYYY-MM-DD/<table>.parquet
        gcs_path = f"{GCS_BASE_PATH}/{table}/ingestion_date={ingestion_date}/{table}.parquet"

        # Upload
        uri = upload_to_gcs(gcs_client, GCS_BUCKET, gcs_path, parquet_bytes, dry_run)
        result["gcs_uri"] = uri
        result["status"]  = "success"

    except Exception as e:
        log.error(f"  ❌ Failed: {e}")
        result["error"] = str(e)

    return result


def main():
    parser = argparse.ArgumentParser(description="Ingest PostgreSQL tables to GCS as Parquet")
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Ingestion date partition (YYYY-MM-DD). Default: today",
    )
    parser.add_argument(
        "--table",
        default=None,
        help="Ingest only this table. Default: all tables",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Read and check only, no upload",
    )
    args = parser.parse_args()

    ingestion_date = args.date
    tables_to_run  = [args.table] if args.table else TABLES
    dry_run        = args.dry_run

    log.info("=" * 60)
    log.info("Olist Ingestion: PostgreSQL → GCS")
    log.info("=" * 60)
    log.info(f"  Ingestion date : {ingestion_date}")
    log.info(f"  Tables         : {tables_to_run}")
    log.info(f"  GCS bucket     : {GCS_BUCKET}")
    log.info(f"  GCS base path  : {GCS_BASE_PATH}")
    log.info(f"  Dry run        : {dry_run}")
    log.info("=" * 60)

    log.info("\n🔌 Connecting to PostgreSQL...")
    try:
        pg_conn = get_pg_connection()
        log.info("  ✅ PostgreSQL connected")
    except Exception as e:
        log.error(f"  ❌ PostgreSQL connection failed: {e}")
        sys.exit(1)

    if not dry_run:
        log.info("\n☁️  Connecting to GCS...")
        try:
            creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
            if creds_path:
                from google.oauth2 import service_account as _sa
                _creds = _sa.Credentials.from_service_account_file(creds_path)
                gcs_client = storage.Client(project=GCS_PROJECT, credentials=_creds)
            else:
                raise ValueError("GOOGLE_APPLICATION_CREDENTIALS env var is not set or empty")
            # Fail early if the bucket is not reachable
            bucket = gcs_client.bucket(GCS_BUCKET)
            bucket.reload()
            log.info(f"  ✅ GCS connected — bucket {GCS_BUCKET} accessible")
        except Exception as e:
            log.error(f"  ❌ GCS connection failed: {e}")
            pg_conn.close()
            sys.exit(1)
    else:
        gcs_client = None
        log.info("\n  [DRY RUN] Skipping GCS connection")

    # Copy every table
    results = []
    for table in tables_to_run:
        result = ingest_table(pg_conn, gcs_client, table, ingestion_date, dry_run)
        results.append(result)

    pg_conn.close()

    # Summary
    log.info("\n" + "=" * 60)
    log.info("INGESTION SUMMARY")
    log.info("=" * 60)

    success_count = 0
    fail_count    = 0

    for r in results:
        if r["status"] == "success":
            log.info(f"  ✅ {r['table']:<45} {r['rows']:>8,} rows")
            success_count += 1
        else:
            log.error(f"  ❌ {r['table']:<45} FAILED: {r['error']}")
            fail_count += 1

    log.info("=" * 60)
    log.info(f"  Total: {success_count} success | {fail_count} failed")

    if fail_count > 0:
        log.error("Ingestion finished with errors. See the log above.")
        sys.exit(1)
    else:
        log.info(f"Ingestion done. Partition: ingestion_date={ingestion_date}")
        log.info(f"   Path: gs://{GCS_BUCKET}/{GCS_BASE_PATH}/{{table}}/ingestion_date={ingestion_date}/")


if __name__ == "__main__":
    main()

