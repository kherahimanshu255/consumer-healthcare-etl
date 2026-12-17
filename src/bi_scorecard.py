from __future__ import annotations

import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def build_scorecard_metrics(curated_dir: Path, reports_dir: Path) -> dict:
    recon_path = reports_dir / "reconciliation_report.json"
    recon = json.loads(recon_path.read_text(encoding="utf-8"))
    pos_rec = recon["pos_reconciliation"]
    synd_rec = recon["syndicated_reconciliation"]

    df_pos = pd.read_csv(curated_dir / "clean_pos_sales.csv")
    df_synd = pd.read_csv(curated_dir / "clean_syndicated_sellout.csv")

    df_pos["sale_dt"] = pd.to_datetime(df_pos["sale_date"])
    df_pos["year"] = df_pos["sale_dt"].dt.year

    total_revenue = float(df_pos["revenue"].sum())
    rev_2024 = float(df_pos.loc[df_pos["year"] == 2024, "revenue"].sum())
    rev_2025 = float(df_pos.loc[df_pos["year"] == 2025, "revenue"].sum())
    yoy_growth_pct = (
        round(100.0 * (rev_2025 - rev_2024) / rev_2024, 2) if rev_2024 > 0 else 0.0
    )

    raw_rows = max(int(pos_rec["raw_rows"]), 1)
    dq_pass_rate_pct = round(100.0 * int(pos_rec["loaded_clean_rows"]) / raw_rows, 2)

    synd_total = float(df_synd["syndicated_revenue"].sum())
    pos_vs_synd_var_pct = (
        round(100.0 * (synd_total - total_revenue) / total_revenue, 2)
        if total_revenue > 0
        else 0.0
    )

    scorecard = {
        "executive_kpis": {
            "total_pos_sellout_revenue": round(total_revenue, 2),
            "yoy_revenue_growth_2025_vs_2024_pct": yoy_growth_pct,
            "data_quality_pass_rate_pct": dq_pass_rate_pct,
            "syndicated_vs_pos_variance_pct": pos_vs_synd_var_pct,
            "reconciliation_variance_pct": pos_rec["revenue_variance_pct"],
            "upserted_syndicated_revenue": round(synd_total, 2),
            "syndicated_restatements_merged": synd_rec[
                "retrospective_restatements_merged"
            ],
        }
    }
    (reports_dir / "bi_validation_scorecard.json").write_text(
        json.dumps(scorecard, indent=2), encoding="utf-8"
    )
    return scorecard


def render_scorecard_preview(
    curated_dir: Path, reports_dir: Path, scorecard: dict
) -> Path:
    df_pos = pd.read_csv(curated_dir / "clean_pos_sales.csv")
    df_pos["week_start"] = (
        pd.to_datetime(df_pos["sale_date"])
        .dt.to_period("W-MON")
        .dt.start_time.dt.strftime("%Y-%m-%d")
    )

    sku_pareto = (
        df_pos.groupby("sku_code", as_index=False)["revenue"]
        .sum()
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    sku_pareto["cum_pct"] = (
        100.0 * sku_pareto["revenue"].cumsum() / sku_pareto["revenue"].sum()
    )

    weekly_rev = (
        df_pos.groupby("week_start", as_index=False)["revenue"]
        .sum()
        .sort_values("week_start")
    )
    weekly_rev["roll_4wk"] = weekly_rev["revenue"].rolling(4, min_periods=1).mean()

    kpis = scorecard["executive_kpis"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle(
        f"BI Validation Scorecard | Rev: {kpis['total_pos_sellout_revenue']:,.0f} | "
        f"YoY: {kpis['yoy_revenue_growth_2025_vs_2024_pct']}% | "
        f"DQ Pass: {kpis['data_quality_pass_rate_pct']}% | "
        f"Syn vs POS: {kpis['syndicated_vs_pos_variance_pct']}%",
        fontsize=10,
        fontweight="bold",
    )

    x_idx = np.arange(len(sku_pareto))
    axes[0].bar(x_idx, sku_pareto["revenue"] / 1e6, color="#2563EB", label="Revenue (M)")
    ax0_twin = axes[0].twinx()
    ax0_twin.plot(x_idx, sku_pareto["cum_pct"], color="#DC2626", marker="o", label="Cum %")
    ax0_twin.axhline(80.0, color="#6B7280", linestyle="--", linewidth=1)
    axes[0].set_xticks(x_idx)
    axes[0].set_xticklabels(
        sku_pareto["sku_code"], rotation=45, ha="right", fontsize=8
    )
    axes[0].set_ylabel("Revenue (Millions)")
    ax0_twin.set_ylabel("Cumulative Share (%)")
    axes[0].set_title("SKU Pareto (80/20)")

    axes[1].plot(
        range(len(weekly_rev)),
        weekly_rev["revenue"] / 1e6,
        color="#93C5FD",
        linewidth=1.5,
        label="Weekly Revenue (M)",
    )
    axes[1].plot(
        range(len(weekly_rev)),
        weekly_rev["roll_4wk"] / 1e6,
        color="#1D4ED8",
        linewidth=2.2,
        label="4-Wk Rolling Avg (M)",
    )
    axes[1].set_xlabel("Week Index (2024-2025)")
    axes[1].set_ylabel("Revenue (Millions)")
    axes[1].set_title("Weekly Sell-Out & 4-Week Rolling Average")
    axes[1].legend(loc="upper left", fontsize=8)

    plt.tight_layout()
    chart_path = reports_dir / "bi_validation_scorecard.png"
    plt.savefig(chart_path, dpi=150)
    plt.close(fig)
    return chart_path


def main() -> None:
    curated_dir = Path("data/curated")
    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)

    scorecard = build_scorecard_metrics(curated_dir, reports_dir)
    chart_path = render_scorecard_preview(curated_dir, reports_dir, scorecard)

    print("Session 5 BI scorecard generated:")
    print(json.dumps(scorecard, indent=2))
    print(f"Saved scorecard chart to {chart_path}")


if __name__ == "__main__":
    main()