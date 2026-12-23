"""
Text-to-SQL with guardrails, self-correction, logging and human hand-off.

question -> LLM writes SQL -> validate + run read-only -> (if error: LLM fixes it once)
         -> LLM explains the numbers -> everything logged
         -> can't answer? status='escalated' and a ticket is opened for a human.
"""
import json
import re
import time

from . import llm_client, ops
from .safe_sql import run_select

ALLOWED_TABLES = {
    "fact_sales", "dim_date", "dim_product", "dim_region",
    "vw_sales_flat", "vw_monthly_kpi", "vw_product_performance", "vw_region_performance",
}

SCHEMA_PROMPT = """You are a senior data analyst writing SQLite SQL.

SCHEMA
fact_sales(sale_id, date_key, product_id, region_id, quantity, unit_price, revenue)
dim_date(date_key, full_date 'YYYY-MM-DD', year, quarter, month, month_name, week, day_of_week, is_weekend)
dim_product(product_id, product_name)
dim_region(region_id, region_name)

READY-MADE VIEWS (prefer these, they are already joined)
vw_sales_flat(sale_date, year, quarter, month, month_name, day_of_week, is_weekend, product, region, quantity, unit_price, revenue)
vw_monthly_kpi(year_month, year, month, revenue, units, orders, mom_growth_pct, running_total, moving_avg_3m)
vw_product_performance(product, revenue, units, orders, avg_unit_price, revenue_share_pct, revenue_rank, cumulative_share_pct)
vw_region_performance(region, revenue, units, orders, avg_order_value, revenue_share_pct, revenue_rank)

RULES
- Output ONE SQLite SELECT statement and nothing else (no explanation, no markdown).
- Use only the tables and views above. Never modify data.
- Round money to 2 decimals. Add ORDER BY and LIMIT when the question implies a ranking.
- If the question cannot be answered from this schema, output exactly: CANNOT_ANSWER
"""


def _sql_prompt(question, bad_sql=None, error=None):
    p = f"{SCHEMA_PROMPT}\nQUESTION: {question}\n"
    if bad_sql:
        p += (f"\nYour previous SQL failed.\nSQL: {bad_sql}\nERROR: {error}\n"
              "Fix it and output only the corrected SQL.\n")
    return p + "\nSQL:"


def extract_sql(text):
    m = re.search(r"```(?:sql)?\s*(.*?)```", text or "", re.S | re.I)
    return (m.group(1) if m else (text or "")).strip()


def _explain(question, sql, rows, ask):
    prompt = ("Answer the business question in 2-3 clear sentences using ONLY these query results. "
              "Do not invent numbers.\n"
              f"Question: {question}\nSQL: {sql}\n"
              f"Results (JSON): {json.dumps(rows[:20], default=str)}")
    try:
        return ask(prompt)
    except llm_client.LLMUnavailable:
        return f"The query returned {len(rows)} row(s). See the table below."


def _handoff(question, reason, sql, session_id, t0, db_path, error=None):
    ticket_id = ops.create_ticket(
        title=f"Needs human review: {question[:70]}",
        description=f"The AI could not answer reliably. Reason: {reason}",
        source="chat_handoff", severity="medium", category="ai",
        related_question=question, db_path=db_path)
    answer = ("I couldn't answer that reliably, so I've passed it to a human analyst"
              + (f" (ticket #{ticket_id})." if ticket_id else " (a ticket is already open)."))
    ops.log_chat(question, "text_to_sql", answer, "escalated", generated_sql=sql,
                 latency_ms=int((time.perf_counter() - t0) * 1000), error=error,
                 session_id=session_id, db_path=db_path)
    return {"success": False, "status": "escalated", "answer": answer, "sql": sql,
            "rows": [], "columns": [], "ticket_id": ticket_id, "route": "text_to_sql"}


def answer_with_sql(question, session_id=None, ask=None, explain=True, db_path=None):
    ask = ask or llm_client.ask_llm
    t0 = time.perf_counter()
    sql, result = None, None

    try:
        sql = extract_sql(ask(_sql_prompt(question)))
        if sql.upper().startswith("CANNOT_ANSWER"):
            return _handoff(question, "question is outside the available data", None,
                            session_id, t0, db_path)

        result = run_select(sql, db_path, allowed_tables=ALLOWED_TABLES)
        if not result["success"]:  # self-correction: show the model its own error once
            sql = extract_sql(ask(_sql_prompt(question, sql, result["message"])))
            result = run_select(sql, db_path, allowed_tables=ALLOWED_TABLES)
    except llm_client.LLMUnavailable as e:
        msg = str(e)
        ops.log_chat(question, "text_to_sql", msg, "failed", generated_sql=sql, error=msg,
                     latency_ms=int((time.perf_counter() - t0) * 1000),
                     session_id=session_id, db_path=db_path)
        return {"success": False, "status": "failed", "answer": msg, "sql": sql,
                "rows": [], "columns": [], "ticket_id": None, "route": "text_to_sql"}

    if not result["success"]:
        return _handoff(question, f"SQL failed twice: {result['message']}", sql,
                        session_id, t0, db_path, error=result["message"])

    rows = result["rows"]
    answer = (_explain(question, result["sql"], rows, ask) if rows and explain
              else ("The query returned no rows." if not rows else f"{len(rows)} row(s) returned."))
    ops.log_chat(question, "text_to_sql", answer, "resolved", generated_sql=result["sql"],
                 latency_ms=int((time.perf_counter() - t0) * 1000),
                 session_id=session_id, db_path=db_path)
    return {"success": True, "status": "resolved", "answer": answer, "sql": result["sql"],
            "rows": rows, "columns": result["columns"], "ticket_id": None, "route": "text_to_sql"}
