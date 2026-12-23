"""Connection helpers. One place that knows where the database lives."""
import os
import sqlite3
from pathlib import Path

DB_PATH = os.getenv("SALES_DB_PATH", "warehouse.db")
SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def connect(db_path=None, read_only=False):
    path = str(db_path or DB_PATH)
    if read_only:
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
    else:
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn):
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))


def warehouse_ready(db_path=None):
    path = str(db_path or DB_PATH)
    if not os.path.exists(path):
        return False
    try:
        conn = connect(path, read_only=True)
        n = conn.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
        conn.close()
        return n > 0
    except sqlite3.Error:
        return False
