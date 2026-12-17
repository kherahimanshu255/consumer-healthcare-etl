# Consumer Healthcare POS & Syndicated Sell-Out ETL Pipeline

An end-to-end Python and SQL data engineering pipeline simulating multi-source retail ingestion across two years of Consumer Healthcare sales. It ingests messy store-level POS transactions and external syndicated sell-out feeds, enforces automated data quality and reconciliation checks, models a dimensional star schema, runs analytical diagnostics (RCA, 80/20 Pareto, z-score anomaly detection, MMM-ready aggregates), and bridges Tableau calculations to Power BI DAX.

**Tech Stack:** Python (`pandas`, `numpy`, `sqlalchemy`, `matplotlib`) · SQL (Star Schema, Window Functions) · Power BI (DAX) / Tableau · Git · Azure *(Target Conceptual Architecture)*

---

## Verified Pipeline Results (Latest Run)

| Metric | Value |
| --- | --- |
| Raw POS Transactions Ingested | 110,350 |
| Clean Loaded Transactions | 109,442 (`99.18%` pass rate) |
| Quarantined (Missing Keys / Invalid Dates) | 399 |
| Return / Negative-Value Exceptions | 160 |
| Exact Duplicate `txn_id` Dropped | 349 |
| Row Balance Difference | `0` |
| Revenue Reconciliation Variance | `0.0%` (`< 0.01%` threshold) |
| Syndicated Restatements Merged (Idempotent Upsert) | 120 (`2,240` → `2,120` rows) |
| Total POS Sell-Out Revenue | 128,199,145.47 |
| Syndicated vs. POS Variance | `-1.64%` |

---

## Repository Structure

```text
├── data/
│   ├── raw/                  # Raw CSV feeds generated locally (gitignored)
│   ├── quarantine/           # Rejected rows & return anomalies (gitignored)
│   └── curated/              # Cleaned POS & upserted syndicated feeds (gitignored)
├── docs/
│   └── tableau_to_dax.md     # Tableau-to-Power BI (DAX) calculation translation guide
├── reports/
│   ├── raw_baseline.json
│   ├── reconciliation_report.json
│   ├── bi_validation_scorecard.json
│   └── bi_validation_scorecard.png
├── sql/
│   ├── schema.sql            # Star schema & append-only pipeline audit DDL
│   └── analytics.sql         # Joins, window functions (LAG, RANK, rolling avg), reconciliation
├── src/
│   ├── generate_data.py      # Synthetic POS, syndicated, product & store generator
│   ├── etl_pipeline.py       # Schema mapping, DQ checks, upsert & reconciliation engine
│   ├── analysis.py           # RCA, 80/20 Pareto, z-score anomalies & MMM-ready aggregates
│   └── bi_scorecard.py       # BI KPI scorecard & preview chart generator
├── requirements.txt
└── README.md
```

---

## Key Components

- **Multi-Source Synthetic Data (`src/generate_data.py`):** Generates `store_pos_sales.csv` (110k+ rows), `syndicated_sellout_feed.csv` (external provider schema with reporting lags and retrospective restatements), `product_sku_hierarchy.csv`, and `store_region_master.csv` with intentional data flaws (duplicate IDs, null keys, mixed date formats, negative quantities/revenue, and price spikes).
- **ETL & Data Quality Engine (`src/etl_pipeline.py`):** Standardizes dates to ISO-8601 (`YYYY-MM-DD`), quarantines missing primary/join keys and invalid dates, deduplicates `txn_id` while tracking removed revenue, isolates negative returns into an exception file, performs version-aware idempotent upserts (`week_start_date + region + category`), and writes `reports/reconciliation_report.json`.
- **Star Schema & SQL Analytics (`sql/schema.sql`, `sql/analytics.sql`):** Defines `dim_product`, `dim_store`, `dim_date`, `fact_pos_sales`, `fact_syndicated_sellout`, and append-only `audit_pipeline_runs`, alongside multi-table joins, `LAG` / `RANK` / 4-week rolling averages, and POS-vs-syndicated variance queries.
- **Analytics & Modeling Prep (`src/analysis.py`):** Decomposes `>15%` weekly category-region revenue shifts into volume, price, and promo/distribution effects; ranks SKUs and stores for 80/20 Pareto prioritization; flags rolling 8-week z-score anomalies (`|z| >= 2.0`); and exports a weekly brand/region table ready for Marketing Mix Modeling (MMM).
- **BI Validation Scorecard (`src/bi_scorecard.py`):** Outputs executive KPIs (`reports/bi_validation_scorecard.json`) and a visual scorecard (`reports/bi_validation_scorecard.png`).

![BI Validation Scorecard](reports/bi_validation_scorecard.png)

---

## Tableau to Power BI (DAX) Translation

Full formulas and implementation notes live in [docs/tableau_to_dax.md](docs/tableau_to_dax.md).

| Metric | Tableau Concept | Power BI DAX Pattern |
| --- | --- | --- |
| YoY Sales Growth | `LOOKUP(SUM([Revenue]), -52)` delta ratio | `DIVIDE` with `SAMEPERIODLASTYEAR(dim_date[Date])` |
| SKU / Category Share | `{FIXED ... : SUM([Revenue])} / {SUM([Revenue])}` | `DIVIDE([Total Revenue], CALCULATE([Total Revenue], ALL(...)))` |
| 4-Week Rolling Avg | `WINDOW_AVG(SUM([Revenue]), -3, 0)` | `AVERAGEX` over `VALUES(dim_date[Week])` within `DATESINPERIOD` |

---

## Target Production Azure Architecture (Conceptual)

This blueprint maps the local Python/SQL pipeline to Microsoft Azure equivalents for cloud deployment discussions. *(Conceptual architecture only—not deployed live on Azure.)*

```mermaid
flowchart LR
    A["Raw POS & Syndicated Drops"] --> B["ADLS Gen2 / Blob Storage\n(raw/)"]
    B --> C["Azure Data Factory\n(Triggers & Retries)"]
    C --> D["Azure Databricks (PySpark) / ADF Flows\n(DQ, Dedup, Upserts, Analytics)"]
    D --> E["ADLS Gen2\n(curated/ & quarantine/)"]
    D --> F["Azure SQL Database\n(Star Schema & audit_pipeline_runs)"]
    F --> G["Power BI Service\n(Scheduled Refresh)"]
    F --> H["Azure Monitor\n(Failure & Variance Alerts)"]
```

| Layer | Local Implementation | Target Azure Equivalent |
| --- | --- | --- |
| Ingestion & Storage | `data/raw/`, `curated/`, `quarantine/` | Azure Blob Storage / ADLS Gen2 |
| Orchestration | Manual / local script trigger | Azure Data Factory (ADF) |
| Transformation | `pandas` / `numpy` ETL scripts | Azure Databricks (PySpark) / ADF Data Flows |
| Serving & BI | Relational star schema + scorecard PNG | Azure SQL Database + Power BI Service |
| Monitoring & Audit | `audit_pipeline_runs` + JSON reports | Azure Monitor + failure/variance alerts |

---

## How to Run Locally

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python src/generate_data.py
python src/etl_pipeline.py
python src/analysis.py
python src/bi_scorecard.py
```