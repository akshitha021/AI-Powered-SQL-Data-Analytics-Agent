"""Export the views Power BI needs as CSV (Get Data -> Text/CSV, or use the SQLite ODBC driver)."""
import os

import pandas as pd

from .db import connect

EXPORTS = ["vw_sales_flat", "vw_monthly_kpi", "vw_product_performance", "vw_region_performance",
           "chat_logs", "vw_chat_analytics", "vw_top_questions", "tickets"]


def export_for_bi(out_dir="bi_export", db_path=None):
    os.makedirs(out_dir, exist_ok=True)
    conn = connect(db_path, read_only=True)
    paths = []
    for name in EXPORTS:
        path = os.path.join(out_dir, f"{name}.csv")
        pd.read_sql_query(f"SELECT * FROM {name}", conn).to_csv(path, index=False)
        paths.append(path)
    conn.close()
    return paths
