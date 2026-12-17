# consumer-healthcare-etl# Consumer Healthcare POS & Syndicated Sell-Out ETL Pipeline (with Azure Architecture & BI Migration)

An end-to-end Python and SQL data engineering project simulating multi-source retail ingestion for Consumer Healthcare across 2 years of weekly/daily operations. It generates messy synthetic POS and syndicated sell-out feeds, enforces automated completeness, deduplication, return/anomaly separation, and idempotent retrospective restatement upserts, reconciles source-to-target counts and revenue totals, models a star schema, runs analytical diagnostics (RCA, 80/20 Pareto, z-score benchmarking, MMM-ready weekly tables), and bridges Tableau calculations to Power BI DAX[cite: 6].

---

## Repository Structure

```text
├── data/
│   ├── raw/                  # Raw CSV feeds generated locally (gitignored)
│   ├── quarantine/           # Rejected rows & return/negative-value exceptions (gitignored)
│   └── curated/              # Cleaned POS & upserted syndicated datasets (gitignored)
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

## Pipeline Overview & Engineering Highlights

- **Multi-Source Synthetic Feeds (`src/generate_data.py`):** Generates `store_pos_sales.csv` (110k+ rows across 2 years), `syndicated_sellout_feed.csv` (external Nielsen/IQVIA/IRI-style schema, reporting lags, and retrospective restatements), `product_sku_hierarchy.csv` (SKU -> brand -> sub-category -> category), and `store_region_master.csv` (store -> city -> region -> channel) with intentional flaws (duplicate `txn_id`, null keys, mixed date formats, negative units/revenue, and revenue spikes)[cite: 6].
- **ETL, Data Quality & Reconciliation (`src/etl_pipeline.py`):** Standardizes dates to ISO-8601 (`YYYY-MM-DD`), quarantines missing primary/join keys or invalid dates (`data/quarantine/rejected_rows.csv`), drops duplicate `txn_id` rows while tracking their revenue impact, separates negative quantities/revenue into `data/quarantine/return_anomalies.csv`, applies idempotent version-aware upserts on syndicated feeds (`week_start_date + region + category`), and emits `reports/reconciliation_report.json`[cite: 6].
- **Star Schema & SQL Analytics (`sql/schema.sql`, `sql/analytics.sql`):** Defines `dim_product`, `dim_store`, `dim_date`, `fact_pos_sales`, `fact_syndicated_sellout`, and append-only `audit_pipeline_runs`, paired with multi-table joins, `LAG` / `RANK` / rolling window queries, and POS-vs-syndicated variance queries[cite: 6].
- **Analytics & Modeling Prep (`src/analysis.py`):** Decomposes `>15%` weekly category-region shifts into volume, price, and promo/distribution effects; computes SKU and store 80/20 Pareto rankings; flags rolling z-score demand anomalies (`|z| >= 2.0`); and exports a weekly brand/region table formatted for Marketing Mix Modeling (MMM)[cite: 6].
- **BI Scorecard & DAX Translation (`src/bi_scorecard.py`, `docs/tableau_to_dax.md`):** Generates executive KPIs and a preview chart (`reports/bi_validation_scorecard.png`) alongside DAX equivalents for YoY growth, revenue share/Pareto, and 4-week rolling averages[cite: 6].

![BI Validation Scorecard](reports/bi_validation_scorecard.png)

---

## Tableau to Power BI (DAX) Summary

Full formulas and notes are documented in [docs/tableau_to_dax.md](docs/tableau_to_dax.md)[cite: 6]:

| Metric | Tableau Concept | Power BI DAX Pattern |
| --- | --- | --- |
| YoY Sales Growth | `LOOKUP(SUM([Revenue]), -52)` delta ratio | `DIVIDE` with `SAMEPERIODLASTYEAR(dim_date[Date])`[cite: 6] |
| SKU / Category Share | `{FIXED ... : SUM([Revenue])} / {SUM([Revenue])}` | `DIVIDE([Total Revenue], CALCULATE([Total Revenue], ALL(...)))`[cite: 6] |
| 4-Week Rolling Avg | `WINDOW_AVG(SUM([Revenue]), -3, 0)` | `AVERAGEX` over `VALUES(dim_date[Week])` within `DATESINPERIOD`[cite: 6] |

---

## Target Production Azure Architecture (Conceptual Mapping)

> **Note:** This section maps the local Python/SQL reference pipeline to a target Microsoft Azure architecture for cloud design discussions—it is a conceptual architecture blueprint rather than a claim of live cloud deployment[cite: 6].

```mermaid
flowchart LR
    A["Raw POS & Syndicated Drops"] --> B["ADLS Gen2 / Blob Storage\n(raw/ container)"]
    B --> C["Azure Data Factory (ADF)\n(Scheduled Triggers & Retries)"]
    C --> D["Azure Databricks (PySpark) / ADF Flows\n(DQ, Deduplication, Upserts, Analytics)"]
    D --> E["ADLS Gen2\n(curated/ & quarantine/)"]
    D --> F["Azure SQL Database\n(Star Schema & audit_pipeline_runs)"]
    F --> G["Power BI Service\n(Scheduled Refresh & Scorecards)"]
    F --> H["Azure Monitor & Alerts\n(Job Failure / Variance > 0.1%)"]
```

- **Ingestion & Storage:** Raw POS and syndicated CSV drops land in **Azure Blob Storage / ADLS Gen2** (`raw/`), with validated outputs written to `curated/` and bad/return records routed to `quarantine/`[cite: 6].
- **Orchestration & Scheduling:** **Azure Data Factory (ADF)** coordinates scheduled ingestion and transformation runs with retry policies and pipeline failure alerts[cite: 6].
- **Transformation & Compute:** Local `pandas` stages map to **Azure Databricks (PySpark)** or **ADF Data Flows** when scaling across larger multi-market retail volumes[cite: 6].
- **Serving & BI Layer:** Local relational tables map to **Azure SQL Database** serving **Power BI Service** datasets and executive scorecards[cite: 6].
- **Monitoring & Alerting:** `audit_pipeline_runs` metrics feed **Azure Monitor** alerts (e.g., email/Teams notifications on job failure or reconciliation variance exceeding `0.1%`)[cite: 6].

---

## Resume & JD Alignment Summary

- **Retail & Consumer Healthcare Domain:** POS transactions, syndicated sell-out feeds (Nielsen/IQVIA/IRI-style), promotional lift/discounting, and multi-tier product/store hierarchies[cite: 6].
- **Data Engineering & Quality:** Python (`pandas`, `numpy`, `sqlalchemy`), SQL star schemas, schema normalization, completeness/uniqueness/business-rule checks, idempotent restatement upserts, source-to-target reconciliation, and audit logging[cite: 6].
- **Analytics & BI:** Root-cause variance decomposition, 80/20 Pareto prioritization, rolling z-score anomaly detection, MMM-ready weekly aggregation, Power BI (DAX), and Tableau-to-DAX translation[cite: 6].
- **Cloud Architecture (Target):** Conceptual Azure mapping across ADLS Gen2 / Blob Storage, ADF, Databricks/PySpark, Azure SQL Database, and Azure Monitor[cite: 6].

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