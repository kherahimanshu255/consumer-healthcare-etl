# Consumer Healthcare POS & Syndicated Sell-Out ETL Pipeline

An end-to-end Python and SQL data engineering pipeline simulating multi-source retail ingestion across two years of Consumer Healthcare sales. It ingests messy store-level POS transactions and external syndicated sell-out feeds, enforces automated data quality and reconciliation checks, models a dimensional star schema, runs analytical diagnostics (RCA, 80/20 Pareto, z-score anomaly detection, MMM-ready aggregates), and delivers an interactive one-page Power BI scorecard bridging Tableau calculations to Power BI DAX.

**Tech Stack:** Python (`pandas`, `numpy`, `sqlalchemy`) · SQL (Star Schema, Window Functions) · Power BI Desktop (`.pbix`, DAX) / Tableau · Git · Azure *(Target Conceptual Architecture)*

---

## Local Pipeline Architecture

```mermaid
flowchart TD

subgraph group_generation["Feed generation"]
  node_generator["Synthetic feed generator<br/>[generate_data.py]"]
  node_rawfeeds["Raw POS and syndicated feeds"]
end

subgraph group_etl["ETL and quality"]
  node_etlrun["ETL orchestrator<br/>[etl_pipeline.py]"]
  node_quality["POS cleaning and reconciliation<br/>[etl_pipeline.py]"]
  node_syndclean["Syndicated feed upsert<br/>[etl_pipeline.py]"]
  node_curated["Curated sales feeds"]
  node_quarantine["Rejected and return rows"]
  node_recon["Reconciliation report"]
end

subgraph group_analytics["Business analytics"]
  node_analysisrun["Analytics runner<br/>[analysis.py]"]
  node_rca["Root cause analysis<br/>[analysis.py]"]
  node_pareto["SKU and store Pareto<br/>[analysis.py]"]
  node_anomaly["Weekly anomaly detection<br/>[analysis.py]"]
  node_mmm["MMM weekly aggregates<br/>[analysis.py]"]
  node_analysisreports["Analysis reports"]
end

subgraph group_serving["SQL and BI"]
  node_schema[("Dimensional star schema<br/>[schema.sql]")]
  node_sqlanalytics["SQL analytical queries<br/>[analytics.sql]"]
  node_scorecard["Power BI scorecard"]
end

node_analyst(("Analyst"))
node_businessuser(("Business user"))

node_analyst -->|"runs"| node_generator
node_generator -->|"writes"| node_rawfeeds
node_analyst -->|"runs"| node_etlrun
node_etlrun -->|"loads"| node_rawfeeds
node_etlrun -->|"calls"| node_quality
node_etlrun -->|"calls"| node_syndclean
node_quality -->|"writes"| node_quarantine
node_quality -->|"produces"| node_curated
node_syndclean -->|"produces"| node_curated
node_etlrun -->|"writes"| node_recon
node_analyst -->|"runs"| node_analysisrun
node_analysisrun -->|"loads"| node_curated
node_analysisrun -->|"calls"| node_rca
node_analysisrun -->|"calls"| node_pareto
node_analysisrun -->|"calls"| node_anomaly
node_analysisrun -->|"calls"| node_mmm
node_rca -->|"writes"| node_analysisreports
node_pareto -->|"writes"| node_analysisreports
node_anomaly -->|"writes"| node_analysisreports
node_mmm -->|"writes"| node_analysisreports
node_curated -.->|"modeled as"| node_schema
node_schema -.->|"queried by"| node_sqlanalytics
node_curated -->|"feeds"| node_scorecard
node_businessuser -->|"views"| node_scorecard

click node_generator "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/generate_data.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/generate_data.py)"
click node_etlrun "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/etl_pipeline.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/etl_pipeline.py)"
click node_quality "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/etl_pipeline.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/etl_pipeline.py)"
click node_syndclean "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/etl_pipeline.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/etl_pipeline.py)"
click node_recon "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/reports/reconciliation_report.json](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/reports/reconciliation_report.json)"
click node_analysisrun "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py)"
click node_rca "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py)"
click node_pareto "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py)"
click node_anomaly "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py)"
click node_mmm "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/src/analysis.py)"
click node_schema "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/sql/schema.sql](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/sql/schema.sql)"
click node_sqlanalytics "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/sql/analytics.sql](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/sql/analytics.sql)"
click node_scorecard "[https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/powerbi/consumer_healthcare_scorecard.pbix](https://github.com/kherahimanshu255/consumer-healthcare-etl/blob/main/powerbi/consumer_healthcare_scorecard.pbix)"

classDef toneBlue fill:#dbeafe,stroke:#2563eb,stroke-width:1.5px,color:#172554
classDef toneAmber fill:#fef3c7,stroke:#d97706,stroke-width:1.5px,color:#78350f
classDef toneMint fill:#dcfce7,stroke:#16a34a,stroke-width:1.5px,color:#14532d
classDef toneRose fill:#ffe4e6,stroke:#e11d48,stroke-width:1.5px,color:#881337
classDef toneIndigo fill:#e0e7ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81

class node_generator,node_rawfeeds,node_businessuser toneBlue
class node_etlrun,node_quality,node_syndclean,node_curated,node_quarantine,node_recon toneAmber
class node_analysisrun,node_rca,node_pareto,node_anomaly,node_mmm,node_analysisreports toneMint
class node_schema,node_sqlanalytics,node_scorecard toneRose
class node_analyst toneIndigo
```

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
| Total POS Sell-Out Revenue | 128,199,145.47 (`128.20M`) |
| YoY Sales Growth (2025 vs. 2024) | `-1.26%` |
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
├── powerbi/
│   └── consumer_healthcare_scorecard.pbix  # Interactive one-page Power BI report
├── reports/
│   ├── raw_baseline.json
│   ├── reconciliation_report.json
│   └── bi_validation_scorecard.png         # Power BI scorecard screenshot
├── sql/
│   ├── schema.sql            # Star schema & append-only pipeline audit DDL
│   └── analytics.sql         # Joins, window functions (LAG, RANK, rolling avg), reconciliation
├── src/
│   ├── generate_data.py      # Synthetic POS, syndicated, product & store generator
│   ├── etl_pipeline.py       # Schema mapping, DQ checks, upsert & reconciliation engine
│   └── analysis.py           # RCA, 80/20 Pareto, z-score anomalies & MMM-ready aggregates
├── requirements.txt
└── README.md
```

---

## Interactive Power BI Report

The repository includes a live Power BI Desktop report at [`powerbi/consumer_healthcare_scorecard.pbix`](powerbi/consumer_healthcare_scorecard.pbix) built on the curated CSV outputs (`clean_pos_sales.csv`, `clean_syndicated_sellout.csv`) and a `dim_date` calendar table:

- **Top KPI Row:** Total Revenue (`128.20M`), YoY Sales Growth (`-1.26%`), Syndicated vs. POS Variance (`-1.64%`), and Data Quality Pass Rate (`99.18%`).
- **Interactive Slicers:** Filter across **Region** (`East`, `North`, `South`, `West`) and **Category** (`Cold & Flu`, `Digestive Health`, `Pain Relief`, `Skin & Wound Care`, `Vitamins`).
- **80/20 SKU Pareto Chart:** Ranked column chart of `Total Revenue` by `sku_code` with `SKU Revenue Share %` tooltips.
- **Weekly Trend & Rolling Average:** Dual-line chart comparing weekly `Total Revenue` against `4-Week Rolling Avg Revenue` across 2024–2025.

![Power BI Validation Scorecard](reports/bi_validation_scorecard.png)

---

## Key Components

- **Multi-Source Synthetic Data (`src/generate_data.py`):** Generates `store_pos_sales.csv` (110k+ rows), `syndicated_sellout_feed.csv` (external provider schema with reporting lags and retrospective restatements), `product_sku_hierarchy.csv`, and `store_region_master.csv` with intentional data flaws (duplicate IDs, null keys, mixed date formats, negative quantities/revenue, and price spikes).
- **ETL & Data Quality Engine (`src/etl_pipeline.py`):** Standardizes dates to ISO-8601 (`YYYY-MM-DD`), quarantines missing primary/join keys and invalid dates, deduplicates `txn_id` while tracking removed revenue, isolates negative returns into an exception file, performs version-aware idempotent upserts (`week_start_date + region + category`), and writes `reports/reconciliation_report.json`.
- **Star Schema & SQL Analytics (`sql/schema.sql`, `sql/analytics.sql`):** Defines `dim_product`, `dim_store`, `dim_date`, `fact_pos_sales`, `fact_syndicated_sellout`, and append-only `audit_pipeline_runs`, alongside multi-table joins, `LAG` / `RANK` / 4-week rolling averages, and POS-vs-syndicated variance queries.
- **Analytics & Modeling Prep (`src/analysis.py`):** Decomposes `>15%` weekly category-region revenue shifts into volume, price, and promo/distribution effects; ranks SKUs and stores for 80/20 Pareto prioritization; flags rolling 8-week z-score anomalies (`|z| >= 2.0`); and exports a weekly brand/region table ready for Marketing Mix Modeling (MMM).

---

## Tableau to Power BI (DAX) Translation

Full formulas and implementation notes live in [docs/tableau_to_dax.md](docs/tableau_to_dax.md).

| Metric | Tableau Concept | Power BI DAX Pattern |
| --- | --- | --- |
| YoY Sales Growth (2025 vs. 2024) | `LOOKUP(SUM([Revenue]), -52)` delta ratio | `DIVIDE(Rev2025 - Rev2024, Rev2024)` using `CALCULATE(..., dim_date[Year] = ...)` |
| SKU / Category Share | `{FIXED ... : SUM([Revenue])} / {SUM([Revenue])}` | `DIVIDE([Total Revenue], CALCULATE([Total Revenue], ALL(clean_pos_sales[sku_code])))` |
| 4-Week Rolling Avg | `WINDOW_AVG(SUM([Revenue]), -3, 0)` | `AVERAGEX` over `VALUES(dim_date[WeekStart])` within `DATESINPERIOD` |
| Syndicated vs. POS Variance % | Cross-source blend variance ratio | `DIVIDE(SUM(clean_syndicated_sellout[syndicated_revenue]) - [Total Revenue], [Total Revenue])` |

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
| Serving & BI | Relational star schema + Power BI Desktop (`.pbix`) | Azure SQL Database + Power BI Service |
| Monitoring & Audit | `audit_pipeline_runs` + JSON reports | Azure Monitor + failure/variance alerts |

---

## How to Run Locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python src/generate_data.py
python src/etl_pipeline.py
python src/analysis.py
```

To inspect the interactive dashboard, open `powerbi/consumer_healthcare_scorecard.pbix` in **Power BI Desktop**.