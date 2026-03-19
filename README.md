# Brazilian E-Commerce Data Pipeline — Olist Dataset

## Project Overview

End-to-end data engineering pipeline built on the [Brazilian E-Commerce Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). The pipeline covers raw data ingestion, star-schema data warehouse design, ELT transformation, data quality testing, and exploratory analysis.

---

## Dataset

| File | Description |
|---|---|
| `olist_orders_dataset.csv` | Order header: status, timestamps |
| `olist_order_items_dataset.csv` | Line items: product, seller, price, freight |
| `olist_order_payments_dataset.csv` | Payment method and value per order |
| `olist_order_reviews_dataset.csv` | Customer review scores and comments |
| `olist_customers_dataset.csv` | Customer city, state, zip code |
| `olist_products_dataset.csv` | Product category, dimensions, weight |
| `olist_sellers_dataset.csv` | Seller city, state, zip code |
| `olist_geolocation_dataset.csv` | Zip-code to lat/lng mapping |
| `product_category_name_translation.csv` | Portuguese → English category names |

Download via Kaggle API:
```bash
kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
```

---

## Architecture

```
[Kaggle CSVs]
     │
     ▼
01_data_ingestion.py   ──► SQLite raw schema (raw.*)
     │
     ▼
dbt (staging models)   ──► Cleaned staging layer (stg_*)
     │
     ▼
dbt (mart models)      ──► Star schema (DimCustomer, DimProduct,
     │                                  DimSeller, DimDate, FactSales)
     ▼
04_data_quality.py     ──► Great Expectations validation suite
     │
     ▼
05_analysis.ipynb      ──► EDA + KPIs + Visualisations
```

See `docs/architecture.md` for the full diagram and design rationale.

---

## Project Structure

```
olist_ecommerce_project/
├── data/
│   └── raw/                        # Place downloaded CSVs here
├── src/
│   ├── 01_data_ingestion.py        # Load CSVs → SQLite raw layer
│   ├── 02_schema_design.sql        # Star schema DDL
│   ├── 03_elt_pipeline.py          # Python ELT: raw → star schema
│   └── 04_data_quality.py         # Great Expectations test suite
├── notebooks/
│   └── 05_analysis.ipynb           # Full EDA and business insights
├── dbt_project/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── models/
│   │   ├── staging/                # stg_* models (cleansed raw)
│   │   └── marts/                  # Dim* and Fact* models
│   └── tests/
│       └── schema_tests.yml
├── docs/
│   └── architecture.md
├── requirements.txt
└── README.md
```

---

## Setup & Execution

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Download dataset
```bash
# Configure Kaggle API key (~/.kaggle/kaggle.json) first
kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
```

### 3. Ingest raw data
```bash
python src/01_data_ingestion.py
```

### 4. Run ELT pipeline (Python)
```bash
python src/03_elt_pipeline.py
```

### 5. Run dbt transformations (optional)
```bash
cd dbt_project
dbt run
dbt test
```

### 6. Run data quality checks
```bash
python src/04_data_quality.py
```

### 7. Launch analysis notebook
```bash
jupyter notebook notebooks/05_analysis.ipynb
```

---

## Key Metrics Produced

- Monthly revenue trend (2016–2018)
- Top-10 product categories by revenue
- Customer segmentation (RFM: Recency, Frequency, Monetary)
- Average delivery time vs. estimated delivery time by state
- Payment method distribution
- Review score distribution and correlation with delivery delay

---

## Tool Choices

| Layer | Tool | Rationale |
|---|---|---|
| Storage | SQLite | Zero-config, portable; swap for PostgreSQL/BigQuery in production |
| Transformation | dbt-core + Python | SQL lineage + Python flexibility |
| Data Quality | Great Expectations | Industry-standard, rich HTML reports |
| Analysis | pandas + matplotlib/seaborn | Standard Python data-science stack |
| Orchestration | Script-based (sequential) | Sufficient for project scope; Airflow/Dagster noted as next step |
