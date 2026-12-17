# Tableau to Power BI (DAX) Translation Matrix

This guide documents how core Consumer Healthcare sell-out and validation metrics translate from Tableau calculations to Power BI DAX measures.

## Star Schema Assumptions
- Fact Table: `fact_pos_sales` (`revenue`, `units_sold`, `sale_date`, `sku_code`, `store_id`)
- Dimensions: `dim_date` (`Date`, `Week`), `dim_product` (`Category`, `SKU`, `Brand`), `dim_store` (`Region`, `Channel`)
- Base Measure: `Total Revenue = SUM(fact_pos_sales[revenue])`

---

## 1. Year-over-Year (YoY) Sales Growth
- Tableau Formula: `(SUM([Revenue]) - LOOKUP(SUM([Revenue]), -52)) / LOOKUP(SUM([Revenue]), -52)`
- Power BI DAX Measure:
    YoY Sales Growth % =
    VAR CurrentRev = [Total Revenue]
    VAR PriorYearRev = CALCULATE([Total Revenue], SAMEPERIODLASTYEAR(dim_date[Date]))
    RETURN
        DIVIDE(CurrentRev - PriorYearRev, PriorYearRev)

---

## 2. Category / SKU Share of Total (80/20 Pareto)
- Tableau Formula: `{FIXED [Category] : SUM([Revenue])} / {SUM([Revenue])}`
- Power BI DAX Measure:
    SKU Revenue Share % =
    DIVIDE(
        [Total Revenue],
        CALCULATE([Total Revenue], ALL(dim_product[SKU]))
    )

---

## 3. 4-Week Rolling Average
- Tableau Formula: `WINDOW_AVG(SUM([Revenue]), -3, 0)`
- Power BI DAX Measure:
    4-Week Rolling Avg Revenue =
    CALCULATE(
        AVERAGEX(VALUES(dim_date[Week]), [Total Revenue]),
        DATESINPERIOD(dim_date[Date], MAX(dim_date[Date]), -28, DAY)
    )