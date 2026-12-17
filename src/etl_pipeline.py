from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd


def load_raw_feeds(raw_dir: Path) -> dict[str, pd.DataFrame]:
    return {
        "pos": pd.read_csv(
            raw_dir / "store_pos_sales.csv",
            dtype={"txn_id": "string", "store_id": "string", "sku_code": "string"},
        ),
        "synd": pd.read_csv(raw_dir / "syndicated_sellout_feed.csv"),
        "products": pd.read_csv(raw_dir / "product_sku_hierarchy.csv"),
        "stores": pd.read_csv(raw_dir / "store_region_master.csv"),
    }


def process_pos_sales(
    df_pos_raw: pd.DataFrame,
    df_products: pd.DataFrame,
    df_stores: pd.DataFrame,
    quarantine_dir: Path,
) -> tuple[pd.DataFrame, dict]:
    raw_rows = int(len(df_pos_raw))
    raw_revenue_sum = float(np.nansum(df_pos_raw["revenue"].to_numpy(dtype=float)))

    df = df_pos_raw.copy()
    df["txn_id"] = df["txn_id"].str.strip()
    df["store_id"] = df["store_id"].str.strip()
    df["sku_code"] = df["sku_code"].str.strip()
    df["parsed_date"] = pd.to_datetime(df["date"], format="mixed", errors="coerce")
    df["sale_date"] = df["parsed_date"].dt.strftime("%Y-%m-%d")

    # 1. Quarantine completeness failures (missing critical keys or invalid dates)
    missing_mask = (
        df["txn_id"].isna()
        | (df["txn_id"] == "")
        | df["store_id"].isna()
        | (df["store_id"] == "")
        | df["sku_code"].isna()
        | (df["sku_code"] == "")
        | df["parsed_date"].isna()
    )
    quarantined_df = df[missing_mask].drop(columns=["parsed_date"]).copy()
    quarantined_df["quarantine_reason"] = "missing_key_or_invalid_date"
    quarantined_df.to_csv(quarantine_dir / "rejected_rows.csv", index=False)

    df_valid_keys = df[~missing_mask].copy()

    # 2. Deduplicate exact txn_id rows and capture dropped duplicate revenue
    dup_mask = df_valid_keys.duplicated(subset=["txn_id"], keep="first")
    dropped_dups_df = df_valid_keys[dup_mask].copy()
    df_dedup = df_valid_keys[~dup_mask].copy()
    duplicates_dropped = int(len(dropped_dups_df))

    # 3. Separate negative quantities/revenue (returns/anomalies) into exception table
    neg_mask = (df_dedup["units_sold"] < 0) | (df_dedup["revenue"] < 0)
    returns_df = df_dedup[neg_mask].drop(columns=["parsed_date"]).copy()
    returns_df["exception_type"] = "negative_units_or_revenue"
    returns_df.to_csv(quarantine_dir / "return_anomalies.csv", index=False)

    df_clean = df_dedup[~neg_mask].drop(columns=["parsed_date"]).copy()

    # Map product hierarchy & store attributes
    df_clean = df_clean.merge(
        df_products[["sku_code", "brand", "sub_category", "category", "base_unit_price"]],
        on="sku_code",
        how="left",
    )
    df_clean = df_clean.merge(
        df_stores[["store_id", "city", "region", "channel"]],
        on="store_id",
        how="left",
    )
    df_clean["units_sold"] = df_clean["units_sold"].astype(int)
    df_clean["promo_flag"] = df_clean["promo_flag"].astype(int)
    df_clean["discount_pct"] = df_clean["discount_pct"].astype(float)
    df_clean["revenue"] = df_clean["revenue"].astype(float)

    clean_rows = int(len(df_clean))
    quarantined_rows = int(len(quarantined_df))
    returns_rows = int(len(returns_df))

    accounted_rows = clean_rows + returns_rows + quarantined_rows + duplicates_dropped
    row_balance_diff = int(raw_rows - accounted_rows)

    clean_revenue_sum = float(np.nansum(df_clean["revenue"].to_numpy(dtype=float)))
    returns_revenue_sum = float(np.nansum(returns_df["revenue"].to_numpy(dtype=float)))
    quarantined_revenue_sum = float(np.nansum(quarantined_df["revenue"].to_numpy(dtype=float)))
    duplicates_revenue_sum = float(np.nansum(dropped_dups_df["revenue"].to_numpy(dtype=float)))

    expected_clean_revenue = (
        raw_revenue_sum
        - returns_revenue_sum
        - quarantined_revenue_sum
        - duplicates_revenue_sum
    )
    revenue_variance_pct = (
        0.0
        if expected_clean_revenue == 0
        else float(
            abs(clean_revenue_sum - expected_clean_revenue)
            / abs(expected_clean_revenue)
            * 100.0
        )
    )

    stats = {
        "raw_rows": raw_rows,
        "loaded_clean_rows": clean_rows,
        "return_anomaly_rows": returns_rows,
        "quarantined_rows": quarantined_rows,
        "duplicates_dropped": duplicates_dropped,
        "row_balance_diff": row_balance_diff,
        "raw_revenue_sum": round(raw_revenue_sum, 2),
        "clean_loaded_revenue_sum": round(clean_revenue_sum, 2),
        "returns_revenue_sum": round(returns_revenue_sum, 2),
        "quarantined_revenue_sum": round(quarantined_revenue_sum, 2),
        "duplicates_revenue_sum": round(duplicates_revenue_sum, 2),
        "revenue_variance_pct": round(revenue_variance_pct, 6),
        "within_0_01_pct_tolerance": bool(revenue_variance_pct < 0.01),
    }
    return df_clean, stats


def process_syndicated_feed(df_synd_raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    raw_rows = int(len(df_synd_raw))
    raw_val_sum = float(np.nansum(df_synd_raw["ext_sellout_value"].to_numpy(dtype=float)))

    mapped = df_synd_raw.rename(
        columns={
            "period_week_start": "week_start_date",
            "geo_region": "region",
            "prod_category": "category",
            "ext_sellout_units": "syndicated_units",
            "ext_sellout_value": "syndicated_revenue",
        }
    ).copy()

    mapped["week_start_date"] = pd.to_datetime(
        mapped["week_start_date"], format="mixed", errors="coerce"
    ).dt.strftime("%Y-%m-%d")

    # Idempotent upsert: keep highest restatement_version per week_start_date + region + category
    mapped = mapped.sort_values(
        by=["week_start_date", "region", "category", "restatement_version"],
        ascending=[True, True, True, False],
    )
    dedup_synd = mapped.drop_duplicates(
        subset=["week_start_date", "region", "category"], keep="first"
    ).reset_index(drop=True)

    restatements_merged = int(raw_rows - len(dedup_synd))
    clean_val_sum = float(np.nansum(dedup_synd["syndicated_revenue"].to_numpy(dtype=float)))

    stats = {
        "raw_rows": raw_rows,
        "upserted_clean_rows": int(len(dedup_synd)),
        "retrospective_restatements_merged": restatements_merged,
        "raw_ext_sellout_value_sum": round(raw_val_sum, 2),
        "upserted_sellout_value_sum": round(clean_val_sum, 2),
    }
    return dedup_synd, stats


def main() -> None:
    raw_dir = Path("data/raw")
    curated_dir = Path("data/curated")
    quarantine_dir = Path("data/quarantine")
    reports_dir = Path("reports")

    curated_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    feeds = load_raw_feeds(raw_dir)
    df_pos_clean, pos_stats = process_pos_sales(
        feeds["pos"], feeds["products"], feeds["stores"], quarantine_dir
    )
    df_synd_clean, synd_stats = process_syndicated_feed(feeds["synd"])

    df_pos_clean.to_csv(curated_dir / "clean_pos_sales.csv", index=False)
    df_synd_clean.to_csv(curated_dir / "clean_syndicated_sellout.csv", index=False)

    reconciliation = {
        "pos_reconciliation": pos_stats,
        "syndicated_reconciliation": synd_stats,
    }
    report_path = reports_dir / "reconciliation_report.json"
    report_path.write_text(json.dumps(reconciliation, indent=2), encoding="utf-8")

    print("ETL completed successfully.")
    print(json.dumps(reconciliation, indent=2))


if __name__ == "__main__":
    main()