-- 1. Joins across fact_pos_sales, dim_product, and dim_store
SELECT
    p.category,
    p.brand,
    s.region,
    s.channel,
    COUNT(f.txn_id) AS txn_count,
    SUM(f.units_sold) AS total_units,
    ROUND(SUM(f.revenue), 2) AS total_revenue,
    ROUND(AVG(CASE WHEN f.units_sold > 0 THEN f.revenue / f.units_sold END), 2) AS avg_realized_price
FROM fact_pos_sales f
JOIN dim_product p ON f.sku_code = p.sku_code
JOIN dim_store s   ON f.store_id = s.store_id
GROUP BY p.category, p.brand, s.region, s.channel
ORDER BY total_revenue DESC;

-- 2. Window functions (LAG, RANK, 4-week rolling average) for WoW growth & spike detection
WITH weekly_cat AS (
    SELECT
        p.category,
        d.week_start_date,
        SUM(f.revenue) AS weekly_revenue,
        SUM(f.units_sold) AS weekly_units
    FROM fact_pos_sales f
    JOIN dim_product p ON f.sku_code = p.sku_code
    JOIN dim_date d    ON f.sale_date = d.date_key
    GROUP BY p.category, d.week_start_date
)
SELECT
    category,
    week_start_date,
    ROUND(weekly_revenue, 2) AS weekly_revenue,
    ROUND(LAG(weekly_revenue) OVER (PARTITION BY category ORDER BY week_start_date), 2) AS prev_week_revenue,
    ROUND(
        100.0 * (weekly_revenue - LAG(weekly_revenue) OVER (PARTITION BY category ORDER BY week_start_date))
        / NULLIF(LAG(weekly_revenue) OVER (PARTITION BY category ORDER BY week_start_date), 0),
        2
    ) AS wow_growth_pct,
    ROUND(
        AVG(weekly_revenue) OVER (
            PARTITION BY category
            ORDER BY week_start_date
            ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS rolling_4wk_avg_revenue,
    RANK() OVER (PARTITION BY category ORDER BY weekly_revenue DESC) AS revenue_spike_rank
FROM weekly_cat
ORDER BY category, week_start_date;

-- 3. Internal POS sell-out vs. external syndicated feed reconciliation by category
WITH pos_weekly_cat AS (
    SELECT
        d.week_start_date,
        s.region,
        p.category,
        SUM(f.units_sold) AS pos_units,
        SUM(f.revenue) AS pos_revenue
    FROM fact_pos_sales f
    JOIN dim_product p ON f.sku_code = p.sku_code
    JOIN dim_store s   ON f.store_id = s.store_id
    JOIN dim_date d    ON f.sale_date = d.date_key
    GROUP BY d.week_start_date, s.region, p.category
)
SELECT
    COALESCE(pos.category, syn.category) AS category,
    ROUND(SUM(COALESCE(pos.pos_revenue, 0)), 2) AS internal_pos_revenue,
    ROUND(SUM(COALESCE(syn.syndicated_revenue, 0)), 2) AS external_syndicated_revenue,
    ROUND(SUM(COALESCE(syn.syndicated_revenue, 0) - COALESCE(pos.pos_revenue, 0)), 2) AS abs_variance_inr,
    ROUND(
        100.0 * SUM(COALESCE(syn.syndicated_revenue, 0) - COALESCE(pos.pos_revenue, 0))
        / NULLIF(SUM(COALESCE(pos.pos_revenue, 0)), 0),
        2
    ) AS syndicated_vs_pos_variance_pct
FROM pos_weekly_cat pos
FULL OUTER JOIN fact_syndicated_sellout syn
    ON pos.week_start_date = syn.week_start_date
   AND pos.region = syn.region
   AND pos.category = syn.category
GROUP BY COALESCE(pos.category, syn.category)
ORDER BY category;