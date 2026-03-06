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


def _run_migrations():
    """Apply incremental schema changes that cannot be expressed with CREATE TABLE IF NOT EXISTS."""
    migrations = [
        "ALTER TABLE risks ADD COLUMN type TEXT",
        "ALTER TABLE processes ADD COLUMN doc_file_uuid TEXT",
        "ALTER TABLE processes ADD COLUMN doc_file_path TEXT",
        "ALTER TABLE processes ADD COLUMN doc_original_name TEXT",
        "ALTER TABLE processes ADD COLUMN doc_markdown TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_risks TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_controls TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_gaps TEXT",
        "ALTER TABLE processes ADD COLUMN extraction_status TEXT DEFAULT 'none'",
        "ALTER TABLE processes ADD COLUMN extraction_error TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_at TEXT",
        "ALTER TABLE gaps ADD COLUMN mitigation_plan TEXT",
        "ALTER TABLE gaps ADD COLUMN mitigation_deadline TEXT",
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


def init_db():
    """Run schema.sql and seed.sql if DB does not exist."""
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


def migrate_db():
    migrations = [
        "ALTER TABLE processes ADD COLUMN doc_file_uuid TEXT",
        "ALTER TABLE processes ADD COLUMN doc_file_path TEXT",
        "ALTER TABLE processes ADD COLUMN doc_original_name TEXT",
        "ALTER TABLE processes ADD COLUMN doc_markdown TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_risks TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_controls TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_gaps TEXT",
        "ALTER TABLE processes ADD COLUMN extraction_status TEXT DEFAULT 'none'",
        "ALTER TABLE processes ADD COLUMN extraction_error TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_at TEXT",
    ]
    for sql in migrations:
        try:
            execute(sql)
        except Exception:
            pass  # column already exists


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
