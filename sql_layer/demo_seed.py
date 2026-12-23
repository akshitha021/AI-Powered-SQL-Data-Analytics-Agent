"""Creates SYNTHETIC chat history so the analytics dashboard has something to show.
All rows use session_id='demo-seed' and can be removed with clear_demo()."""
import random
from datetime import datetime, timedelta

from .db import connect, init_schema

QUESTIONS = [
    ("Which product has the highest revenue?", 0.97), ("Total revenue by region", 0.97),
    ("Show monthly revenue growth", 0.93), ("Top 3 products in the North region", 0.9),
    ("Average order value per region", 0.92), ("Revenue on weekends vs weekdays", 0.88),
    ("What is the profit margin per product?", 0.0),    # no cost data -> always fails
    ("How many customers do we have?", 0.0),            # no customer table -> fails
    ("Which quarter had the best sales?", 0.9), ("Units sold per product", 0.96),
]


def seed_demo(n=150, days=30, db_path=None):
    random.seed(7)
    conn = connect(db_path)
    init_schema(conn)
    now = datetime.now()
    rows = []
    for _ in range(n):
        q, p = random.choices(QUESTIONS, weights=[8, 7, 6, 5, 4, 3, 5, 4, 4, 5])[0]
        ok = random.random() < p
        status = "resolved" if ok else random.choice(["escalated", "escalated", "failed"])
        route = "text_to_sql"
        ts = now - timedelta(days=random.randint(0, days - 1), minutes=random.randint(0, 1439))
        rows.append((ts.strftime("%Y-%m-%d %H:%M:%S"), "demo-seed", q, route,
                     "SELECT ..." if ok else None,
                     "demo answer" if ok else "passed to a human analyst", status,
                     random.randint(700, 2600) if ok else random.randint(1500, 4200)))
    with conn:
        conn.executemany(
            "INSERT INTO chat_logs(ts, session_id, question, route, generated_sql, answer, status,"
            " latency_ms) VALUES (?,?,?,?,?,?,?,?)", rows)
    conn.close()
    return len(rows)


def clear_demo(db_path=None):
    conn = connect(db_path)
    with conn:
        conn.execute("DELETE FROM chat_logs WHERE session_id='demo-seed'")
    conn.close()
