-- =====================================================================
--  SALES DATA WAREHOUSE  (SQLite, star schema)
--  Layer 1: dimensions + fact      Layer 2: ops tables (chat, tickets)
--  Layer 3: analytical views (what Power BI / the AI reads)
-- =====================================================================

-- ---------- Layer 1: star schema -------------------------------------
CREATE TABLE IF NOT EXISTS dim_date (
    date_key    INTEGER PRIMARY KEY,                 -- 20250131
    full_date   TEXT    NOT NULL UNIQUE,             -- 2025-01-31
    year        INTEGER NOT NULL,
    quarter     INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month       INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name  TEXT    NOT NULL,
    week        INTEGER NOT NULL,
    day_of_week TEXT    NOT NULL,
    is_weekend  INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_region (
    region_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    region_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS fact_sales (
    sale_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key   INTEGER NOT NULL REFERENCES dim_date(date_key),
    product_id INTEGER NOT NULL REFERENCES dim_product(product_id),
    region_id  INTEGER NOT NULL REFERENCES dim_region(region_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL    NOT NULL CHECK (unit_price >= 0),
    revenue    REAL    NOT NULL CHECK (revenue >= 0)
);

CREATE INDEX IF NOT EXISTS ix_fact_date    ON fact_sales(date_key);
CREATE INDEX IF NOT EXISTS ix_fact_product ON fact_sales(product_id);
CREATE INDEX IF NOT EXISTS ix_fact_region  ON fact_sales(region_id);
CREATE INDEX IF NOT EXISTS ix_fact_prod_reg_date
    ON fact_sales(product_id, region_id, date_key);

-- ---------- ETL audit -------------------------------------------------
CREATE TABLE IF NOT EXISTS etl_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT NOT NULL,
    run_ts        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    step          TEXT NOT NULL,
    detail        TEXT NOT NULL,
    rows_affected INTEGER
);

CREATE TABLE IF NOT EXISTS etl_rejects (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id     TEXT NOT NULL,
    reason     TEXT NOT NULL,
    raw_record TEXT NOT NULL
);

-- ---------- Layer 2: operations --------------------------------------
CREATE TABLE IF NOT EXISTS chat_logs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    session_id    TEXT,
    question      TEXT NOT NULL,
    route         TEXT NOT NULL CHECK (route IN
                    ('local_pandas','text_to_sql','business_analysis','none')),
    generated_sql TEXT,
    answer        TEXT,
    status        TEXT NOT NULL CHECK (status IN ('resolved','failed','escalated')),
    latency_ms    INTEGER,
    error         TEXT
);
CREATE INDEX IF NOT EXISTS ix_chat_ts     ON chat_logs(ts);
CREATE INDEX IF NOT EXISTS ix_chat_status ON chat_logs(status);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    title            TEXT NOT NULL,
    description      TEXT,
    severity         TEXT NOT NULL DEFAULT 'medium'
                       CHECK (severity IN ('low','medium','high')),
    category         TEXT NOT NULL DEFAULT 'data'
                       CHECK (category IN ('sales','data_quality','data','ai')),
    source           TEXT NOT NULL CHECK (source IN ('auto_alert','chat_handoff')),
    status           TEXT NOT NULL DEFAULT 'open'
                       CHECK (status IN ('open','in_progress','closed')),
    related_question TEXT
);
CREATE INDEX IF NOT EXISTS ix_ticket_status ON tickets(status);

CREATE TABLE IF NOT EXISTS llm_cache (          -- saves API quota
    prompt_hash TEXT PRIMARY KEY,
    response    TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------- Layer 3: analytical views ---------------------------------
DROP VIEW IF EXISTS vw_sales_flat;
CREATE VIEW vw_sales_flat AS
SELECT f.sale_id,
       d.full_date   AS sale_date,
       d.year, d.quarter, d.month, d.month_name, d.day_of_week, d.is_weekend,
       p.product_name AS product,
       r.region_name  AS region,
       f.quantity, f.unit_price, f.revenue
FROM fact_sales f
JOIN dim_date    d ON d.date_key   = f.date_key
JOIN dim_product p ON p.product_id = f.product_id
JOIN dim_region  r ON r.region_id  = f.region_id;

DROP VIEW IF EXISTS vw_monthly_kpi;
CREATE VIEW vw_monthly_kpi AS
WITH m AS (
    SELECT d.year, d.month,
           printf('%04d-%02d', d.year, d.month) AS year_month,
           SUM(f.revenue)  AS revenue,
           SUM(f.quantity) AS units,
           COUNT(*)        AS orders
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.date_key
    GROUP BY d.year, d.month
)
SELECT year_month, year, month,
       ROUND(revenue, 2) AS revenue, units, orders,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY year, month))
             / NULLIF(LAG(revenue) OVER (ORDER BY year, month), 0), 2) AS mom_growth_pct,
       ROUND(SUM(revenue) OVER (ORDER BY year, month), 2)              AS running_total,
       ROUND(AVG(revenue) OVER (ORDER BY year, month
                                ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m
FROM m;

DROP VIEW IF EXISTS vw_product_performance;
CREATE VIEW vw_product_performance AS
SELECT p.product_name AS product,
       ROUND(SUM(f.revenue), 2)                    AS revenue,
       SUM(f.quantity)                             AS units,
       COUNT(*)                                    AS orders,
       ROUND(SUM(f.revenue) / SUM(f.quantity), 2)  AS avg_unit_price,
       ROUND(100.0 * SUM(f.revenue) / SUM(SUM(f.revenue)) OVER (), 2) AS revenue_share_pct,
       RANK() OVER (ORDER BY SUM(f.revenue) DESC)  AS revenue_rank,
       ROUND(100.0 * SUM(SUM(f.revenue)) OVER (ORDER BY SUM(f.revenue) DESC
                          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / SUM(SUM(f.revenue)) OVER (), 2)     AS cumulative_share_pct
FROM fact_sales f
JOIN dim_product p ON p.product_id = f.product_id
GROUP BY p.product_id, p.product_name;

DROP VIEW IF EXISTS vw_region_performance;
CREATE VIEW vw_region_performance AS
SELECT r.region_name AS region,
       ROUND(SUM(f.revenue), 2)                   AS revenue,
       SUM(f.quantity)                            AS units,
       COUNT(*)                                   AS orders,
       ROUND(SUM(f.revenue) / COUNT(*), 2)        AS avg_order_value,
       ROUND(100.0 * SUM(f.revenue) / SUM(SUM(f.revenue)) OVER (), 2) AS revenue_share_pct,
       RANK() OVER (ORDER BY SUM(f.revenue) DESC) AS revenue_rank
FROM fact_sales f
JOIN dim_region r ON r.region_id = f.region_id
GROUP BY r.region_id, r.region_name;

DROP VIEW IF EXISTS vw_chat_analytics;
CREATE VIEW vw_chat_analytics AS
SELECT date(ts) AS day,
       COUNT(*)                                        AS questions,
       SUM(status = 'resolved')                        AS resolved,
       SUM(status = 'failed')                          AS failed,
       SUM(status = 'escalated')                       AS escalated,
       ROUND(100.0 * SUM(status = 'resolved') / COUNT(*), 1) AS resolution_rate_pct,
       ROUND(AVG(latency_ms), 0)                       AS avg_latency_ms
FROM chat_logs
GROUP BY date(ts);

DROP VIEW IF EXISTS vw_top_questions;
CREATE VIEW vw_top_questions AS
SELECT lower(trim(question))        AS question,
       COUNT(*)                     AS times_asked,
       SUM(status <> 'resolved')    AS times_unresolved,
       MAX(ts)                      AS last_asked
FROM chat_logs
GROUP BY lower(trim(question))
ORDER BY times_asked DESC;

DROP VIEW IF EXISTS vw_open_tickets;
CREATE VIEW vw_open_tickets AS
SELECT ticket_id, created_at, severity, category, source, title, status
FROM tickets
WHERE status <> 'closed'
ORDER BY CASE severity WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
         created_at DESC;
