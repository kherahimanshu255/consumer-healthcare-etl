-- Star Schema DDL for Consumer Healthcare POS & Syndicated Sell-Out Pipeline

CREATE TABLE IF NOT EXISTS dim_product (
    sku_code        VARCHAR(32) PRIMARY KEY,
    brand           VARCHAR(100) NOT NULL,
    sub_category    VARCHAR(100) NOT NULL,
    category        VARCHAR(100) NOT NULL,
    base_unit_price DECIMAL(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_store (
    store_id   VARCHAR(32) PRIMARY KEY,
    city       VARCHAR(100) NOT NULL,
    region     VARCHAR(50) NOT NULL,
    channel    VARCHAR(50) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key        DATE PRIMARY KEY,
    year_num        INT NOT NULL,
    quarter_num     INT NOT NULL,
    month_num       INT NOT NULL,
    month_name      VARCHAR(20) NOT NULL,
    week_start_date DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_pos_sales (
    txn_id       VARCHAR(32) PRIMARY KEY,
    sale_date    DATE NOT NULL,
    store_id     VARCHAR(32) NOT NULL REFERENCES dim_store(store_id),
    sku_code     VARCHAR(32) NOT NULL REFERENCES dim_product(sku_code),
    units_sold   INT NOT NULL CHECK (units_sold >= 0),
    revenue      DECIMAL(14, 2) NOT NULL CHECK (revenue >= 0),
    promo_flag   INT NOT NULL DEFAULT 0,
    discount_pct DECIMAL(6, 2) NOT NULL DEFAULT 0.00
);

CREATE TABLE IF NOT EXISTS fact_syndicated_sellout (
    week_start_date     DATE NOT NULL,
    region              VARCHAR(50) NOT NULL,
    category            VARCHAR(100) NOT NULL,
    syndicated_units    DECIMAL(14, 2) NOT NULL,
    syndicated_revenue  DECIMAL(14, 2) NOT NULL,
    reporting_lag_days  INT,
    data_provider       VARCHAR(50),
    restatement_version INT NOT NULL DEFAULT 1,
    PRIMARY KEY (week_start_date, region, category)
);

-- Append-only execution & reconciliation audit history
CREATE TABLE IF NOT EXISTS audit_pipeline_runs (
    run_id               SERIAL PRIMARY KEY,
    run_timestamp        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    feed_name            VARCHAR(64) NOT NULL,
    raw_rows             INT NOT NULL,
    clean_loaded_rows    INT NOT NULL,
    quarantined_rows     INT NOT NULL,
    duplicates_dropped   INT NOT NULL,
    revenue_variance_pct DECIMAL(10, 6),
    status               VARCHAR(24) NOT NULL
);