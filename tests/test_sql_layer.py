import pandas as pd
import pytest

from sql_layer import ops, text_to_sql, warehouse
from sql_layer.kpi import generate_sql_summary
from sql_layer.safe_sql import run_select
from sql_layer.text_to_sql import ALLOWED_TABLES
from sql_layer.db import connect


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("w") / "t.db")
    warehouse.build_warehouse("data/dirty_sales.csv", path)
    return path


# ---------- ETL -------------------------------------------------------
def test_etl_removes_duplicates_and_reconciles(tmp_path):
    r = warehouse.build_warehouse("data/dirty_sales.csv", str(tmp_path / "a.db"))
    assert r["source_rows"] == 510 and r["loaded_rows"] == 500
    assert r["reconciled"] and r["rejected_rows"] == 0


def test_revenue_equals_qty_times_price(db):
    conn = connect(db, read_only=True)
    bad = conn.execute("SELECT COUNT(*) FROM fact_sales "
                       "WHERE ABS(revenue - quantity*unit_price) > 1").fetchone()[0]
    assert bad == 0


def test_bad_rows_are_quarantined(tmp_path):
    df = pd.DataFrame({"Date": ["2025-01-01", "not a date", "2025-01-03"],
                       "Product": ["A", "B", "C"], "Region": ["N", "S", "E"],
                       "Quantity": [1, 2, -5], "Price": [10.0, 5.0, 3.0], "Revenue": [10, 10, -15]})
    df.to_csv(tmp_path / "x.csv", index=False)
    r = warehouse.build_warehouse(str(tmp_path / "x.csv"), str(tmp_path / "x.db"))
    assert r["loaded_rows"] == 1 and r["rejected_rows"] == 2


def test_missing_columns_raise(tmp_path):
    pd.DataFrame({"a": [1]}).to_csv(tmp_path / "y.csv", index=False)
    with pytest.raises(ValueError):
        warehouse.build_warehouse(str(tmp_path / "y.csv"), str(tmp_path / "y.db"))


# ---------- guardrails ------------------------------------------------
@pytest.mark.parametrize("sql", [
    "DROP TABLE fact_sales", "DELETE FROM fact_sales", "SELECT 1; DROP TABLE fact_sales",
    "UPDATE fact_sales SET revenue=0", "PRAGMA table_info(fact_sales)",
    "ATTACH DATABASE 'x.db' AS x", "", "-- hi\nINSERT INTO dim_region(region_name) VALUES ('x')",
])
def test_dangerous_sql_is_blocked(db, sql):
    assert run_select(sql, db, ALLOWED_TABLES)["success"] is False


def test_cannot_read_ops_tables_or_schema(db):
    assert not run_select("SELECT * FROM chat_logs", db, ALLOWED_TABLES)["success"]
    assert not run_select("SELECT * FROM sqlite_master", db, ALLOWED_TABLES)["success"]
    assert not run_select("SELECT * FROM pragma_table_info('fact_sales')", db, ALLOWED_TABLES)["success"]


def test_valid_select_and_row_cap(db):
    r = run_select("SELECT * FROM vw_sales_flat", db, ALLOWED_TABLES, max_rows=10)
    assert r["success"] and r["row_count"] == 10 and r["truncated"]


def test_runaway_query_times_out(db):
    sql = ("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) "
           "SELECT COUNT(*) FROM c")
    r = run_select(sql, db, timeout_s=1)
    assert r["success"] is False and "longer" in r["message"]


# ---------- KPIs ------------------------------------------------------
def test_sql_summary_matches_pandas(db):
    s = generate_sql_summary(db)
    df = pd.read_csv("data/dirty_sales.csv").drop_duplicates()
    assert s["rows"] == 500
    assert set(s["revenue_by_product"]) == {"Laptop", "Monitor", "Keyboard", "Mouse", "Headphones", "Webcam"} | \
           ({"Unknown"} if df.Product.isna().any() else set())
    assert abs(sum(s["revenue_by_region"].values()) - s["total_revenue"]) < 0.5


# ---------- text-to-sql with a fake LLM -------------------------------
def test_self_correction_then_success(db):
    calls = []
    def fake(prompt):
        calls.append(prompt)
        if "previous SQL failed" in prompt:
            return "```sql\nSELECT product, revenue FROM vw_product_performance ORDER BY revenue DESC LIMIT 1\n```"
        if prompt.startswith("Answer the business question"):
            return "Top product found."
        return "SELECT nonexistent_col FROM vw_product_performance"
    r = text_to_sql.answer_with_sql("best product?", ask=fake, db_path=db)
    assert r["success"] and len(r["rows"]) == 1 and len(calls) == 3


def test_failure_escalates_and_opens_one_ticket(db):
    fake = lambda p: "SELECT * FROM missing_table"
    r1 = text_to_sql.answer_with_sql("profit per customer?", ask=fake, db_path=db)
    r2 = text_to_sql.answer_with_sql("profit per customer?", ask=fake, db_path=db)
    assert r1["status"] == "escalated" and r1["ticket_id"]
    assert r2["ticket_id"] is None            # de-duplicated
    assert any("profit per customer" in t["title"] for t in ops.list_tickets(db_path=db))


def test_cannot_answer_is_handed_off(db):
    r = text_to_sql.answer_with_sql("what's the weather?", ask=lambda p: "CANNOT_ANSWER", db_path=db)
    assert r["status"] == "escalated"


def test_llm_injection_attempt_is_blocked(db):
    r = text_to_sql.answer_with_sql("x", ask=lambda p: "DROP TABLE fact_sales", db_path=db)
    assert r["status"] == "escalated"
    assert connect(db, read_only=True).execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0] == 500


# ---------- ops -------------------------------------------------------
def test_alerts_and_analytics(db):
    ops.scan_for_alerts(db)
    first = len(ops.list_tickets(db_path=db))
    ops.scan_for_alerts(db)
    assert len(ops.list_tickets(db_path=db)) == first      # idempotent
    a = ops.chat_analytics(db)
    assert a["total"] >= 3 and 0 <= a["resolution_rate_pct"] <= 100
