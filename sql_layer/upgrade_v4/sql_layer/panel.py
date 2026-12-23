"""Streamlit UI for the SQL layer. app.py only needs:  render_sql_panel(active_file_path)"""
import uuid

import pandas as pd
import streamlit as st

from . import agent, bi_export, dashboard, forecast, ops
from .db import DB_PATH, connect, warehouse_ready
from .kpi import run_kpi
from .safe_sql import run_select
from .text_to_sql import ALLOWED_TABLES
from .warehouse import build_warehouse

CONSOLE_TABLES = ALLOWED_TABLES | {"chat_logs", "tickets", "etl_log", "etl_rejects",
                                   "vw_chat_analytics", "vw_top_questions", "vw_open_tickets"}

ER_DIAGRAM = """
digraph G { rankdir=LR; node [shape=record, fontsize=11];
  fact [label="{fact_sales|sale_id PK|date_key FK|product_id FK|region_id FK|quantity|unit_price|revenue}", style=filled, fillcolor="#dbeafe"];
  d [label="{dim_date|date_key PK|full_date|year|quarter|month|day_of_week}"];
  p [label="{dim_product|product_id PK|product_name}"];
  r [label="{dim_region|region_id PK|region_name}"];
  fact -> d; fact -> p; fact -> r; }
"""


def _df(rows):
    return pd.DataFrame(rows)


def _money(v):
    return f"₹{float(v):,.2f}"


def render_sql_panel(active_file_path):
    st.divider()
    st.header("🗄️ SQL Data Warehouse")
    st.caption("Star schema · window-function KPIs · guarded Text-to-SQL · tickets · chat analytics")

    c1, c2 = st.columns([3, 1])
    with c1:
        st.write(f"Source: `{active_file_path}`  →  database: `{DB_PATH}`")
    with c2:
        if st.button("🔄 Build / refresh warehouse", use_container_width=True):
            try:
                with st.spinner("Running ETL..."):
                    st.session_state["wh_stats"] = build_warehouse(active_file_path)
                    ops.scan_for_alerts()
            except Exception as e:
                st.error(f"ETL failed: {e}")

    stats = st.session_state.get("wh_stats")
    if stats:
        a, b, c, d = st.columns(4)
        a.metric("Source rows", f"{stats['source_rows']:,}")
        b.metric("Loaded", f"{stats['loaded_rows']:,}")
        c.metric("Rejected", f"{stats['rejected_rows']:,}")
        d.metric("Reconciled", "✅ match" if stats["reconciled"] else "❌ mismatch")

    if not warehouse_ready():
        st.info("Click **Build / refresh warehouse** to load the dataset into SQL.")
        return

    tabs = st.tabs(["🎯 Executive dashboard", "📊 KPI tables", "💬 Ask (Text-to-SQL)", "🧪 SQL console",
                    "🎫 Tickets & alerts", "📈 Chat analytics", "🏗️ Warehouse", "🔮 Forecast"])

    with tabs[0]:
        dashboard.render_dashboard()

    # ---- KPI --------------------------------------------------------
    with tabs[1]:
        ov = run_kpi("overview")[0]
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Revenue", _money(ov["total_revenue"]))
        k2.metric("Units", f"{ov['total_quantity']:,}")
        k3.metric("Avg transaction", _money(ov["avg_transaction"]))
        k4.metric("Transactions", f"{ov['transactions']:,}")

        left, right = st.columns(2)
        prod = _df(run_kpi("product_performance"))
        reg = _df(run_kpi("region_performance"))
        left.subheader("Revenue by product")
        left.bar_chart(prod.set_index("product")["revenue"])
        right.subheader("Revenue by region")
        right.bar_chart(reg.set_index("region")["revenue"])

        st.subheader("Monthly trend (MoM growth, running total, 3-month average)")
        monthly = _df(run_kpi("monthly_trend"))
        st.line_chart(monthly.set_index("year_month")[["revenue", "moving_avg_3m"]])
        st.dataframe(monthly, hide_index=True, use_container_width=True)

        l2, r2 = st.columns(2)
        l2.subheader("Best product in each region")
        l2.dataframe(_df(run_kpi("top_product_per_region")), hide_index=True, use_container_width=True)
        r2.subheader("Pareto: which products make 80% of revenue?")
        r2.dataframe(_df(run_kpi("pareto_products")), hide_index=True, use_container_width=True)

    # ---- Ask --------------------------------------------------------
    with tabs[2]:
        st.caption("The AI writes SQL, the guard validates it, and it runs read-only. "
                   "If it can't answer, a ticket is created for a human.")
        session_id = st.session_state.setdefault("sql_session", uuid.uuid4().hex[:8])
        with st.form("ask_form", clear_on_submit=False):
            q = st.text_input("Ask a question about the sales data",
                              placeholder="Top 3 products in the North region by revenue")
            go = st.form_submit_button("Ask")
        if go and q.strip():
            with st.spinner("Thinking in SQL..."):
                res = agent.ask(q.strip(), session_id=session_id)
            if res["status"] == "resolved":
                st.success(res["answer"])
            elif res["status"] == "escalated":
                st.warning(res["answer"])
            else:
                st.error(res["answer"])
            if res["sql"]:
                with st.expander("Generated SQL", expanded=True):
                    st.code(res["sql"], language="sql")
            if res["rows"]:
                st.dataframe(_df(res["rows"]), hide_index=True, use_container_width=True)

    # ---- Console ----------------------------------------------------
    with tabs[3]:
        st.caption("Write your own SELECT. Writes, multiple statements and unknown tables are blocked.")
        sql = st.text_area("SQL", height=160, value=(
            "SELECT product, region, ROUND(SUM(revenue),2) AS revenue\n"
            "FROM vw_sales_flat\nGROUP BY product, region\nORDER BY revenue DESC\nLIMIT 10"))
        if st.button("Run query"):
            res = run_select(sql, allowed_tables=CONSOLE_TABLES)
            if res["success"]:
                st.dataframe(_df(res["rows"]), hide_index=True, use_container_width=True)
                st.caption(f"{res['row_count']} row(s)" + (" (truncated)" if res["truncated"] else ""))
            else:
                st.error(res["message"])
        st.caption("Tables/views: " + ", ".join(sorted(CONSOLE_TABLES)))

    # ---- Tickets ----------------------------------------------------
    with tabs[4]:
        if st.button("🔍 Scan for business alerts"):
            new = ops.scan_for_alerts()
            st.success(f"{len(new)} new ticket(s) created." if new else "No new problems found.")
        tickets = ops.list_tickets()
        if tickets:
            st.dataframe(_df(tickets), hide_index=True, use_container_width=True)
            tid = st.selectbox("Close a ticket", [t["ticket_id"] for t in tickets])
            if st.button("Mark closed"):
                ops.set_ticket_status(tid, "closed")
                st.rerun()
        else:
            st.info("No open tickets.")

    # ---- Chat analytics --------------------------------------------
    with tabs[5]:
        an = ops.chat_analytics()
        if not an["total"]:
            st.info("No chats logged yet. Ask a question, or run `python -m sql_layer seed-demo`.")
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Questions", an["total"])
            m2.metric("Resolution rate", f"{an['resolution_rate_pct']}%")
            m3.metric("Escalated to human", f"{an['escalation_rate_pct']}%")
            m4.metric("Failed", f"{an['failure_rate_pct']}%")
            st.line_chart(_df(an["daily"]).set_index("day")[["questions", "resolved"]])
            a1, a2 = st.columns(2)
            a1.subheader("Top questions")
            a1.dataframe(_df(an["top_questions"]), hide_index=True, use_container_width=True)
            a2.subheader("Unresolved questions (fix these first)")
            a2.dataframe(_df(an["unresolved_questions"]), hide_index=True, use_container_width=True)
            if st.button("📤 Export CSVs for Power BI"):
                st.success("Exported: " + ", ".join(bi_export.export_for_bi()))

    # ---- Warehouse --------------------------------------------------
    with tabs[6]:
        st.graphviz_chart(ER_DIAGRAM)
        conn = connect(read_only=True)
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ["fact_sales", "dim_date", "dim_product", "dim_region", "etl_rejects"]}
        log = [dict(r) for r in conn.execute(
            "SELECT run_ts, step, detail, rows_affected FROM etl_log ORDER BY id DESC LIMIT 25")]
        conn.close()
        st.write("Row counts:", counts)
        st.subheader("ETL audit log")
        st.dataframe(_df(log), hide_index=True, use_container_width=True)

    # ---- Forecast ---------------------------------------------------
    with tabs[7]:
        st.caption("Weekly revenue forecast. Every model is tested on the last 8 weeks it has never "
                   "seen, and compared with a naive baseline (next week = this week).")
        if st.button("▶ Run forecast"):
            try:
                with st.spinner("Training and back-testing models..."):
                    st.session_state["fc"] = forecast.run_forecast()
            except Exception as e:
                st.error(f"Forecast failed: {e}")
        fc = st.session_state.get("fc")
        if fc:
            (st.success if "beats" in fc["verdict"] else st.warning)(fc["verdict"])
            m = fc["metrics"].round(2).rename(columns={
                "mae": "MAE", "mape_pct": "MAPE %", "skill_vs_naive_pct": "Better than naive %",
                "is_best": "best"})
            st.dataframe(m, hide_index=True, use_container_width=True)
            hist = fc["history"].set_index("week_start")["revenue"].rename("actual")
            fut = fc["future"].set_index("week_start")[["predicted", "lower", "upper"]]
            st.line_chart(pd.concat([hist, fut], axis=1))
            st.caption(f"Best model: {fc['best_model']} | weeks used: {fc['weeks_used']} | "
                       "band = approx. 80% range from back-test error.")
