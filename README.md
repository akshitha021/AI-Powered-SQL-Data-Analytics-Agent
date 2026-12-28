# SQL Data Warehouse + Text-to-SQL layer (add-on for Data Analyst AI Agent)

## What was added
```
CSV/Excel ──ETL──► star schema (SQLite) ──► SQL views ──► Streamlit dashboards
 (dirty)    clean,     fact_sales               │            Power BI (CSV export)
            validate,  dim_date/product/region  ▼
            reconcile                      Text-to-SQL agent ──► chat_logs ──► analytics
                                                │  can't answer?
                                                └──► ticket (human hand-off)
```

| Piece | File | What it proves |
|---|---|---|
| Star schema, constraints, indexes, 7 views | `schema.sql` | data modelling, DDL |
| ETL with audit log, rejects, reconciliation | `warehouse.py` | data engineering mindset |
| Window functions, CTEs, Pareto, anomaly rule | `kpi.py`, views | advanced SQL |
| 4-layer SQL guard (text, read-only file, SQLite authorizer, time-out/row cap) | `safe_sql.py` | AI safety |
| Text-to-SQL, self-correction, hand-off | `text_to_sql.py` | GenAI engineering |
| Provider-agnostic LLM + SQL answer cache | `llm_client.py` | cost/quota control |
| Chat logs, tickets, auto-alerts | `ops.py` | process automation |
| Power BI export (14 CSVs) + step-by-step guide | `bi_export.py`, `POWERBI_GUIDE.md` | BI integration |
| Weekly revenue forecast: 4 models, walk-forward backtest, baseline comparison, saved to SQL | `forecast.py` | applied ML with honest evaluation |
| 25 automated tests incl. data-leakage tests | `tests/` | engineering discipline |

## Setup
```
pip install pandas numpy python-dotenv streamlit pytest openai
python create_dirty_dataset.py            # your existing script
python -m sql_layer build data/dirty_sales.csv
python -m sql_layer alerts
python -m sql_layer seed-demo             # SYNTHETIC chat history for the dashboard demo
streamlit run app_patched.py              # or paste the changes into your app.py
python -m pytest -q
```
`.env` (optional, for the AI parts): `LLM_API_KEY=...` (Groq, OpenAI-compatible) or `GEMINI_API_KEY=...`.
Everything except Text-to-SQL and the business-analysis route works with no key.

## Power BI (5 minutes)
1. `python -m sql_layer export` creates `bi_export/*.csv`.
2. Power BI Desktop → Get Data → Text/CSV → load all files.
3. Pages: **Sales** (`vw_sales_flat`, `vw_monthly_kpi`), **Products/Regions** (`vw_*_performance`),
   **Chatbot health** (`chat_logs`, `vw_chat_analytics`, `vw_top_questions`, `tickets`):
   resolution rate card, escalation rate, top questions, unresolved questions, tickets by severity.
4. `seed-demo` rows are synthetic; run `clear_demo()` (in `demo_seed.py`) before showing real data,
   and say so in interviews.

## Interview talking points
- "I modelled the data as a star schema with constraints, indexes and a full date dimension."
- "ETL logs every cleaning decision, quarantines bad rows and reconciles totals to the cent."
- "AI-written SQL is untrusted input. It passes four independent guards; the key one is SQLite's authorizer
  which allows only reads on a whitelist of tables."
- "If the SQL fails, the model sees its own error and retries once. If it still fails, the question is
  escalated and a de-duplicated ticket is opened."
- "Every question is logged, so I measure resolution rate and fix the most common failures."

## Resume bullets
- Built a SQLite star-schema warehouse with a validated ETL (dedupe, rule-based imputation, quarantine,
  reconciliation) and window-function KPI views (MoM growth, running totals, Pareto, ranking).
- Implemented a guarded Text-to-SQL agent with read-only execution, SQLite authorizer whitelist,
  self-correction and human hand-off ticketing; 25 automated tests including injection attempts.
- Logged all chats to SQL and delivered a Power BI dashboard (resolution rate, top/unresolved questions).

## Honest limits
- SQLite is single-file and not for many concurrent writers. The SQL is standard, so porting to
  PostgreSQL/MySQL is mostly connection code plus `printf`/`strftime` date functions.
- The latest month in the data may be partial, so the "revenue drop" alert can fire on incomplete months.

## ML forecasting (added in V3)
`python -m sql_layer forecast` aggregates weekly revenue in SQL, then compares naive, 4-week moving average,
Ridge regression and Random Forest. Each of the last 8 weeks is predicted using ONLY earlier weeks
(walk-forward), and every model is scored against the naive baseline. Results go to `forecast_results` and
`forecast_metrics` for Power BI.

Interview answers:
- Why a baseline? A model is only useful if it beats "next week = this week".
- Why walk-forward and not a random split? Time series: a random split lets the model peek at the future.
- Caveat: only ~50 weeks and synthetic, noisy data. 8 test weeks is a small sample, so a gap between models
  is indicative, not proof. On random data, anything that averages beats last-week naive.

# AI-Powered-SQL-Data-Analytics-Agent
Built an AI-powered SQL analytics agent using Python, SQL, LangChain and LLM APIs to convert natural-language business questions into SQL queries, retrieve database insights, and generate actionable analytical responses through an interactive interface.
e534c2109eecb8b173fccffde3ed009b206366c4
