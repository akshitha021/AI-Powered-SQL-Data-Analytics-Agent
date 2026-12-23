"""Router: factual questions -> Text-to-SQL, strategy questions -> KPI summary + AI."""
import json
import re
import time

from . import llm_client, ops
from .kpi import generate_sql_summary
from .text_to_sql import answer_with_sql

STRATEGY = re.compile(
    r"\b(why|strategy|strategic|recommend|improve|increase|grow|growth|should|suggest|plan|risk|opportunit)", re.I)


def analyze_business(question, session_id=None, ask=None, db_path=None):
    ask = ask or llm_client.ask_llm
    t0 = time.perf_counter()
    summary = json.dumps(generate_sql_summary(db_path), indent=2, default=str)
    prompt = f"""You are a professional business data analyst.
Use ONLY the dataset facts below. Do not invent numbers. If the data cannot support a
conclusion, say so. Give practical recommendations.

Question: {question}

Dataset facts (computed with SQL):
{summary}

Structure: 1. Key Finding  2. Why It Matters  3. Recommended Strategy  4. Expected Impact"""
    try:
        answer = ask(prompt)
        status, err = "resolved", None
    except llm_client.LLMUnavailable as e:
        answer, status, err = str(e), "failed", str(e)
    ops.log_chat(question, "business_analysis", answer, status, error=err,
                 latency_ms=int((time.perf_counter() - t0) * 1000),
                 session_id=session_id, db_path=db_path)
    return {"success": status == "resolved", "status": status, "answer": answer, "sql": None,
            "rows": [], "columns": [], "ticket_id": None, "route": "business_analysis"}


def ask(question, session_id=None, db_path=None):
    if STRATEGY.search(question):
        return analyze_business(question, session_id, db_path=db_path)
    return answer_with_sql(question, session_id, db_path=db_path)
