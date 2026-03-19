-- =============================================================================
-- 02_schema_design.sql
-- Star Schema DDL for the Olist Brazilian E-Commerce Data Warehouse
--
-- Dimensions : DimDate, DimCustomer, DimProduct, DimSeller
-- Fact Table : FactSales
--
-- Compatible with SQLite (default) and PostgreSQL.
-- For PostgreSQL replace INTEGER with SERIAL for surrogate keys.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- DimDate
-- One row per calendar day; populated by 03_elt_pipeline.py
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS DimDate (
    date_key            INTEGER PRIMARY KEY,   -- surrogate key YYYYMMDD
    full_date           DATE        NOT NULL,
    year                INTEGER     NOT NULL,
    quarter             INTEGER     NOT NULL,
    month               INTEGER     NOT NULL,
    month_name          TEXT        NOT NULL,
    week_of_year        INTEGER     NOT NULL,
    day_of_month        INTEGER     NOT NULL,
    day_of_week         INTEGER     NOT NULL,  -- 0=Mon … 6=Sun
    day_name            TEXT        NOT NULL,
    is_weekend          INTEGER     NOT NULL   -- 0 / 1
);

-- -----------------------------------------------------------------------------
-- DimCustomer
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS DimCustomer (
    customer_key        INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id         TEXT        NOT NULL UNIQUE,
    customer_unique_id  TEXT        NOT NULL,
    zip_code_prefix     TEXT,
    city                TEXT,
    state               TEXT
);

-- -----------------------------------------------------------------------------
-- DimProduct
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS DimProduct (
    product_key             INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id              TEXT        NOT NULL UNIQUE,
    category_name_pt        TEXT,
    category_name_en        TEXT,
    name_length             INTEGER,
    description_length      INTEGER,
    photos_qty              INTEGER,
    weight_g                REAL,
    length_cm               REAL,
    height_cm               REAL,
    width_cm                REAL,
    volume_cm3              REAL        -- derived: length * height * width
);

-- -----------------------------------------------------------------------------
-- DimSeller
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS DimSeller (
    seller_key          INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id           TEXT        NOT NULL UNIQUE,
    zip_code_prefix     TEXT,
    city                TEXT,
    state               TEXT
);

-- -----------------------------------------------------------------------------
-- FactSales
-- Grain: one row per order line item
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS FactSales (
    fact_id                     INTEGER PRIMARY KEY AUTOINCREMENT,

    -- Natural keys (retained for traceability)
    order_id                    TEXT        NOT NULL,
    order_item_id               INTEGER     NOT NULL,

    -- Foreign keys to dimensions
    customer_key                INTEGER     NOT NULL REFERENCES DimCustomer(customer_key),
    product_key                 INTEGER     NOT NULL REFERENCES DimProduct(product_key),
    seller_key                  INTEGER     NOT NULL REFERENCES DimSeller(seller_key),
    purchase_date_key           INTEGER     NOT NULL REFERENCES DimDate(date_key),
    approved_date_key           INTEGER     REFERENCES DimDate(date_key),
    delivered_date_key          INTEGER     REFERENCES DimDate(date_key),
    estimated_delivery_date_key INTEGER     REFERENCES DimDate(date_key),

    -- Measures
    price                       REAL        NOT NULL,
    freight_value               REAL        NOT NULL,
    total_sale_amount           REAL        NOT NULL,   -- price + freight_value
    payment_value               REAL,
    payment_type                TEXT,
    payment_installments        INTEGER,
    review_score                INTEGER,

    -- Derived / calculated
    delivery_days               INTEGER,    -- delivered - purchased (calendar days)
    delivery_delay_days         INTEGER,    -- delivered - estimated (negative = early)
    order_status                TEXT,

    UNIQUE (order_id, order_item_id)
);

-- Indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_fact_purchase_date  ON FactSales(purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_customer       ON FactSales(customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_product        ON FactSales(product_key);
CREATE INDEX IF NOT EXISTS idx_fact_seller         ON FactSales(seller_key);
CREATE INDEX IF NOT EXISTS idx_fact_order          ON FactSales(order_id);
