"""
03_elt_pipeline.py
------------------
Transforms raw tables (raw_*) into the star schema
(DimDate, DimCustomer, DimProduct, DimSeller, FactSales).

Run AFTER 01_data_ingestion.py.

Usage:
    python src/03_elt_pipeline.py
"""

import sqlite3
import pandas as pd
import numpy as np
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH  = BASE_DIR / "data" / "olist_warehouse.db"
DDL_PATH = BASE_DIR / "src" / "02_schema_design.sql"


# ── Helpers ────────────────────────────────────────────────────────────────────

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def run_ddl(conn: sqlite3.Connection):
    """Create star-schema tables if they don't exist."""
    with open(DDL_PATH, "r") as f:
        sql = f.read()
    conn.executescript(sql)
    conn.commit()
    print("DDL applied (star schema tables ready).")


def to_date_key(series: pd.Series) -> pd.Series:
    """Convert a datetime series to integer date keys YYYYMMDD (NaT → NaN)."""
    return pd.to_datetime(series, errors="coerce").dt.strftime("%Y%m%d").apply(
        lambda x: int(x) if pd.notna(x) else None
    )


# ── DimDate ────────────────────────────────────────────────────────────────────

def build_dim_date(conn: sqlite3.Connection, date_series: pd.Series):
    """Generate a DimDate row for every unique date in date_series."""
    dates = pd.to_datetime(date_series.dropna()).dt.normalize().unique()
    dates = pd.DatetimeIndex(dates).sort_values()

    day_names  = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    month_names = ["January","February","March","April","May","June",
                   "July","August","September","October","November","December"]

    rows = []
    for d in dates:
        rows.append({
            "date_key":      int(d.strftime("%Y%m%d")),
            "full_date":     d.date().isoformat(),
            "year":          d.year,
            "quarter":       d.quarter,
            "month":         d.month,
            "month_name":    month_names[d.month - 1],
            "week_of_year":  d.isocalendar()[1],
            "day_of_month":  d.day,
            "day_of_week":   d.dayofweek,
            "day_name":      day_names[d.dayofweek],
            "is_weekend":    int(d.dayofweek >= 5),
        })

    df = pd.DataFrame(rows).drop_duplicates("date_key")
    existing = pd.read_sql("SELECT date_key FROM DimDate", conn)["date_key"].tolist()
    df = df[~df["date_key"].isin(existing)]
    if not df.empty:
        df.to_sql("DimDate", conn, if_exists="append", index=False)
    print(f"  DimDate: {len(df):,} new rows inserted (total dates covered).")


# ── DimCustomer ────────────────────────────────────────────────────────────────

def build_dim_customer(conn: sqlite3.Connection):
    df = pd.read_sql("SELECT * FROM raw_customers", conn)
    df = df.rename(columns={
        "customer_zip_code_prefix": "zip_code_prefix",
        "customer_city":            "city",
        "customer_state":           "state",
    })[["customer_id", "customer_unique_id", "zip_code_prefix", "city", "state"]]
    df = df.drop_duplicates("customer_id")
    df.to_sql("DimCustomer", conn, if_exists="replace", index=False)
    # Restore surrogate key after replace
    conn.execute("""
        CREATE TABLE IF NOT EXISTS _dim_customer_tmp AS SELECT * FROM DimCustomer;
    """)
    print(f"  DimCustomer: {len(df):,} rows.")


def load_dim_customer(conn: sqlite3.Connection):
    df = pd.read_sql("SELECT * FROM raw_customers", conn)
    df = df.rename(columns={
        "customer_zip_code_prefix": "zip_code_prefix",
        "customer_city":            "city",
        "customer_state":           "state",
    })[["customer_id", "customer_unique_id", "zip_code_prefix", "city", "state"]]
    df = df.drop_duplicates("customer_id")
    conn.execute("DELETE FROM DimCustomer")
    df.to_sql("DimCustomer", conn, if_exists="append", index=False)
    conn.commit()
    print(f"  DimCustomer: {len(df):,} rows loaded.")
    return pd.read_sql("SELECT customer_id, customer_key FROM DimCustomer", conn)


# ── DimProduct ─────────────────────────────────────────────────────────────────

def load_dim_product(conn: sqlite3.Connection):
    products = pd.read_sql("SELECT * FROM raw_products", conn)
    translations = pd.read_sql("SELECT * FROM raw_category_translation", conn)

    df = products.merge(translations, on="product_category_name", how="left")
    df = df.rename(columns={
        "product_category_name":         "category_name_pt",
        "product_category_name_english": "category_name_en",
        "product_name_lenght":           "name_length",
        "product_description_lenght":    "description_length",
        "product_photos_qty":            "photos_qty",
        "product_weight_g":              "weight_g",
        "product_length_cm":             "length_cm",
        "product_height_cm":             "height_cm",
        "product_width_cm":              "width_cm",
    })
    df["volume_cm3"] = df["length_cm"] * df["height_cm"] * df["width_cm"]
    df = df[[
        "product_id", "category_name_pt", "category_name_en",
        "name_length", "description_length", "photos_qty",
        "weight_g", "length_cm", "height_cm", "width_cm", "volume_cm3"
    ]].drop_duplicates("product_id")

    conn.execute("DELETE FROM DimProduct")
    df.to_sql("DimProduct", conn, if_exists="append", index=False)
    conn.commit()
    print(f"  DimProduct: {len(df):,} rows loaded.")
    return pd.read_sql("SELECT product_id, product_key FROM DimProduct", conn)


# ── DimSeller ──────────────────────────────────────────────────────────────────

def load_dim_seller(conn: sqlite3.Connection):
    df = pd.read_sql("SELECT * FROM raw_sellers", conn)
    df = df.rename(columns={
        "seller_zip_code_prefix": "zip_code_prefix",
        "seller_city":            "city",
        "seller_state":           "state",
    })[["seller_id", "zip_code_prefix", "city", "state"]]
    df = df.drop_duplicates("seller_id")

    conn.execute("DELETE FROM DimSeller")
    df.to_sql("DimSeller", conn, if_exists="append", index=False)
    conn.commit()
    print(f"  DimSeller: {len(df):,} rows loaded.")
    return pd.read_sql("SELECT seller_id, seller_key FROM DimSeller", conn)


# ── FactSales ──────────────────────────────────────────────────────────────────

def load_fact_sales(conn: sqlite3.Connection,
                    cust_keys: pd.DataFrame,
                    prod_keys: pd.DataFrame,
                    seller_keys: pd.DataFrame):

    orders   = pd.read_sql("SELECT * FROM raw_orders",        conn)
    items    = pd.read_sql("SELECT * FROM raw_order_items",   conn)
    payments = pd.read_sql("SELECT * FROM raw_order_payments", conn)
    reviews  = pd.read_sql("SELECT * FROM raw_order_reviews", conn)

    # ── Aggregate payments (one row per order) ─────────────────────────────────
    pay_agg = (
        payments.sort_values("payment_sequential")
                .groupby("order_id")
                .agg(
                    payment_value=("payment_value", "sum"),
                    payment_type=("payment_type", "first"),
                    payment_installments=("payment_installments", "max"),
                )
                .reset_index()
    )

    # ── Best review per order (most recent) ────────────────────────────────────
    reviews["review_creation_date"] = pd.to_datetime(
        reviews["review_creation_date"], errors="coerce"
    )
    rev_agg = (
        reviews.sort_values("review_creation_date", ascending=False)
               .drop_duplicates("order_id")[["order_id", "review_score"]]
    )

    # ── Build fact base ────────────────────────────────────────────────────────
    fact = items.merge(orders,       on="order_id",      how="left")
    fact = fact.merge(pay_agg,       on="order_id",      how="left")
    fact = fact.merge(rev_agg,       on="order_id",      how="left")
    fact = fact.merge(cust_keys,     on="customer_id",   how="left")
    fact = fact.merge(prod_keys,     on="product_id",    how="left")
    fact = fact.merge(seller_keys,   on="seller_id",     how="left")

    # ── Parse timestamps ───────────────────────────────────────────────────────
    ts_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    for col in ts_cols:
        fact[col] = pd.to_datetime(fact[col], errors="coerce")

    # ── Date keys ─────────────────────────────────────────────────────────────
    fact["purchase_date_key"]           = to_date_key(fact["order_purchase_timestamp"])
    fact["approved_date_key"]           = to_date_key(fact["order_approved_at"])
    fact["delivered_date_key"]          = to_date_key(fact["order_delivered_customer_date"])
    fact["estimated_delivery_date_key"] = to_date_key(fact["order_estimated_delivery_date"])

    # ── Derived measures ──────────────────────────────────────────────────────
    fact["total_sale_amount"] = fact["price"] + fact["freight_value"]
    fact["delivery_days"] = (
        (fact["order_delivered_customer_date"] - fact["order_purchase_timestamp"])
        .dt.days
    )
    fact["delivery_delay_days"] = (
        (fact["order_delivered_customer_date"] - fact["order_estimated_delivery_date"])
        .dt.days
    )

    # ── Select final columns ──────────────────────────────────────────────────
    out = fact[[
        "order_id", "order_item_id",
        "customer_key", "product_key", "seller_key",
        "purchase_date_key", "approved_date_key",
        "delivered_date_key", "estimated_delivery_date_key",
        "price", "freight_value", "total_sale_amount",
        "payment_value", "payment_type", "payment_installments",
        "review_score",
        "delivery_days", "delivery_delay_days",
        "order_status",
    ]].copy()

    # Drop rows missing mandatory keys
    out = out.dropna(subset=["customer_key", "product_key", "seller_key",
                              "purchase_date_key"])

    conn.execute("DELETE FROM FactSales")
    out.to_sql("FactSales", conn, if_exists="append", index=False)
    conn.commit()
    print(f"  FactSales: {len(out):,} rows loaded.")


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}\n"
            "Run 01_data_ingestion.py first."
        )

    conn = get_conn()
    print(f"Connected to: {DB_PATH}\n")

    print("Applying DDL …")
    run_ddl(conn)

    # Collect all date columns for DimDate
    print("\nBuilding DimDate …")
    orders = pd.read_sql("SELECT order_purchase_timestamp, order_approved_at, "
                         "order_delivered_customer_date, order_estimated_delivery_date "
                         "FROM raw_orders", conn)
    all_dates = pd.concat([
        orders["order_purchase_timestamp"],
        orders["order_approved_at"],
        orders["order_delivered_customer_date"],
        orders["order_estimated_delivery_date"],
    ])
    build_dim_date(conn, all_dates)
    conn.commit()

    print("\nLoading dimension tables …")
    cust_keys   = load_dim_customer(conn)
    prod_keys   = load_dim_product(conn)
    seller_keys = load_dim_seller(conn)

    print("\nLoading FactSales …")
    load_fact_sales(conn, cust_keys, prod_keys, seller_keys)

    conn.close()
    print("\nELT pipeline complete.")


if __name__ == "__main__":
    main()
