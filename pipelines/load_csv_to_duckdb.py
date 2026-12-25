"""Load the Olist CSV files into a local DuckDB file, so dbt can run without GCP.

Usage: python pipelines/load_csv_to_duckdb.py [--csv-dir DIR] [--db FILE]

The raw tables look like the BigQuery ones: timestamps are epoch nanoseconds.
Every run replaces the tables.
"""

import argparse
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]

# table: (CSV file, columns that are not text)
TABLES = {
    "orders": ("olist_orders_dataset.csv", {
        "order_purchase_timestamp": "TIMESTAMP",
        "order_approved_at": "TIMESTAMP",
        "order_delivered_carrier_date": "TIMESTAMP",
        "order_delivered_customer_date": "TIMESTAMP",
        "order_estimated_delivery_date": "TIMESTAMP",
    }),
    "customers": ("olist_customers_dataset.csv", {}),
    "order_items": ("olist_order_items_dataset.csv", {
        "order_item_id": "BIGINT",
        "shipping_limit_date": "TIMESTAMP",
        "price": "DOUBLE",
        "freight_value": "DOUBLE",
    }),
    "order_payments": ("olist_order_payments_dataset.csv", {
        "payment_sequential": "BIGINT",
        "payment_installments": "BIGINT",
        "payment_value": "DOUBLE",
    }),
    "order_reviews": ("olist_order_reviews_dataset.csv", {
        "review_score": "BIGINT",
        "review_creation_date": "TIMESTAMP",
        "review_answer_timestamp": "TIMESTAMP",
    }),
    "products": ("olist_products_dataset.csv", {
        "product_name_lenght": "BIGINT",
        "product_description_lenght": "BIGINT",
        "product_photos_qty": "BIGINT",
        "product_weight_g": "DOUBLE",
        "product_length_cm": "DOUBLE",
        "product_height_cm": "DOUBLE",
        "product_width_cm": "DOUBLE",
    }),
    "sellers": ("olist_sellers_dataset.csv", {}),
    "product_category_translation": ("product_category_name_translation.csv", {}),
}


def _column_sql(name: str, column_type: str) -> str:
    column = f'"{name}"'
    if column_type == "TIMESTAMP":
        return f"epoch_ns(cast({column} as timestamp)) as {column}"
    return f"cast({column} as {column_type}) as {column}"


def load(csv_dir, db_path) -> dict:
    """Load every table and return its row count."""
    csv_dir, db_path = Path(csv_dir), Path(db_path)
    missing = [f for f, _ in TABLES.values() if not (csv_dir / f).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing CSV files in {csv_dir}: {', '.join(missing)}")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    counts = {}
    with duckdb.connect(str(db_path)) as con:
        con.execute("create schema if not exists raw_olist")
        for table, (csv_name, types) in TABLES.items():
            # Read all columns as text first, so zip codes keep their leading zeros
            source = con.read_csv(str(csv_dir / csv_name), header=True, all_varchar=True)
            select = ", ".join(
                _column_sql(c, types[c]) if c in types else f'"{c}"' for c in source.columns
            )
            source.project(select).create_view("csv_source", replace=True)
            con.execute(f"create or replace table raw_olist.{table} as select * from csv_source")
            counts[table] = con.execute(f"select count(*) from raw_olist.{table}").fetchone()[0]
    return counts


def main():
    parser = argparse.ArgumentParser(description="Load the Olist CSVs into DuckDB")
    parser.add_argument("--csv-dir", default=ROOT / "data" / "raw_csv")
    parser.add_argument("--db", default=ROOT / "data" / "olist.duckdb")
    args = parser.parse_args()

    try:
        counts = load(args.csv_dir, args.db)
    except FileNotFoundError as error:
        sys.exit(str(error))

    for table, count in counts.items():
        print(f"raw_olist.{table:32s} {count:>8,} rows")
    print(f"\nSaved to {args.db}")


if __name__ == "__main__":
    main()
