"""
04_data_quality.py
------------------
Data quality validation suite using Great Expectations (GE).
Falls back to custom pandas / SQL checks when GE is unavailable.

Run AFTER 03_elt_pipeline.py.

Usage:
    python src/04_data_quality.py
"""

import sqlite3
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH  = BASE_DIR / "data" / "olist_warehouse.db"

try:
    import great_expectations as gx
    GE_AVAILABLE = True
except ImportError:
    GE_AVAILABLE = False
    print("[WARN] great_expectations not installed — running custom checks only.\n")


# ── Helpers ────────────────────────────────────────────────────────────────────

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


class CheckResult:
    def __init__(self, name: str, passed: bool, detail: str = ""):
        self.name   = name
        self.passed = passed
        self.detail = detail

    def __repr__(self):
        status = "PASS" if self.passed else "FAIL"
        msg = f"  [{status}] {self.name}"
        if self.detail:
            msg += f" — {self.detail}"
        return msg


results: list[CheckResult] = []


def check(name: str, condition: bool, detail: str = ""):
    r = CheckResult(name, condition, detail)
    results.append(r)
    print(r)
    return r


# ── Raw Layer Checks ───────────────────────────────────────────────────────────

def check_raw_layer(conn):
    print("\n=== Raw Layer Checks ===")

    tables = [
        "raw_orders", "raw_order_items", "raw_order_payments",
        "raw_order_reviews", "raw_customers", "raw_products",
        "raw_sellers", "raw_geolocation", "raw_category_translation",
    ]
    for tbl in tables:
        try:
            cnt = pd.read_sql(f"SELECT COUNT(*) AS n FROM {tbl}", conn).iloc[0, 0]
            check(f"{tbl} loaded", cnt > 0, f"{cnt:,} rows")
        except Exception as e:
            check(f"{tbl} loaded", False, str(e))

    # Orders: no duplicate order_ids in raw_orders
    dup = pd.read_sql(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) AS dup FROM raw_orders", conn
    ).iloc[0, 0]
    check("raw_orders: no duplicate order_id", dup == 0, f"{dup} duplicates found")

    # Customers: no duplicate customer_id
    dup = pd.read_sql(
        "SELECT COUNT(*) - COUNT(DISTINCT customer_id) AS dup FROM raw_customers", conn
    ).iloc[0, 0]
    check("raw_customers: no duplicate customer_id", dup == 0, f"{dup} duplicates")

    # Order items: order_item_id > 0
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM raw_order_items WHERE order_item_id < 1", conn
    ).iloc[0, 0]
    check("raw_order_items: order_item_id >= 1", bad == 0, f"{bad} bad rows")

    # Payments: payment_value >= 0
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM raw_order_payments WHERE payment_value < 0", conn
    ).iloc[0, 0]
    check("raw_order_payments: payment_value >= 0", bad == 0, f"{bad} negative values")

    # Review scores 1–5
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM raw_order_reviews "
        "WHERE review_score NOT IN (1,2,3,4,5)", conn
    ).iloc[0, 0]
    check("raw_order_reviews: review_score in [1,5]", bad == 0, f"{bad} out-of-range")


# ── Star Schema Checks ─────────────────────────────────────────────────────────

def check_star_schema(conn):
    print("\n=== Star Schema Checks ===")

    # Table row counts
    for tbl in ["DimDate", "DimCustomer", "DimProduct", "DimSeller", "FactSales"]:
        cnt = pd.read_sql(f"SELECT COUNT(*) AS n FROM {tbl}", conn).iloc[0, 0]
        check(f"{tbl} populated", cnt > 0, f"{cnt:,} rows")

    # FactSales: no NULL mandatory keys
    null_keys = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales "
        "WHERE customer_key IS NULL OR product_key IS NULL "
        "OR seller_key IS NULL OR purchase_date_key IS NULL", conn
    ).iloc[0, 0]
    check("FactSales: no NULL dimension keys", null_keys == 0, f"{null_keys} nulls")

    # FactSales: no duplicate (order_id, order_item_id)
    dup = pd.read_sql(
        "SELECT COUNT(*) - COUNT(DISTINCT order_id || '-' || order_item_id) AS dup "
        "FROM FactSales", conn
    ).iloc[0, 0]
    check("FactSales: unique (order_id, order_item_id)", dup == 0, f"{dup} duplicates")

    # FactSales: price >= 0
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales WHERE price < 0", conn
    ).iloc[0, 0]
    check("FactSales: price >= 0", bad == 0, f"{bad} negative prices")

    # FactSales: total_sale_amount = price + freight_value
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales "
        "WHERE ABS(total_sale_amount - (price + freight_value)) > 0.01", conn
    ).iloc[0, 0]
    check("FactSales: total_sale_amount == price + freight", bad == 0, f"{bad} mismatches")

    # Referential integrity: all customer_keys in FactSales exist in DimCustomer
    orphan = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales f "
        "LEFT JOIN DimCustomer c ON f.customer_key = c.customer_key "
        "WHERE c.customer_key IS NULL", conn
    ).iloc[0, 0]
    check("FactSales → DimCustomer referential integrity", orphan == 0, f"{orphan} orphans")

    orphan = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales f "
        "LEFT JOIN DimProduct p ON f.product_key = p.product_key "
        "WHERE p.product_key IS NULL", conn
    ).iloc[0, 0]
    check("FactSales → DimProduct referential integrity", orphan == 0, f"{orphan} orphans")

    orphan = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales f "
        "LEFT JOIN DimSeller s ON f.seller_key = s.seller_key "
        "WHERE s.seller_key IS NULL", conn
    ).iloc[0, 0]
    check("FactSales → DimSeller referential integrity", orphan == 0, f"{orphan} orphans")

    orphan = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales f "
        "LEFT JOIN DimDate d ON f.purchase_date_key = d.date_key "
        "WHERE d.date_key IS NULL", conn
    ).iloc[0, 0]
    check("FactSales → DimDate referential integrity", orphan == 0, f"{orphan} orphans")

    # DimDate: date_key = year*10000 + month*100 + day
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM DimDate "
        "WHERE date_key != (year*10000 + month*100 + day_of_month)", conn
    ).iloc[0, 0]
    check("DimDate: date_key matches year/month/day", bad == 0, f"{bad} mismatches")


# ── Business Logic Checks ──────────────────────────────────────────────────────

def check_business_logic(conn):
    print("\n=== Business Logic Checks ===")

    # Delivered orders must have delivery_days >= 0
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales "
        "WHERE order_status = 'delivered' AND delivery_days < 0", conn
    ).iloc[0, 0]
    check("Delivered orders: delivery_days >= 0", bad == 0, f"{bad} violations")

    # Purchase date <= delivered date
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales "
        "WHERE delivered_date_key IS NOT NULL "
        "AND delivered_date_key < purchase_date_key", conn
    ).iloc[0, 0]
    check("Delivered date >= purchase date", bad == 0, f"{bad} violations")

    # At least 80 % of orders have a payment record
    total = pd.read_sql("SELECT COUNT(DISTINCT order_id) AS n FROM FactSales", conn).iloc[0, 0]
    with_pay = pd.read_sql(
        "SELECT COUNT(DISTINCT order_id) AS n FROM FactSales WHERE payment_value IS NOT NULL",
        conn
    ).iloc[0, 0]
    pct = with_pay / total * 100 if total else 0
    check("≥80% orders have payment data", pct >= 80, f"{pct:.1f}%")

    # Review scores only 1–5 (or NULL)
    bad = pd.read_sql(
        "SELECT COUNT(*) AS n FROM FactSales "
        "WHERE review_score IS NOT NULL AND review_score NOT BETWEEN 1 AND 5", conn
    ).iloc[0, 0]
    check("review_score in [1,5] or NULL", bad == 0, f"{bad} violations")


# ── Great Expectations Suite (optional) ───────────────────────────────────────

def run_ge_suite():
    if not GE_AVAILABLE:
        return

    print("\n=== Great Expectations Suite ===")
    try:
        context = gx.get_context()
        df_fact = pd.read_sql("SELECT * FROM FactSales", sqlite3.connect(DB_PATH))

        ds = context.sources.add_pandas("olist_pandas")
        asset = ds.add_dataframe_asset("FactSales")
        batch_req = asset.build_batch_request(dataframe=df_fact)

        suite = context.add_expectation_suite("olist_suite")
        validator = context.get_validator(
            batch_request=batch_req,
            expectation_suite=suite,
        )

        validator.expect_column_values_to_not_be_null("order_id")
        validator.expect_column_values_to_not_be_null("customer_key")
        validator.expect_column_values_to_not_be_null("product_key")
        validator.expect_column_values_to_be_between("price", min_value=0)
        validator.expect_column_values_to_be_between("freight_value", min_value=0)
        validator.expect_column_values_to_be_between(
            "review_score", min_value=1, max_value=5, mostly=0.99
        )
        validator.expect_column_values_to_be_in_set(
            "payment_type",
            ["credit_card", "boleto", "voucher", "debit_card", "not_defined"],
            mostly=0.99,
        )

        results_ge = validator.validate()
        passed = sum(1 for r in results_ge.results if r.success)
        total  = len(results_ge.results)
        print(f"  GE suite: {passed}/{total} expectations passed.")
    except Exception as e:
        print(f"  GE suite error: {e}")


# ── Summary ────────────────────────────────────────────────────────────────────

def print_summary():
    passed = sum(1 for r in results if r.passed)
    failed = sum(1 for r in results if not r.passed)
    print("\n" + "=" * 50)
    print(f"  TOTAL: {len(results)} checks  |  PASS: {passed}  |  FAIL: {failed}")
    print("=" * 50)
    if failed:
        print("\nFailed checks:")
        for r in results:
            if not r.passed:
                print(f"  ✗ {r.name} — {r.detail}")


# ── Entry Point ────────────────────────────────────────────────────────────────

def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}\n"
            "Run 01_data_ingestion.py and 03_elt_pipeline.py first."
        )

    conn = get_conn()
    check_raw_layer(conn)
    check_star_schema(conn)
    check_business_logic(conn)
    conn.close()

    run_ge_suite()
    print_summary()


if __name__ == "__main__":
    main()
