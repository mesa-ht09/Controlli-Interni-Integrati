import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.getenv("DB_PATH", "procomp.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def execute(sql, params=()):
    with get_conn() as conn:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur


def fetchall(sql, params=()):
    with get_conn() as conn:
        return conn.execute(sql, params).fetchall()


def fetchone(sql, params=()):
    with get_conn() as conn:
        return conn.execute(sql, params).fetchone()


def init_db():
    """Run schema.sql and seed.sql if DB does not exist."""
    db_exists = os.path.exists(DB_PATH)
    base_dir = os.path.dirname(os.path.abspath(__file__))

    conn = get_conn()
    try:
        schema_path = os.path.join(base_dir, "schema.sql")
        with open(schema_path, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
    finally:
        conn.close()

    # Run migrations before seed so all columns exist when seed inserts data
    _run_migrations()

    conn = get_conn()
    try:
        seed_path = os.path.join(base_dir, "seed.sql")
        if os.path.exists(seed_path):
            with open(seed_path, "r", encoding="utf-8") as f:
                conn.executescript(f.read())
            conn.commit()
    finally:
        conn.close()


def _run_migrations():
    """Apply incremental schema changes that cannot be expressed with CREATE TABLE IF NOT EXISTS."""
    migrations = [
        "ALTER TABLE risks ADD COLUMN type TEXT",
    ]
    conn = get_conn()
    try:
        for sql in migrations:
            try:
                conn.execute(sql)
            except Exception:
                pass  # column already exists
        conn.commit()
    finally:
        conn.close()


def audit_log(table_name, record_id, action, changed_by, old_value=None, new_value=None):
    execute(
        """INSERT INTO audit_logs (table_name, record_id, action, changed_by, changed_at, old_value, new_value)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            table_name,
            record_id,
            action,
            changed_by,
            datetime.now().isoformat(),
            json.dumps(old_value) if old_value is not None else None,
            json.dumps(new_value) if new_value is not None else None,
        ),
    )
