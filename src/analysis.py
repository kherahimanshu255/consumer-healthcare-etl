from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


def run_root_cause_analysis(df_pos: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    df = df_pos.copy()
    df["sale_dt"] = pd.to_datetime(df["sale_date"])
    df["week_start"] = (
        df["sale_dt"].dt.to_period("W-MON").dt.start_time.dt.strftime("%Y-%m-%d")
    )

    weekly = (
        df.groupby(["category", "region", "week_start"], as_index=False)
        .agg(
            units=("units_sold", "sum"),
            revenue=("revenue", "sum"),
            promo_txns=("promo_flag", "sum"),
            total_txns=("txn_id", "count"),
            active_stores=("store_id", "nunique"),
        )
        .sort_values(["category", "region", "week_start"])
    )
    weekly["avg_price"] = np.where(
        weekly["units"] > 0, weekly["revenue"] / weekly["units"], 0.0
    )
    weekly["promo_rate"] = np.where(
        weekly["total_txns"] > 0, weekly["promo_txns"] / weekly["total_txns"], 0.0
    )

    grp = weekly.groupby(["category", "region"])
    weekly["prev_units"] = grp["units"].shift(1)
    weekly["prev_revenue"] = grp["revenue"].shift(1)
    weekly["prev_price"] = grp["avg_price"].shift(1)
    weekly["prev_promo_rate"] = grp["promo_rate"].shift(1)
    weekly["prev_stores"] = grp["active_stores"].shift(1)

    weekly = weekly.dropna(subset=["prev_revenue"]).copy()
    weekly["wow_rev_change_pct"] = np.where(
        weekly["prev_revenue"] > 0,
        100.0 * (weekly["revenue"] - weekly["prev_revenue"]) / weekly["prev_revenue"],
        0.0,
    )

    # Filter to >15% spikes or drops
    shifts = weekly[weekly["wow_rev_change_pct"].abs() > 15.0].copy()

    # Additive variance decomposition: Volume + Price + Promo/Store interaction residual
    shifts["volume_effect"] = (shifts["units"] - shifts["prev_units"]) * shifts["prev_price"]
    shifts["price_effect"] = (shifts["avg_price"] - shifts["prev_price"]) * shifts["prev_units"]
    shifts["total_rev_delta"] = shifts["revenue"] - shifts["prev_revenue"]
    shifts["promo_dist_effect"] = (
        shifts["total_rev_delta"] - shifts["volume_effect"] - shifts["price_effect"]
    )
    shifts["promo_rate_delta"] = shifts["promo_rate"] - shifts["prev_promo_rate"]
    shifts["active_store_delta"] = shifts["active_stores"] - shifts["prev_stores"]
    shifts["shift_direction"] = np.where(
        shifts["wow_rev_change_pct"] > 0, "SPIKE_GT_15PCT", "DROP_GT_15PCT"
    )

    cols = [
        "category",
        "region",
        "week_start",
        "shift_direction",
        "wow_rev_change_pct",
        "total_rev_delta",
        "volume_effect",
        "price_effect",
        "promo_dist_effect",
        "promo_rate_delta",
        "active_store_delta",
    ]
    shifts_out = shifts[cols].round(2)
    shifts_out.to_csv(out_dir / "rca_variance_shifts.csv", index=False)
    return shifts_out


def run_pareto_analysis(df_pos: pd.DataFrame, out_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    # SKU Pareto
    sku_agg = (
        df_pos.groupby(["sku_code", "brand", "category"], as_index=False)
        .agg(total_revenue=("revenue", "sum"), total_units=("units_sold", "sum"))
        .sort_values("total_revenue", ascending=False)
        .reset_index(drop=True)
    )
    total_sku_rev = sku_agg["total_revenue"].sum()
    sku_agg["sku_rank"] = sku_agg.index + 1
    sku_agg["sku_pct_rank"] = round(100.0 * sku_agg["sku_rank"] / len(sku_agg), 2)
    sku_agg["rev_share_pct"] = round(100.0 * sku_agg["total_revenue"] / total_sku_rev, 2)
    sku_agg["cum_rev_share_pct"] = round(sku_agg["rev_share_pct"].cumsum(), 2)
    sku_agg["is_vital_few_80_20"] = sku_agg["cum_rev_share_pct"] <= 80.0
    sku_agg["total_revenue"] = sku_agg["total_revenue"].round(2)
    sku_agg.to_csv(out_dir / "pareto_sku_80_20.csv", index=False)

    # Store Pareto
    store_agg = (
        df_pos.groupby(["store_id", "city", "region", "channel"], as_index=False)
        .agg(total_revenue=("revenue", "sum"), total_units=("units_sold", "sum"))
        .sort_values("total_revenue", ascending=False)
        .reset_index(drop=True)
    )
    total_store_rev = store_agg["total_revenue"].sum()
    store_agg["store_rank"] = store_agg.index + 1
    store_agg["store_pct_rank"] = round(100.0 * store_agg["store_rank"] / len(store_agg), 2)
    store_agg["rev_share_pct"] = round(100.0 * store_agg["total_revenue"] / total_store_rev, 2)
    store_agg["cum_rev_share_pct"] = round(store_agg["rev_share_pct"].cumsum(), 2)
    store_agg["is_vital_few_80_20"] = store_agg["cum_rev_share_pct"] <= 80.0
    store_agg["total_revenue"] = store_agg["total_revenue"].round(2)
    store_agg.to_csv(out_dir / "pareto_store_80_20.csv", index=False)

    return sku_agg, store_agg


def run_zscore_benchmarking(df_pos: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    df = df_pos.copy()
    df["week_start"] = (
        pd.to_datetime(df["sale_date"])
        .dt.to_period("W-MON")
        .dt.start_time.dt.strftime("%Y-%m-%d")
    )

    weekly_cat = (
        df.groupby(["category", "week_start"], as_index=False)
        .agg(weekly_revenue=("revenue", "sum"), weekly_units=("units_sold", "sum"))
        .sort_values(["category", "week_start"])
    )

    roll_mean = (
        weekly_cat.groupby("category")["weekly_revenue"]
        .transform(lambda s: s.rolling(window=8, min_periods=3).mean())
    )
    roll_std = (
        weekly_cat.groupby("category")["weekly_revenue"]
        .transform(lambda s: s.rolling(window=8, min_periods=3).std())
    )

    weekly_cat["rolling_8wk_mean"] = roll_mean
    weekly_cat["rolling_8wk_std"] = roll_std
    weekly_cat["z_score"] = np.where(
        weekly_cat["rolling_8wk_std"] > 0,
        (weekly_cat["weekly_revenue"] - weekly_cat["rolling_8wk_mean"])
        / weekly_cat["rolling_8wk_std"],
        0.0,
    )
    weekly_cat["anomaly_flag"] = np.where(
        weekly_cat["z_score"] >= 2.0,
        "HIGH_SPIKE",
        np.where(weekly_cat["z_score"] <= -2.0, "SHARP_DROP", "NORMAL"),
    )

    out = weekly_cat.round(
        {"weekly_revenue": 2, "rolling_8wk_mean": 2, "rolling_8wk_std": 2, "z_score": 3}
    )
    out.to_csv(out_dir / "weekly_anomalies_zscore.csv", index=False)
    return out


def build_mmm_ready_table(df_pos: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    df = df_pos.copy()
    df["week_start"] = (
        pd.to_datetime(df["sale_date"])
        .dt.to_period("W-MON")
        .dt.start_time.dt.strftime("%Y-%m-%d")
    )

    mmm = (
        df.groupby(["week_start", "brand", "category", "region"], as_index=False)
        .agg(
            units_sold=("units_sold", "sum"),
            revenue=("revenue", "sum"),
            promo_txns=("promo_flag", "sum"),
            txn_count=("txn_id", "count"),
            avg_discount_pct=("discount_pct", "mean"),
        )
        .sort_values(["week_start", "brand", "region"])
    )
    mmm["avg_price"] = np.where(
        mmm["units_sold"] > 0, mmm["revenue"] / mmm["units_sold"], 0.0
    )
    mmm["promo_share"] = np.where(
        mmm["txn_count"] > 0, mmm["promo_txns"] / mmm["txn_count"], 0.0
    )

    out = mmm[
        [
            "week_start",
            "brand",
            "category",
            "region",
            "units_sold",
            "revenue",
            "avg_price",
            "promo_share",
            "avg_discount_pct",
            "txn_count",
        ]
    ].round({"revenue": 2, "avg_price": 2, "promo_share": 4, "avg_discount_pct": 2})
    out.to_csv(out_dir / "mmm_weekly_brand_region.csv", index=False)
    return out


def main() -> None:
    curated_path = Path("data/curated/clean_pos_sales.csv")
    out_dir = Path("reports")
    out_dir.mkdir(parents=True, exist_ok=True)

    df_pos = pd.read_csv(curated_path)
    shifts = run_root_cause_analysis(df_pos, out_dir)
    sku_pareto, store_pareto = run_pareto_analysis(df_pos, out_dir)
    anomalies = run_zscore_benchmarking(df_pos, out_dir)
    mmm_df = build_mmm_ready_table(df_pos, out_dir)

    print("Session 4 analytics completed:")
    print(f"  - RCA >15% shifts flagged: {len(shifts)}")
    print(
        f"  - Vital SKUs (<=80% cum rev): {int(sku_pareto['is_vital_few_80_20'].sum())} / {len(sku_pareto)}"
    )
    print(
        f"  - Vital Stores (<=80% cum rev): {int(store_pareto['is_vital_few_80_20'].sum())} / {len(store_pareto)}"
    )
    print(
        f"  - Z-score anomalies (|z| >= 2.0): {int((anomalies['anomaly_flag'] != 'NORMAL').sum())}"
    )
    print(f"  - MMM-ready weekly brand/region rows: {len(mmm_df)}")


if __name__ == "__main__":
    main()