-- PROCOMP GRC Database Schema
-- SQLite syntax

PRAGMA foreign_keys = ON;

-- ─────────────────────────────────────────────
-- MASTER DATA TABLES
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    full_name       TEXT NOT NULL,
    email           TEXT,
    role            TEXT NOT NULL CHECK(role IN ('UACEF','ControlOwner','ControlAnnex','Admin')),
    is_deleted      INTEGER DEFAULT 0,
    deleted_at      TEXT,
    created_at      TEXT DEFAULT (datetime('now')),
    created_by      INTEGER REFERENCES users(id),
    updated_at      TEXT,
    updated_by      INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS legal_entities (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT,
    is_deleted  INTEGER DEFAULT 0,
    deleted_at  TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    created_by  INTEGER REFERENCES users(id),
    updated_at  TEXT,
    updated_by  INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS processes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    regulatory_scope TEXT NOT NULL CHECK(regulatory_scope IN ('L262','L272','CSRD','Taxonomy')),
    description     TEXT,
    is_deleted      INTEGER DEFAULT 0,
    deleted_at      TEXT,
    created_at      TEXT DEFAULT (datetime('now')),
    created_by      INTEGER REFERENCES users(id),
    updated_at      TEXT,
    updated_by      INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS sub_processes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id  INTEGER NOT NULL REFERENCES processes(id),
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT,
    is_deleted  INTEGER DEFAULT 0,
    deleted_at  TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    created_by  INTEGER REFERENCES users(id),
    updated_at  TEXT,
    updated_by  INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS activities (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    sub_process_id  INTEGER NOT NULL REFERENCES sub_processes(id),
    code            TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    description     TEXT,
    is_deleted      INTEGER DEFAULT 0,
    deleted_at      TEXT,
    created_at      TEXT DEFAULT (datetime('now')),
    created_by      INTEGER REFERENCES users(id),
    updated_at      TEXT,
    updated_by      INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS objectives (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT,
    is_deleted  INTEGER DEFAULT 0,
    deleted_at  TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    created_by  INTEGER REFERENCES users(id),
    updated_at  TEXT,
    updated_by  INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS risks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    objective_id INTEGER REFERENCES objectives(id),
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT,
    type        TEXT,
    is_deleted  INTEGER DEFAULT 0,
    deleted_at  TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    created_by  INTEGER REFERENCES users(id),
    updated_at  TEXT,
    updated_by  INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS controls (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    code                TEXT NOT NULL UNIQUE,
    name                TEXT NOT NULL,
    description         TEXT,
    frequency           TEXT NOT NULL CHECK(frequency IN ('Daily','Weekly','Decade','Monthly','Quarterly','SemiAnnual','Annual')),
    owner_id            INTEGER REFERENCES users(id),
    annex_id            INTEGER REFERENCES users(id),
    risk_id             INTEGER REFERENCES risks(id),
    activity_id         INTEGER REFERENCES activities(id),
    is_deleted          INTEGER DEFAULT 0,
    deleted_at          TEXT,
    created_at          TEXT DEFAULT (datetime('now')),
    created_by          INTEGER REFERENCES users(id),
    updated_at          TEXT,
    updated_by          INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS procedures (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    description   TEXT,
    file_path     TEXT,
    original_name TEXT,
    is_deleted    INTEGER DEFAULT 0,
    deleted_at    TEXT,
    created_at    TEXT DEFAULT (datetime('now')),
    created_by    INTEGER REFERENCES users(id),
    updated_at    TEXT,
    updated_by    INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS control_risks (
    control_id  INTEGER NOT NULL REFERENCES controls(id),
    risk_id     INTEGER NOT NULL REFERENCES risks(id),
    PRIMARY KEY (control_id, risk_id)
);

CREATE TABLE IF NOT EXISTS control_procedures (
    control_id    INTEGER NOT NULL REFERENCES controls(id),
    procedure_id  INTEGER NOT NULL REFERENCES procedures(id),
    PRIMARY KEY (control_id, procedure_id)
);

CREATE TABLE IF NOT EXISTS control_processes (
    control_id  INTEGER NOT NULL REFERENCES controls(id),
    process_id  INTEGER NOT NULL REFERENCES processes(id),
    PRIMARY KEY (control_id, process_id)
);

-- ─────────────────────────────────────────────
-- RCA MATRIX
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS rca_matrix_entries (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    scope           TEXT NOT NULL CHECK(scope IN ('L262','L272','CSRD','Taxonomy')),
    legal_entity_id INTEGER NOT NULL REFERENCES legal_entities(id),
    control_id      INTEGER NOT NULL REFERENCES controls(id),
    is_enabled      INTEGER DEFAULT 1,
    created_at      TEXT DEFAULT (datetime('now')),
    created_by      INTEGER REFERENCES users(id),
    updated_at      TEXT,
    updated_by      INTEGER REFERENCES users(id),
    UNIQUE(scope, legal_entity_id, control_id)
);

-- ─────────────────────────────────────────────
-- CAMPAIGN TABLES
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS campaigns (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    scope           TEXT NOT NULL CHECK(scope IN ('L262','L272','CSRD','Taxonomy')),
    start_date      TEXT NOT NULL,
    end_date        TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'Draft' CHECK(status IN ('Draft','Active','Closed')),
    description     TEXT,
    is_deleted      INTEGER DEFAULT 0,
    deleted_at      TEXT,
    created_at      TEXT DEFAULT (datetime('now')),
    created_by      INTEGER REFERENCES users(id),
    updated_at      TEXT,
    updated_by      INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS campaign_controls (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id     INTEGER NOT NULL REFERENCES campaigns(id),
    control_id      INTEGER NOT NULL REFERENCES controls(id),
    legal_entity_id INTEGER NOT NULL REFERENCES legal_entities(id),
    status          TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','InProgress','Validating','Closed')),
    assigned_to     INTEGER REFERENCES users(id),
    created_at      TEXT DEFAULT (datetime('now')),
    created_by      INTEGER REFERENCES users(id),
    updated_at      TEXT,
    updated_by      INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS control_occurrences (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_control_id INTEGER NOT NULL REFERENCES campaign_controls(id),
    period_start        TEXT NOT NULL,
    period_end          TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','InProgress','Validating','Closed')),
    outcome             TEXT CHECK(outcome IN ('OK','KO','NotProvided')),
    notes               TEXT,
    submitted_at        TEXT,
    submitted_by        INTEGER REFERENCES users(id),
    created_at          TEXT DEFAULT (datetime('now')),
    created_by          INTEGER REFERENCES users(id),
    updated_at          TEXT,
    updated_by          INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS evidence_files (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    occurrence_id       INTEGER NOT NULL REFERENCES control_occurrences(id),
    file_uuid           TEXT NOT NULL UNIQUE,
    original_name       TEXT NOT NULL,
    file_path           TEXT NOT NULL,
    file_size           INTEGER,
    mime_type           TEXT,
    uploaded_at         TEXT DEFAULT (datetime('now')),
    uploaded_by         INTEGER REFERENCES users(id),
    created_at          TEXT DEFAULT (datetime('now')),
    created_by          INTEGER REFERENCES users(id),
    updated_at          TEXT,
    updated_by          INTEGER REFERENCES users(id)
);

-- ─────────────────────────────────────────────
-- VALIDATION TABLES
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS control_validations (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_control_id INTEGER NOT NULL REFERENCES campaign_controls(id),
    validator_id        INTEGER REFERENCES users(id),
    taken_charge_at     TEXT,
    efficacy_rating     TEXT CHECK(efficacy_rating IN ('Effective','PartiallyEffective','PartiallyIneffective','Ineffective','InProgress','NotApplicable')),
    final_notes         TEXT,
    validated_at        TEXT,
    created_at          TEXT DEFAULT (datetime('now')),
    created_by          INTEGER REFERENCES users(id),
    updated_at          TEXT,
    updated_by          INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS occurrence_validations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    occurrence_id   INTEGER NOT NULL REFERENCES control_occurrences(id),
    validator_id    INTEGER REFERENCES users(id),
    outcome         TEXT CHECK(outcome IN ('OK','KO','NotProvided')),
    notes           TEXT,
    validated_at    TEXT,
    created_at      TEXT DEFAULT (datetime('now')),
    created_by      INTEGER REFERENCES users(id),
    updated_at      TEXT,
    updated_by      INTEGER REFERENCES users(id)
);

-- ─────────────────────────────────────────────
-- GAP TABLES
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS gaps (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_control_id INTEGER NOT NULL REFERENCES campaign_controls(id),
    title               TEXT NOT NULL,
    description         TEXT,
    status              TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','InProgress','Closed')),
    opened_by           INTEGER REFERENCES users(id),
    opened_at           TEXT DEFAULT (datetime('now')),
    closed_by           INTEGER REFERENCES users(id),
    closed_at           TEXT,
    mitigation_plan     TEXT,
    mitigation_deadline TEXT,
    is_deleted          INTEGER DEFAULT 0,
    deleted_at          TEXT,
    created_at          TEXT DEFAULT (datetime('now')),
    created_by          INTEGER REFERENCES users(id),
    updated_at          TEXT,
    updated_by          INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS mitigation_actions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    gap_id      INTEGER NOT NULL REFERENCES gaps(id),
    title       TEXT NOT NULL,
    description TEXT,
    due_date    TEXT,
    owner_id    INTEGER REFERENCES users(id),
    status      TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','InProgress','Closed')),
    closed_at   TEXT,
    is_deleted  INTEGER DEFAULT 0,
    deleted_at  TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    created_by  INTEGER REFERENCES users(id),
    updated_at  TEXT,
    updated_by  INTEGER REFERENCES users(id)
);

-- ─────────────────────────────────────────────
-- ALERT TABLES
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS alert_configs (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_control_id INTEGER NOT NULL REFERENCES campaign_controls(id),
    threshold_date      TEXT NOT NULL,
    is_active           INTEGER DEFAULT 1,
    created_at          TEXT DEFAULT (datetime('now')),
    created_by          INTEGER REFERENCES users(id),
    updated_at          TEXT,
    updated_by          INTEGER REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS alert_logs (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_control_id INTEGER NOT NULL REFERENCES campaign_controls(id),
    alert_type          TEXT NOT NULL,
    message             TEXT,
    sent_at             TEXT DEFAULT (datetime('now')),
    created_at          TEXT DEFAULT (datetime('now')),
    created_by          INTEGER REFERENCES users(id),
    updated_at          TEXT,
    updated_by          INTEGER REFERENCES users(id)
);

-- ─────────────────────────────────────────────
-- AUDIT LOG
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS audit_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name  TEXT NOT NULL,
    record_id   INTEGER,
    action      TEXT NOT NULL CHECK(action IN ('INSERT','UPDATE','DELETE')),
    changed_by  INTEGER REFERENCES users(id),
    changed_at  TEXT DEFAULT (datetime('now')),
    old_value   TEXT,
    new_value   TEXT
);
