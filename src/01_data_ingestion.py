"""
01_data_ingestion.py
--------------------
Loads all Olist CSV files from data/raw/ into a SQLite database
under a 'raw' schema (prefix: raw_*).

Usage:
    python src/01_data_ingestion.py
"""

import os
import sqlite3
import pandas as pd
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR  = BASE_DIR / "data" / "raw"
DB_PATH  = BASE_DIR / "data" / "olist_warehouse.db"

# ── CSV → table mapping ────────────────────────────────────────────────────────
CSV_TABLE_MAP = {
    "olist_orders_dataset.csv":                   "raw_orders",
    "olist_order_items_dataset.csv":              "raw_order_items",
    "olist_order_payments_dataset.csv":           "raw_order_payments",
    "olist_order_reviews_dataset.csv":            "raw_order_reviews",
    "olist_customers_dataset.csv":                "raw_customers",
    "olist_products_dataset.csv":                 "raw_products",
    "olist_sellers_dataset.csv":                  "raw_sellers",
    "olist_geolocation_dataset.csv":              "raw_geolocation",
    "product_category_name_translation.csv":      "raw_category_translation",
}


def load_csv_to_sqlite(csv_path: Path, table_name: str, conn: sqlite3.Connection) -> int:
    """Read a CSV file and write it to SQLite, replacing any existing table."""
    df = pd.read_csv(csv_path, low_memory=False)
    df.to_sql(table_name, conn, if_exists="replace", index=False)
    return len(df)


def main():
    if not RAW_DIR.exists():
        raise FileNotFoundError(
            f"Raw data directory not found: {RAW_DIR}\n"
            "Run: kaggle datasets download -d olistbr/brazilian-ecommerce "
            "-p data/raw --unzip"
        )

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    print(f"Database  : {DB_PATH}")
    print(f"Raw data  : {RAW_DIR}\n")
    print(f"{'File':<55} {'Table':<30} {'Rows':>8}")
    print("-" * 95)

    total_rows = 0
    for csv_file, table_name in CSV_TABLE_MAP.items():
        csv_path = RAW_DIR / csv_file
        if not csv_path.exists():
            print(f"  MISSING  {csv_file}")
            continue
        rows = load_csv_to_sqlite(csv_path, table_name, conn)
        total_rows += rows
        print(f"  OK  {csv_file:<51} {table_name:<30} {rows:>8,}")

    conn.commit()
    conn.close()
    print("-" * 95)
    print(f"  Total rows loaded: {total_rows:,}")
    print("\nIngestion complete.")


if __name__ == "__main__":
    main()
