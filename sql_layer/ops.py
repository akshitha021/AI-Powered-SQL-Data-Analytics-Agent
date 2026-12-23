"""Operations layer: chat logs, tickets, automatic alerts, chat analytics."""
from .db import connect, init_schema
from .kpi import run_kpi
from .safe_sql import run_select


def _conn(db_path):
    conn = connect(db_path)
    init_schema(conn)
    return conn


# ---------- chat logs -------------------------------------------------
def log_chat(question, route, answer, status, generated_sql=None,
             latency_ms=None, error=None, session_id=None, db_path=None):
    conn = _conn(db_path)
    with conn:
        cur = conn.execute(
            "INSERT INTO chat_logs(session_id, question, route, generated_sql, answer,"
            " status, latency_ms, error) VALUES (?,?,?,?,?,?,?,?)",
            (session_id, question, route, generated_sql, answer, status, latency_ms, error))
    conn.close()
    return cur.lastrowid


# ---------- tickets ---------------------------------------------------
def create_ticket(title, description, source, severity="medium", category="data",
                  related_question=None, db_path=None):
    """Creates a ticket unless an open one with the same title already exists."""
    conn = _conn(db_path)
    dup = conn.execute("SELECT ticket_id FROM tickets WHERE title=? AND status<>'closed'",
                       (title,)).fetchone()
    if dup:
        conn.close()
        return None
    with conn:
        cur = conn.execute(
            "INSERT INTO tickets(title, description, severity, category, source, related_question)"
            " VALUES (?,?,?,?,?,?)",
            (title, description, severity, category, source, related_question))
    conn.close()
    return cur.lastrowid


def list_tickets(open_only=True, db_path=None):
    view = "vw_open_tickets" if open_only else "tickets ORDER BY created_at DESC"
    conn = _conn(db_path)
    rows = [dict(r) for r in conn.execute(f"SELECT * FROM {view}").fetchall()]
    conn.close()
    return rows


def set_ticket_status(ticket_id, status, db_path=None):
    conn = _conn(db_path)
    with conn:
        conn.execute("UPDATE tickets SET status=? WHERE ticket_id=?", (status, ticket_id))
    conn.close()


# ---------- automatic alerts (process automation) --------------------
def scan_for_alerts(db_path=None):
    """Runs business rules in SQL and opens a ticket for each new problem."""
    created = []

    for r in run_kpi("region_mom_drops", db_path):
        tid = create_ticket(
            title=f"Revenue drop in {r['region']} region ({r['year_month']})",
            description=(f"{r['region']} revenue fell {abs(r['change_pct'])}% vs the previous month "
                         f"({r['prev_revenue']:,.0f} -> {r['revenue']:,.0f})."),
            source="auto_alert", severity="high" if r["change_pct"] < -40 else "medium",
            category="sales", db_path=db_path)
        if tid:
            created.append(tid)

    for r in run_kpi("pareto_products", db_path):
        if r["revenue_share_pct"] < 5:
            tid = create_ticket(
                title=f"Low-performing product: {r['product']}",
                description=f"{r['product']} contributes only {r['revenue_share_pct']}% of revenue.",
                source="auto_alert", severity="low", category="sales", db_path=db_path)
            if tid:
                created.append(tid)

    conn = _conn(db_path)
    last = conn.execute("SELECT run_id FROM etl_log ORDER BY id DESC LIMIT 1").fetchone()
    rejected = 0
    if last:
        rejected = conn.execute("SELECT COUNT(*) FROM etl_rejects WHERE run_id=?",
                                (last[0],)).fetchone()[0]
    conn.close()
    if rejected:
        tid = create_ticket(
            title="Data quality: rows rejected during last load",
            description=f"{rejected} rows failed business rules and were quarantined in etl_rejects.",
            source="auto_alert", severity="medium", category="data_quality", db_path=db_path)
        if tid:
            created.append(tid)
    return created


# ---------- chat analytics -------------------------------------------
def chat_analytics(db_path=None):
    conn = _conn(db_path)
    total, resolved, escalated, failed = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(status='resolved'),0), COALESCE(SUM(status='escalated'),0),"
        " COALESCE(SUM(status='failed'),0) FROM chat_logs").fetchone()
    daily = [dict(r) for r in conn.execute("SELECT * FROM vw_chat_analytics ORDER BY day").fetchall()]
    top = [dict(r) for r in conn.execute("SELECT * FROM vw_top_questions LIMIT 10").fetchall()]
    unresolved = [dict(r) for r in conn.execute(
        "SELECT question, times_asked, times_unresolved FROM vw_top_questions"
        " WHERE times_unresolved > 0 ORDER BY times_unresolved DESC LIMIT 10").fetchall()]
    by_route = [dict(r) for r in conn.execute(
        "SELECT route, COUNT(*) AS questions, ROUND(AVG(latency_ms),0) AS avg_latency_ms"
        " FROM chat_logs GROUP BY route").fetchall()]
    conn.close()
    rate = lambda n: round(100.0 * n / total, 1) if total else 0.0
    return {"total": total, "resolution_rate_pct": rate(resolved),
            "escalation_rate_pct": rate(escalated), "failure_rate_pct": rate(failed),
            "daily": daily, "top_questions": top, "unresolved_questions": unresolved,
            "by_route": by_route}
