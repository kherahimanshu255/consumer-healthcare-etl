from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd


def build_master_tables(rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    products_data = [
        ("SKU_PR_001", "ReliefEase", "Analgesics", "Pain Relief", 120.0),
        ("SKU_PR_002", "ReliefEase", "Topical Pain", "Pain Relief", 185.0),
        ("SKU_PR_003", "BodyMend", "Muscle & Joint", "Pain Relief", 240.0),
        ("SKU_VT_001", "VitaCore", "Daily Multivitamins", "Vitamins", 350.0),
        ("SKU_VT_002", "VitaCore", "Immunity & C", "Vitamins", 280.0),
        ("SKU_VT_003", "SunShield", "Vitamin D & Bone", "Vitamins", 310.0),
        ("SKU_CF_001", "ClearBreath", "Decongestants", "Cold & Flu", 150.0),
        ("SKU_CF_002", "ClearBreath", "Cough Syrups", "Cold & Flu", 175.0),
        ("SKU_CF_003", "ThroatCalm", "Throat Lozenges", "Cold & Flu", 95.0),
        ("SKU_DG_001", "GutBalance", "Probiotics", "Digestive Health", 420.0),
        ("SKU_DG_002", "GutBalance", "Antacids", "Digestive Health", 110.0),
        ("SKU_SK_001", "DermaGuard", "Antiseptics", "Skin & Wound Care", 140.0),
    ]
    df_products = pd.DataFrame(
        products_data,
        columns=["sku_code", "brand", "sub_category", "category", "base_unit_price"],
    )

    regions_cities = [
        ("North", ["New Delhi", "Gurugram", "Noida", "Chandigarh"]),
        ("West", ["Mumbai", "Pune", "Ahmedabad"]),
        ("South", ["Bengaluru", "Hyderabad", "Chennai"]),
        ("East", ["Kolkata", "Bhubaneswar"]),
    ]
    channels = ["Modern Trade", "Pharmacy", "General Trade"]
    channel_weights = [0.35, 0.40, 0.25]

    store_rows = []
    store_counter = 1
    for region, cities in regions_cities:
        for _ in range(15):  # 60 stores total across 4 regions
            city = str(rng.choice(cities))
            channel = str(rng.choice(channels, p=channel_weights))
            store_rows.append(
                {
                    "store_id": f"STR_{store_counter:03d}",
                    "store_name": f"{city[:3].upper()}_{channel[:2].upper()}_{store_counter:03d}",
                    "city": city,
                    "region": region,
                    "channel": channel,
                }
            )
            store_counter += 1

    df_stores = pd.DataFrame(store_rows)
    return df_products, df_stores


def generate_pos_sales(
    rng: np.random.Generator,
    df_products: pd.DataFrame,
    df_stores: pd.DataFrame,
    n_rows: int = 110_000,
) -> pd.DataFrame:
    start_date = pd.Timestamp("2024-01-01")
    days_span = 730
    day_offsets = rng.integers(0, days_span, size=n_rows)
    dates = pd.to_datetime(start_date) + pd.to_timedelta(day_offsets, unit="D")

    sku_codes = df_products["sku_code"].to_numpy()
    base_prices_map = dict(zip(df_products["sku_code"], df_products["base_unit_price"]))
    categories_map = dict(zip(df_products["sku_code"], df_products["category"]))
    store_ids = df_stores["store_id"].to_numpy()

    chosen_skus = rng.choice(sku_codes, size=n_rows)
    chosen_stores = rng.choice(store_ids, size=n_rows)

    months = dates.month.to_numpy()
    seasonal_mult = np.ones(n_rows, dtype=float)
    for i in range(n_rows):
        cat = categories_map[chosen_skus[i]]
        m = months[i]
        if cat == "Cold & Flu" and m in (11, 12, 1, 2, 7, 8):
            seasonal_mult[i] = 1.45
        elif cat == "Vitamins" and m in (10, 11, 12, 1):
            seasonal_mult[i] = 1.25

    promo_flag = rng.binomial(1, 0.22, size=n_rows)
    discount_pct = np.where(
        promo_flag == 1,
        np.round(rng.uniform(5.0, 25.0, size=n_rows), 2),
        0.0,
    )

    base_units = rng.poisson(lam=4.0, size=n_rows) + 1
    promo_lift = np.where(promo_flag == 1, 1.30, 1.0)
    units_sold = np.maximum(1, np.round(base_units * seasonal_mult * promo_lift).astype(int))

    base_prices = np.array([base_prices_map[s] for s in chosen_skus], dtype=float)
    effective_price = base_prices * (1.0 - discount_pct / 100.0)
    revenue = np.round(units_sold * effective_price, 2)

    txn_ids = [f"TXN_{i + 1:07d}" for i in range(n_rows)]

    # Mix YYYY-MM-DD, DD-MM-YYYY, and YYYY/MM/DD
    date_strings = np.empty(n_rows, dtype=object)
    fmt_choice = rng.choice([0, 1, 2], size=n_rows, p=[0.70, 0.15, 0.15])
    iso_strs = dates.strftime("%Y-%m-%d").to_numpy()
    dmy_strs = dates.strftime("%d-%m-%Y").to_numpy()
    ymd_slash_strs = dates.strftime("%Y/%m/%d").to_numpy()
    date_strings[fmt_choice == 0] = iso_strs[fmt_choice == 0]
    date_strings[fmt_choice == 1] = dmy_strs[fmt_choice == 1]
    date_strings[fmt_choice == 2] = ymd_slash_strs[fmt_choice == 2]

    df_pos = pd.DataFrame(
        {
            "txn_id": txn_ids,
            "date": date_strings,
            "store_id": chosen_stores,
            "sku_code": chosen_skus,
            "units_sold": units_sold.astype(float),
            "revenue": revenue,
            "promo_flag": promo_flag,
            "discount_pct": discount_pct,
        }
    )

    # --- Inject Intentional Data Flaws ---
    # 1. Duplicate txn_id rows
    dup_indices = rng.choice(n_rows, size=350, replace=False)
    df_dups = df_pos.iloc[dup_indices].copy()

    # 2. Null sku_code and store_id entries
    null_sku_idx = rng.choice(n_rows, size=220, replace=False)
    null_store_idx = rng.choice(n_rows, size=180, replace=False)
    df_pos.loc[null_sku_idx, "sku_code"] = None
    df_pos.loc[null_store_idx, "store_id"] = None

    # 3. Negative units_sold (returns/anomalies) & price/revenue spikes
    neg_idx = rng.choice(n_rows, size=160, replace=False)
    df_pos.loc[neg_idx, "units_sold"] = -np.abs(df_pos.loc[neg_idx, "units_sold"])
    df_pos.loc[neg_idx, "revenue"] = -np.abs(df_pos.loc[neg_idx, "revenue"])

    spike_idx = rng.choice(n_rows, size=45, replace=False)
    df_pos.loc[spike_idx, "revenue"] = np.round(df_pos.loc[spike_idx, "revenue"] * 12.0, 2)

    df_pos = pd.concat([df_pos, df_dups], ignore_index=True)
    df_pos = df_pos.sample(frac=1.0, random_state=42).reset_index(drop=True)
    return df_pos


def generate_syndicated_sellout(
    rng: np.random.Generator,
    df_pos_raw: pd.DataFrame,
    df_products: pd.DataFrame,
    df_stores: pd.DataFrame,
) -> pd.DataFrame:
    tmp = df_pos_raw.dropna(subset=["store_id", "sku_code"]).copy()
    tmp["parsed_dt"] = pd.to_datetime(tmp["date"], format="mixed", errors="coerce")
    tmp = tmp.dropna(subset=["parsed_dt"])
    tmp["week_commencing"] = (
        tmp["parsed_dt"].dt.to_period("W-MON").dt.start_time.dt.strftime("%Y-%m-%d")
    )

    tmp = tmp.merge(df_stores[["store_id", "region"]], on="store_id", how="left")
    tmp = tmp.merge(df_products[["sku_code", "category"]], on="sku_code", how="left")

    weekly = (
        tmp.groupby(["week_commencing", "region", "category"], as_index=False)
        .agg(
            syndicated_units=("units_sold", "sum"),
            syndicated_val_inr=("revenue", "sum"),
        )
    )

    coverage_factor = rng.uniform(0.92, 1.04, size=len(weekly))
    weekly["syndicated_units"] = np.round(weekly["syndicated_units"] * coverage_factor, 1)
    weekly["syndicated_val_inr"] = np.round(weekly["syndicated_val_inr"] * coverage_factor, 2)
    weekly["reporting_lag_days"] = rng.integers(3, 15, size=len(weekly))
    weekly["data_provider"] = rng.choice(["SYN_PANEL_A", "SYN_PANEL_B"], size=len(weekly))
    weekly["restatement_version"] = 1

    # Different column names from POS schema to exercise mapping in Session 2
    weekly = weekly.rename(
        columns={
            "week_commencing": "period_week_start",
            "region": "geo_region",
            "category": "prod_category",
            "syndicated_units": "ext_sellout_units",
            "syndicated_val_inr": "ext_sellout_value",
        }
    )

    # Inject retrospective restatements for earlier weeks (assigned back to ext_sellout_value)
    restatement_sample = weekly.sample(n=min(120, len(weekly)), random_state=99).copy()
    restatement_multiplier = rng.uniform(0.95, 1.08, size=len(restatement_sample))
    restatement_sample["ext_sellout_value"] = np.round(
        restatement_sample["ext_sellout_value"] * restatement_multiplier,
        2,
    )
    restatement_sample["restatement_version"] = 2

    return pd.concat([weekly, restatement_sample], ignore_index=True)


def main() -> None:
    rng = np.random.default_rng(2026)
    raw_dir = Path("data/raw")
    reports_dir = Path("reports")
    raw_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    df_products, df_stores = build_master_tables(rng)
    df_pos = generate_pos_sales(rng, df_products, df_stores, n_rows=110_000)
    df_synd = generate_syndicated_sellout(rng, df_pos, df_products, df_stores)

    df_pos.to_csv(raw_dir / "store_pos_sales.csv", index=False)
    df_synd.to_csv(raw_dir / "syndicated_sellout_feed.csv", index=False)
    df_products.to_csv(raw_dir / "product_sku_hierarchy.csv", index=False)
    df_stores.to_csv(raw_dir / "store_region_master.csv", index=False)

    baseline = {
        "store_pos_sales": {
            "rows": int(len(df_pos)),
            "raw_revenue_sum": float(np.nansum(df_pos["revenue"].to_numpy(dtype=float))),
            "raw_units_sum": float(np.nansum(df_pos["units_sold"].to_numpy(dtype=float))),
        },
        "syndicated_sellout_feed": {
            "rows": int(len(df_synd)),
            "raw_ext_sellout_value_sum": float(
                np.nansum(df_synd["ext_sellout_value"].to_numpy(dtype=float))
            ),
        },
        "product_sku_hierarchy": {"rows": int(len(df_products))},
        "store_region_master": {"rows": int(len(df_stores))},
    }

    baseline_path = reports_dir / "raw_baseline.json"
    baseline_path.write_text(json.dumps(baseline, indent=2), encoding="utf-8")

    print("Generated raw datasets successfully:")
    for name, stats in baseline.items():
        print(f"  - {name}: {stats}")
    print(f"Saved baseline truth to {baseline_path}")


if __name__ == "__main__":
    main()