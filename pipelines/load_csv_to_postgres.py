"""Load the Olist CSV files into PostgreSQL.

Usage: python pipelines/load_csv_to_postgres.py

A table that already has rows is skipped. Settings come from .env.
"""

import os
import sys
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))


def get_config() -> dict:
    required = [
        "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB",
        "POSTGRES_USER", "POSTGRES_PASSWORD", "CSV_DIR",
    ]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        print(f"❌ Missing env vars: {missing}")
        print("   Create .env first. See .env.example")
        sys.exit(1)

    return {
        "host":     os.getenv("POSTGRES_HOST"),
        "port":     int(os.getenv("POSTGRES_PORT")),
        "database": os.getenv("POSTGRES_DB"),
        "user":     os.getenv("POSTGRES_USER"),
        "password": os.getenv("POSTGRES_PASSWORD"),
        "csv_dir":  os.getenv("CSV_DIR", "./data/raw_csv"),
    }


# All 9 Olist tables, including geolocation
TABLES = [
    {
        "csv":         "olist_orders_dataset.csv",
        "table":       "olist.orders",
        "pk":          ["order_id"],
        "parse_dates": [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    },
    {
        "csv":         "olist_customers_dataset.csv",
        "table":       "olist.customers",
        "pk":          ["customer_id"],
        "parse_dates": [],
    },
    {
        "csv":         "olist_order_items_dataset.csv",
        "table":       "olist.order_items",
        "pk":          ["order_id", "order_item_id"],
        "parse_dates": ["shipping_limit_date"],
    },
    {
        "csv":         "olist_order_payments_dataset.csv",
        "table":       "olist.order_payments",
        "pk":          ["order_id", "payment_sequential"],
        "parse_dates": [],
    },
    {
        "csv":         "olist_products_dataset.csv",
        "table":       "olist.products",
        "pk":          ["product_id"],
        "parse_dates": [],
    },
    {
        "csv":         "olist_sellers_dataset.csv",
        "table":       "olist.sellers",
        "pk":          ["seller_id"],
        "parse_dates": [],
    },
    {
        "csv":         "olist_order_reviews_dataset.csv",
        "table":       "olist.order_reviews",
        "pk":          ["review_id", "order_id"],
        "parse_dates": ["review_creation_date", "review_answer_timestamp"],
    },
    {
        "csv":         "product_category_name_translation.csv",
        "table":       "olist.product_category_translation",
        "pk":          ["product_category_name"],
        "parse_dates": [],
    },
    {
        # Geolocation has no natural key
        "csv":         "olist_geolocation_dataset.csv",
        "table":       "olist.geolocation",
        "pk":          [],   # zip codes repeat in this data
        "parse_dates": [],
    },
]


def get_engine(cfg: dict):
    conn_str = (
        f"postgresql+psycopg2://{cfg['user']}:{cfg['password']}"
        f"@{cfg['host']}:{cfg['port']}/{cfg['database']}"
    )
    return create_engine(conn_str)


def table_is_empty(engine, full_table_name: str) -> bool:
    with engine.connect() as conn:
        result = conn.execute(text(f"SELECT COUNT(*) FROM {full_table_name}"))
        return result.scalar() == 0


def load_table(engine, config: dict, csv_dir: str) -> None:
    csv_path   = os.path.join(csv_dir, config["csv"])
    full_table = config["table"]
    schema, tbl = full_table.split(".")

    # Skip if the CSV is missing
    if not os.path.exists(csv_path):
        print(f"⚠️  File not found: {csv_path}, skipping")
        return

    # Skip if the table already has data
    if not table_is_empty(engine, full_table):
        with engine.connect() as conn:
            count = conn.execute(text(f"SELECT COUNT(*) FROM {full_table}")).scalar()
        print(f"⏭️  {full_table:48s} already has {count:>8,} rows, skipping")
        return

    # Read CSV
    df = pd.read_csv(csv_path, dtype=str)

    # Parse dates
    for col in config.get("parse_dates", []):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    # Normalize column names
    df.columns = df.columns.str.strip().str.lower()

    # Add load date
    df["ingestion_date"] = pd.Timestamp.today().date()

    # Insert
    df.to_sql(
        name=tbl,
        con=engine,
        schema=schema,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=1000,
    )

    print(f"✅ {full_table:48s} {len(df):>8,} rows loaded")


def verify_counts(engine) -> None:
    print("\nRow counts")
    all_ok = True
    with engine.connect() as conn:
        for config in TABLES:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {config['table']}"))
            count  = result.scalar()
            status = "✅" if count > 0 else "❌"
            if count == 0:
                all_ok = False
            print(f"  {status} {config['table']:48s} {count:>8,} rows")

    print()
    if all_ok:
        print("All tables loaded.")
    else:
        print("Some tables are empty. Check the errors above.")


def main():
    print("🚀 Loading Olist CSV → PostgreSQL\n")

    cfg    = get_config()
    engine = get_engine(cfg)

    print(f"📡 Connecting : {cfg['host']}:{cfg['port']}/{cfg['database']}")
    print(f"📂 CSV source : {cfg['csv_dir']}\n")

    for config in TABLES:
        load_table(engine, config, cfg["csv_dir"])

    verify_counts(engine)


if __name__ == "__main__":
    main()