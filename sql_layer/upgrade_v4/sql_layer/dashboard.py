"""Executive dashboard: colourful, interactive, every number comes from a SQL query."""
import glob
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from . import forecast, ops
from .db import connect

PALETTE = ["#6366F1", "#06B6D4", "#F59E0B", "#EF4444", "#10B981", "#EC4899", "#8B5CF6", "#14B8A6"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

CSS = """
<style>
.kpi{border-radius:16px;padding:18px 20px;color:#fff;box-shadow:0 4px 14px rgba(0,0,0,.18)}
.kpi .l{font-size:.8rem;opacity:.9;letter-spacing:.04em;text-transform:uppercase}
.kpi .v{font-size:1.9rem;font-weight:700;line-height:1.2}
.kpi .s{font-size:.85rem;opacity:.95}
.k1{background:linear-gradient(135deg,#6366F1,#8B5CF6)}
.k2{background:linear-gradient(135deg,#06B6D4,#3B82F6)}
.k3{background:linear-gradient(135deg,#F59E0B,#EF4444)}
.k4{background:linear-gradient(135deg,#10B981,#14B8A6)}
.k5{background:linear-gradient(135deg,#EC4899,#8B5CF6)}
</style>
"""


def inr(v):
    v = float(v)
    if abs(v) >= 1e7:
        return f"₹{v / 1e7:.2f} Cr"
    if abs(v) >= 1e5:
        return f"₹{v / 1e5:.2f} L"
    return f"₹{v:,.0f}"


def build_where(d0, d1, regions, products):
    clauses, params = ["sale_date BETWEEN ? AND ?"], [str(d0), str(d1)]
    if regions:
        clauses.append(f"region IN ({','.join('?' * len(regions))})")
        params += list(regions)
    if products:
        clauses.append(f"product IN ({','.join('?' * len(products))})")
        params += list(products)
    return "WHERE " + " AND ".join(clauses), params


def q(sql, params=(), db_path=None):
    conn = connect(db_path, read_only=True)
    try:
        return pd.read_sql_query(sql, conn, params=list(params))
    finally:
        conn.close()


def load_kpis(where, params, db_path=None):
    return q(f"SELECT COALESCE(SUM(revenue),0) AS revenue, COALESCE(SUM(quantity),0) AS units, "
             f"COUNT(*) AS orders FROM vw_sales_flat {where}", params, db_path).iloc[0]


def _style(fig, h=340):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=40, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=-0.2), font=dict(size=13))
    return fig


def _card(cls, label, value, sub=""):
    return f'<div class="kpi {cls}"><div class="l">{label}</div><div class="v">{value}</div><div class="s">{sub}&nbsp;</div></div>'


def render_dashboard():
    st.markdown(CSS, unsafe_allow_html=True)
    bounds = q("SELECT MIN(sale_date) AS a, MAX(sale_date) AS b FROM vw_sales_flat").iloc[0]
    all_regions = q("SELECT DISTINCT region FROM vw_sales_flat ORDER BY 1").region.tolist()
    all_products = q("SELECT DISTINCT product FROM vw_sales_flat ORDER BY 1").product.tolist()

    f1, f2, f3 = st.columns([2, 2, 2])
    rng = f1.date_input("Date range", (pd.to_datetime(bounds.a).date(), pd.to_datetime(bounds.b).date()),
                        key="dash_dates")
    regions = f2.multiselect("Region (empty = all)", all_regions, key="dash_reg")
    products = f3.multiselect("Product (empty = all)", all_products, key="dash_prod")
    if not isinstance(rng, (tuple, list)) or len(rng) != 2:
        st.info("Pick an end date.")
        return
    where, params = build_where(rng[0], rng[1], regions, products)

    k = load_kpis(where, params)
    if k.orders == 0:
        st.warning("No data for these filters.")
        return

    monthly = q(f"SELECT printf('%04d-%02d', year, month) AS month, SUM(revenue) AS revenue "
                f"FROM vw_sales_flat {where} GROUP BY month ORDER BY month", params)
    monthly["3-month average"] = monthly.revenue.rolling(3, min_periods=1).mean()
    mom = None
    if len(monthly) >= 2 and monthly.revenue.iloc[-2] > 0:
        mom = (monthly.revenue.iloc[-1] / monthly.revenue.iloc[-2] - 1) * 100

    c = st.columns(5)
    c[0].markdown(_card("k1", "Revenue", inr(k.revenue), "selected period"), unsafe_allow_html=True)
    c[1].markdown(_card("k2", "Units sold", f"{int(k.units):,}"), unsafe_allow_html=True)
    c[2].markdown(_card("k3", "Orders", f"{int(k.orders):,}"), unsafe_allow_html=True)
    c[3].markdown(_card("k4", "Avg order value", inr(k.revenue / k.orders)), unsafe_allow_html=True)
    c[4].markdown(_card("k5", "Last month vs prior",
                        "n/a" if mom is None else f"{mom:+.1f}%", "month-over-month"), unsafe_allow_html=True)

    st.markdown("#### Revenue trend")
    fig = go.Figure()
    fig.add_bar(x=monthly.month, y=monthly.revenue, name="Revenue", marker_color=PALETTE[0])
    fig.add_scatter(x=monthly.month, y=monthly["3-month average"], name="3-month average",
                    line=dict(color=PALETTE[2], width=3), mode="lines+markers")
    st.plotly_chart(_style(fig), use_container_width=True)

    prod = q(f"SELECT product, SUM(revenue) AS revenue FROM vw_sales_flat {where} "
             f"GROUP BY product ORDER BY revenue DESC", params)
    reg = q(f"SELECT region, SUM(revenue) AS revenue FROM vw_sales_flat {where} "
            f"GROUP BY region ORDER BY revenue", params)
    a, b = st.columns(2)
    a.markdown("#### Revenue by product")
    a.plotly_chart(_style(px.pie(prod, names="product", values="revenue", hole=0.55,
                                 color_discrete_sequence=PALETTE)), use_container_width=True)
    b.markdown("#### Revenue by region")
    b.plotly_chart(_style(px.bar(reg, x="revenue", y="region", orientation="h", color="region",
                                 color_discrete_sequence=PALETTE).update_layout(showlegend=False)),
                   use_container_width=True)

    pr = q(f"SELECT product, region, SUM(revenue) AS revenue FROM vw_sales_flat {where} "
           f"GROUP BY product, region", params)
    heat = pr.pivot(index="product", columns="region", values="revenue").fillna(0)
    par = prod.copy()
    par["cum"] = par.revenue.cumsum() / par.revenue.sum() * 100
    c1, c2 = st.columns(2)
    c1.markdown("#### Product × region heatmap")
    c1.plotly_chart(_style(px.imshow(heat, aspect="auto", color_continuous_scale="Tealgrn")),
                    use_container_width=True)
    c2.markdown("#### Pareto: which products drive the revenue")
    pf = go.Figure()
    pf.add_bar(x=par["product"], y=par.revenue, name="Revenue", marker_color=PALETTE[1])
    pf.add_scatter(x=par["product"], y=par.cum, name="Cumulative %", yaxis="y2",
                   line=dict(color=PALETTE[3], width=3), mode="lines+markers")
    pf.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 105], ticksuffix="%"))
    c2.plotly_chart(_style(pf), use_container_width=True)

    wd = q(f"SELECT day_of_week AS day, SUM(revenue) AS revenue FROM vw_sales_flat {where} "
           f"GROUP BY day_of_week", params)
    wd["day"] = pd.Categorical(wd["day"], DAYS, ordered=True)
    wd = wd.sort_values("day")
    d1, d2 = st.columns(2)
    d1.markdown("#### Best days of the week")
    d1.plotly_chart(_style(px.bar(wd, x="day", y="revenue", color="revenue",
                                  color_continuous_scale="Sunset").update_layout(coloraxis_showscale=False)),
                    use_container_width=True)

    d2.markdown("#### Forecast (next 8 weeks)")
    try:
        fut = q("SELECT week_start, predicted, lower, upper FROM forecast_results "
                "WHERE kind='future' ORDER BY week_start")
    except Exception:
        fut = pd.DataFrame()
    if fut.empty:
        if d2.button("▶ Run forecast"):
            with st.spinner("Training models..."):
                st.session_state["fc"] = forecast.run_forecast()
            st.rerun()
        d2.info("No forecast yet. Click the button above.")
    else:
        hist = forecast.weekly_series().reset_index()
        hist.columns = ["week_start", "revenue"]
        hist["week_start"] = hist.week_start.dt.strftime("%Y-%m-%d")
        ff = go.Figure()
        ff.add_scatter(x=hist.week_start, y=hist.revenue, name="Actual", line=dict(color=PALETTE[0]))
        ff.add_scatter(x=fut.week_start, y=fut.upper, line=dict(width=0), showlegend=False)
        ff.add_scatter(x=fut.week_start, y=fut.lower, fill="tonexty", name="80% range",
                       fillcolor="rgba(245,158,11,.25)", line=dict(width=0))
        ff.add_scatter(x=fut.week_start, y=fut.predicted, name="Forecast",
                       line=dict(color=PALETTE[2], width=3, dash="dash"))
        d2.plotly_chart(_style(ff), use_container_width=True)

    st.markdown("#### 🤖 AI assistant health")
    an = ops.chat_analytics()
    if not an["total"]:
        st.info("No questions asked yet. Use the Ask tab.")
    else:
        g1, g2, g3 = st.columns([1, 1, 2])
        gauge = go.Figure(go.Indicator(mode="gauge+number", value=an["resolution_rate_pct"],
                                       number={"suffix": "%"}, title={"text": "Resolution rate"},
                                       gauge={"axis": {"range": [0, 100]}, "bar": {"color": PALETTE[4]}}))
        g1.plotly_chart(_style(gauge, 260), use_container_width=True)
        stat = q("SELECT status, COUNT(*) AS n FROM chat_logs GROUP BY status")
        g2.plotly_chart(_style(px.pie(stat, names="status", values="n", hole=0.6, title="Outcomes",
                                      color="status", color_discrete_map={
                                          "resolved": PALETTE[4], "escalated": PALETTE[2],
                                          "failed": PALETTE[3]}), 260), use_container_width=True)
        g3.markdown("**Questions to fix first**")
        g3.dataframe(pd.DataFrame(an["unresolved_questions"]), hide_index=True, use_container_width=True)

    pbix = sorted(glob.glob("powerbi/*.pbix"))
    if pbix and os.name == "nt" and st.button("📊 Open Power BI version"):
        os.startfile(pbix[0])
