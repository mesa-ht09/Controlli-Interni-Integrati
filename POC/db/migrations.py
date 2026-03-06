from db.connection import get_connection


def run_migrations():
    conn = get_connection()
    c = conn.cursor()

    # Migration 1 — Master Data
    c.executescript("""
        CREATE TABLE IF NOT EXISTS legal_entities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS processes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            legal_entity_id INTEGER NOT NULL REFERENCES legal_entities(id),
            name TEXT NOT NULL,
            code TEXT NOT NULL,
            description TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS sub_processes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            process_id INTEGER NOT NULL REFERENCES processes(id),
            name TEXT NOT NULL,
            code TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sub_process_id INTEGER NOT NULL REFERENCES sub_processes(id),
            name TEXT NOT NULL,
            code TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS objectives (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            activity_id INTEGER NOT NULL REFERENCES activities(id),
            name TEXT NOT NULL,
            code TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS risks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            weight REAL DEFAULT 1.0,
            significance TEXT,
            inherent_risk TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS controls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            description TEXT,
            operating_mode TEXT,
            frequency TEXT NOT NULL DEFAULT 'Monthly',
            control_type TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS procedures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            is_active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'ControlOwner',
            legal_entity_id INTEGER REFERENCES legal_entities(id),
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
    """)

    # Migration 2 — RCA Matrix
    c.executescript("""
        CREATE TABLE IF NOT EXISTS rca_matrix (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scope TEXT NOT NULL,
            legal_entity_id INTEGER NOT NULL REFERENCES legal_entities(id),
            process_id INTEGER REFERENCES processes(id),
            procedure_id INTEGER REFERENCES procedures(id),
            risk_id INTEGER REFERENCES risks(id),
            control_id INTEGER NOT NULL REFERENCES controls(id),
            is_enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(scope, legal_entity_id, control_id)
        );
    """)

    # Migration 3 — Campaigns & Occurrences
    c.executescript("""
        CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            matrix_scope TEXT NOT NULL,
            company_id INTEGER NOT NULL REFERENCES legal_entities(id),
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            competency_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active',
            created_by INTEGER REFERENCES users(id),
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS campaign_controls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER NOT NULL REFERENCES campaigns(id),
            control_id INTEGER NOT NULL REFERENCES controls(id),
            control_owner_id INTEGER REFERENCES users(id),
            annex_owner_id INTEGER REFERENCES users(id),
            status TEXT NOT NULL DEFAULT 'Open'
        );

        CREATE TABLE IF NOT EXISTS control_occurrences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_control_id INTEGER NOT NULL REFERENCES campaign_controls(id),
            period_label TEXT NOT NULL,
            outcome TEXT,
            competency_date TEXT,
            notes TEXT,
            submitted_at TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS evidence_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            occurrence_id INTEGER NOT NULL REFERENCES control_occurrences(id),
            file_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            content_type TEXT,
            size_bytes INTEGER,
            uploaded_by INTEGER REFERENCES users(id),
            uploaded_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS alert_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER NOT NULL REFERENCES campaigns(id),
            control_id INTEGER NOT NULL REFERENCES controls(id),
            frequency TEXT NOT NULL,
            alert_threshold_day INTEGER NOT NULL DEFAULT 10,
            is_active INTEGER NOT NULL DEFAULT 1
        );
    """)

    conn.commit()
    conn.close()
