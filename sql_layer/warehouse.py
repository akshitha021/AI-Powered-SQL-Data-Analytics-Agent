"""
ETL: raw CSV/Excel -> validate -> clean -> star schema.
Every decision is written to etl_log, bad rows go to etl_rejects,
and totals are reconciled at the end (source vs warehouse).
"""
import json
import uuid

import numpy as np
import pandas as pd

from .db import connect, init_schema

REQUIRED = ["Date", "Product", "Region", "Quantity", "Price"]


def _read(path):
    p = str(path).lower()
    if p.endswith(".csv"):
        return pd.read_csv(path)
    if p.endswith(".xlsx"):
        return pd.read_excel(path)
    raise ValueError("Unsupported file format. Use CSV or Excel.")


def transform(df, log):
    """Pure cleaning step. Returns (clean_df, rejects_df). No database access."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    if "Revenue" not in df.columns:
        df["Revenue"] = np.nan

    log("extract", "rows read from source", len(df))

    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    log("dedupe", "exact duplicate rows removed", before - len(df))

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()
    for c in ["Quantity", "Price", "Revenue"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    for c in ["Product", "Region"]:
        def tidy(v):
            if pd.isna(v) or not str(v).strip():
                return "Unknown"
            return str(v).strip().title()
        df[c] = df[c].map(tidy)
        n = int((df[c] == "Unknown").sum())
        if n:
            log("impute", f"{c} missing -> 'Unknown'", n)

    # Smart imputation: rebuild from the other two numbers before using a median.
    m = df.Quantity.isna() & df.Price.gt(0) & df.Revenue.notna()
    df.loc[m, "Quantity"] = (df.loc[m, "Revenue"] / df.loc[m, "Price"]).round()
    if m.sum():
        log("impute", "Quantity rebuilt as Revenue / Price", int(m.sum()))

    m = df.Price.isna() & df.Quantity.gt(0) & df.Revenue.notna()
    df.loc[m, "Price"] = df.loc[m, "Revenue"] / df.loc[m, "Quantity"]
    if m.sum():
        log("impute", "Price rebuilt as Revenue / Quantity", int(m.sum()))

    for c in ["Quantity", "Price"]:
        n = int(df[c].isna().sum())
        if n:
            df[c] = df[c].fillna(df[c].median())
            log("impute", f"{c} missing -> column median", n)

    m = df.Revenue.isna()
    df.loc[m, "Revenue"] = df.loc[m, "Quantity"] * df.loc[m, "Price"]
    if m.sum():
        log("impute", "Revenue rebuilt as Quantity x Price", int(m.sum()))

    mismatch = int(((df.Revenue - df.Quantity * df.Price).abs() > 1.0).sum())
    if mismatch:
        log("check", "rows where Revenue differs from Quantity x Price (kept as-is)", mismatch)

    bad_date = df.Date.isna()
    bad_qty = df.Quantity.round() <= 0
    bad_price = df.Price < 0
    bad_rev = df.Revenue < 0
    reason = np.select(
        [bad_date, bad_qty, bad_price, bad_rev],
        ["invalid date", "non-positive quantity", "negative price", "negative revenue"],
        default="",
    )
    rejects = df[reason != ""].copy()
    rejects["reason"] = reason[reason != ""]
    clean = df[reason == ""].copy()
    log("validate", "rows rejected by business rules", len(rejects))

    clean["Quantity"] = clean["Quantity"].round().astype(int)
    clean["Price"] = clean["Price"].round(2)
    clean["Revenue"] = clean["Revenue"].round(2)
    return clean.reset_index(drop=True), rejects


def build_warehouse(file_path, db_path=None):
    run_id = uuid.uuid4().hex[:8]
    raw = _read(file_path)

    conn = connect(db_path)
    init_schema(conn)
    steps = []

    def log(step, detail, rows=None):
        steps.append({"step": step, "detail": detail, "rows": rows})
        conn.execute(
            "INSERT INTO etl_log(run_id, step, detail, rows_affected) VALUES (?,?,?,?)",
            (run_id, step, detail, None if rows is None else int(rows)),
        )

    try:
        clean, rejects = transform(raw, log)
        if clean.empty:
            raise ValueError("No valid rows left after cleaning.")

        with conn:  # one transaction: all-or-nothing
            conn.execute("DELETE FROM fact_sales")
            conn.execute("DELETE FROM dim_date")
            conn.execute("DELETE FROM dim_product")
            conn.execute("DELETE FROM dim_region")
            conn.execute("DELETE FROM sqlite_sequence WHERE name IN "
                         "('fact_sales','dim_product','dim_region')")

            # Full calendar dimension (no gaps, so empty days still exist for BI)
            days = pd.date_range(clean.Date.min(), clean.Date.max())
            conn.executemany(
                "INSERT INTO dim_date VALUES (?,?,?,?,?,?,?,?,?)",
                [(int(d.strftime("%Y%m%d")), d.strftime("%Y-%m-%d"), d.year, d.quarter,
                  d.month, d.strftime("%B"), int(d.isocalendar().week),
                  d.strftime("%A"), int(d.dayofweek >= 5)) for d in days],
            )
            conn.executemany("INSERT INTO dim_product(product_name) VALUES (?)",
                             [(p,) for p in sorted(clean.Product.unique())])
            conn.executemany("INSERT INTO dim_region(region_name) VALUES (?)",
                             [(r,) for r in sorted(clean.Region.unique())])

            pid = dict(conn.execute("SELECT product_name, product_id FROM dim_product").fetchall())
            rid = dict(conn.execute("SELECT region_name, region_id FROM dim_region").fetchall())

            conn.executemany(
                "INSERT INTO fact_sales(date_key, product_id, region_id, quantity, unit_price, revenue)"
                " VALUES (?,?,?,?,?,?)",
                list(zip(clean.Date.dt.strftime("%Y%m%d").astype(int).tolist(),
                         clean.Product.map(pid).tolist(),
                         clean.Region.map(rid).tolist(),
                         clean.Quantity.tolist(),
                         clean.Price.tolist(),
                         clean.Revenue.tolist())),
            )
            if len(rejects):
                conn.executemany(
                    "INSERT INTO etl_rejects(run_id, reason, raw_record) VALUES (?,?,?)",
                    [(run_id, r["reason"],
                      json.dumps({k: str(v) for k, v in r.items() if k != "reason"}))
                     for _, r in rejects.iterrows()],
                )

        # Reconciliation: do the warehouse totals match the cleaned data?
        wh_rows, wh_rev = conn.execute("SELECT COUNT(*), SUM(revenue) FROM fact_sales").fetchone()
        src_rev = float(clean.Revenue.sum())
        ok = wh_rows == len(clean) and abs(wh_rev - src_rev) < 0.01
        log("reconcile", f"warehouse vs cleaned data: {'MATCH' if ok else 'MISMATCH'}", wh_rows)
        conn.commit()

        return {
            "run_id": run_id, "source_rows": len(raw), "loaded_rows": int(wh_rows),
            "rejected_rows": int(len(rejects)), "total_revenue": float(wh_rev),
            "reconciled": bool(ok), "steps": steps,
        }
    finally:
        conn.close()
