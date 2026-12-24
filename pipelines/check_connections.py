import argparse
import os
import sys
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def retry(func, retries=3, delay=2):
    for attempt in range(retries):
        try:
            return func()
        except Exception as e:
            if attempt == retries - 1:
                raise
            logger.warning(f"Retry {attempt+1}/{retries} failed: {e}")
            time.sleep(delay)

def check_postgres():
    import psycopg2

    def _connect():
        return psycopg2.connect(
            host=os.environ["POSTGRES_HOST"],
            port=int(os.environ.get("POSTGRES_PORT", "5432")),
            dbname=os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            connect_timeout=5,
        )

    try:
        conn = retry(_connect)
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM olist.orders")
            count = cur.fetchone()[0]
        conn.close()
        logger.info(f"PostgreSQL OK — olist.orders: {count:,} rows")
    except KeyError as e:
        logger.error(f"Missing env var: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"PostgreSQL FAILED: {e}")
        sys.exit(1)

def check_gcs():
    from google.cloud import storage

    try:
        project     = os.environ["GCP_PROJECT_ID"]
        bucket_name = os.environ["GCS_BUCKET_RAW"]

        # Uses default credentials
        client = storage.Client(project=project)

        retry(lambda: client.bucket(bucket_name).reload())

        logger.info(f"GCS OK — bucket {bucket_name} accessible")

    except KeyError as e:
        logger.error(f"Missing env var: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"GCS FAILED: {e}")
        sys.exit(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", choices=["postgres", "gcs"], required=True)
    args = parser.parse_args()

    if args.check == "postgres":
        check_postgres()
    else:
        check_gcs()