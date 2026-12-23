"""
Guarded SQL executor. Four independent layers, so one failure is not enough:
  1. text check      - a single SELECT / WITH statement only
  2. read-only file  - database opened with mode=ro
  3. authorizer      - SQLite itself denies anything except reads on allowed tables
  4. limits          - time-out and row cap
"""
import re
import sqlite3
import time

from .db import connect

_OK = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION}
if hasattr(sqlite3, "SQLITE_RECURSIVE"):
    _OK.add(sqlite3.SQLITE_RECURSIVE)

_COMMENTS = re.compile(r"(--[^\n]*)|(/\*.*?\*/)", re.S)


def _make_authorizer(allowed_tables):
    allowed = {t.lower() for t in allowed_tables} if allowed_tables else None

    def authorizer(action, arg1, arg2, db_name, source):
        if action in _OK:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            if allowed is None or (arg1 or "").lower() in allowed:
                return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    return authorizer


def validate_text(sql):
    """Return (clean_sql, error_message_or_None)."""
    s = _COMMENTS.sub(" ", sql or "").strip().rstrip(";").strip()
    if not s:
        return s, "Empty query."
    if ";" in s:
        return s, "Only one statement is allowed."
    if not re.match(r"(?is)^(select|with)\b", s):
        return s, "Only SELECT queries are allowed."
    return s, None


def run_select(sql, db_path=None, allowed_tables=None, max_rows=200, timeout_s=5):
    clean, err = validate_text(sql)
    if err:
        return {"success": False, "sql": clean, "message": err}

    conn = None
    try:
        conn = connect(db_path, read_only=True)
        conn.set_authorizer(_make_authorizer(allowed_tables))
        deadline = time.monotonic() + timeout_s
        conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)

        cur = conn.execute(clean)
        columns = [c[0] for c in cur.description] if cur.description else []
        fetched = cur.fetchmany(max_rows + 1)
        truncated = len(fetched) > max_rows
        rows = [dict(zip(columns, tuple(r))) for r in fetched[:max_rows]]
        return {
            "success": True, "sql": clean, "columns": columns, "rows": rows,
            "row_count": len(rows), "truncated": truncated,
        }
    except sqlite3.Error as e:
        msg = str(e)
        if "not authorized" in msg.lower():
            msg = "Query touches a table or action that is not allowed."
        elif "interrupted" in msg.lower():
            msg = f"Query stopped: took longer than {timeout_s}s."
        return {"success": False, "sql": clean, "message": msg}
    finally:
        if conn is not None:
            conn.close()
