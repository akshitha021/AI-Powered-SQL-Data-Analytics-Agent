"""KPI query library: CTEs, window functions, ranking, Pareto, anomaly detection."""
from .safe_sql import run_select

KPI_QUERIES = {
    "overview": """
        SELECT ROUND(SUM(revenue), 2)  AS total_revenue,
               SUM(quantity)           AS total_quantity,
               ROUND(AVG(revenue), 2)  AS avg_transaction,
               COUNT(*)                AS transactions
        FROM fact_sales
    """,
    "product_performance": "SELECT * FROM vw_product_performance ORDER BY revenue_rank",
    "region_performance":  "SELECT * FROM vw_region_performance ORDER BY revenue_rank",
    "monthly_trend":       "SELECT * FROM vw_monthly_kpi ORDER BY year, month",

    # Best product inside every region (ROW_NUMBER over a partition)
    "top_product_per_region": """
        WITH x AS (
            SELECT r.region_name AS region, p.product_name AS product,
                   SUM(f.revenue) AS revenue,
                   ROW_NUMBER() OVER (PARTITION BY r.region_name
                                      ORDER BY SUM(f.revenue) DESC) AS rn
            FROM fact_sales f
            JOIN dim_region  r ON r.region_id  = f.region_id
            JOIN dim_product p ON p.product_id = f.product_id
            GROUP BY r.region_name, p.product_name
        )
        SELECT region, product, ROUND(revenue, 2) AS revenue
        FROM x WHERE rn = 1 ORDER BY revenue DESC
    """,

    # ABC / Pareto: which products make the first 80% of revenue?
    "pareto_products": """
        SELECT product, revenue, revenue_share_pct, cumulative_share_pct,
               CASE WHEN cumulative_share_pct - revenue_share_pct < 80
                    THEN 'core (top 80%)' ELSE 'long tail' END AS segment
        FROM vw_product_performance ORDER BY revenue_rank
    """,

    "weekday_pattern": """
        SELECT d.day_of_week AS weekday, ROUND(SUM(f.revenue), 2) AS revenue,
               COUNT(*) AS orders
        FROM fact_sales f JOIN dim_date d ON d.date_key = f.date_key
        GROUP BY d.day_of_week ORDER BY revenue DESC
    """,

    # Region revenue fell more than 20% vs previous month, in the latest month only
    "region_mom_drops": """
        WITH m AS (
            SELECT r.region_name AS region, d.year, d.month, SUM(f.revenue) AS revenue
            FROM fact_sales f
            JOIN dim_region r ON r.region_id = f.region_id
            JOIN dim_date   d ON d.date_key  = f.date_key
            GROUP BY r.region_name, d.year, d.month
        ), x AS (
            SELECT region, year, month, revenue,
                   LAG(revenue) OVER (PARTITION BY region ORDER BY year, month) AS prev
            FROM m
        )
        SELECT region, printf('%04d-%02d', year, month) AS year_month,
               ROUND(revenue, 2) AS revenue, ROUND(prev, 2) AS prev_revenue,
               ROUND(100.0 * (revenue - prev) / prev, 1) AS change_pct
        FROM x
        WHERE prev > 0 AND (revenue - prev) / prev < -0.20
          AND year * 100 + month = (SELECT MAX(d.year * 100 + d.month)
                                    FROM fact_sales f JOIN dim_date d ON d.date_key = f.date_key)
        ORDER BY change_pct
    """,
}


def run_kpi(name, db_path=None):
    res = run_select(KPI_QUERIES[name], db_path=db_path, max_rows=1000)
    if not res["success"]:
        raise RuntimeError(f"KPI '{name}' failed: {res['message']}")
    return res["rows"]


def generate_sql_summary(db_path=None):
    """Same keys as data_tools.generate_business_summary, plus richer SQL-only insights."""
    ov = run_kpi("overview", db_path)[0]
    prod = run_kpi("product_performance", db_path)
    reg = run_kpi("region_performance", db_path)
    s = {
        "rows": ov["transactions"],
        "total_revenue": ov["total_revenue"],
        "average_revenue": ov["avg_transaction"],
        "total_quantity": ov["total_quantity"],
        "missing_values": 0,  # the warehouse only holds validated rows
    }
    if prod:
        s["revenue_by_product"] = {r["product"]: r["revenue"] for r in prod}
        s.update(top_product=prod[0]["product"], top_product_revenue=prod[0]["revenue"],
                 lowest_product=prod[-1]["product"], lowest_product_revenue=prod[-1]["revenue"],
                 top_product_revenue_percentage=prod[0]["revenue_share_pct"])
    if reg:
        s["revenue_by_region"] = {r["region"]: r["revenue"] for r in reg}
        s.update(top_region=reg[0]["region"], top_region_revenue=reg[0]["revenue"],
                 lowest_region=reg[-1]["region"], lowest_region_revenue=reg[-1]["revenue"])
    s["monthly_trend_last_6"] = run_kpi("monthly_trend", db_path)[-6:]
    s["top_product_per_region"] = run_kpi("top_product_per_region", db_path)
    s["pareto_segments"] = run_kpi("pareto_products", db_path)
    s["regions_with_sharp_drop"] = run_kpi("region_mom_drops", db_path)
    return s
