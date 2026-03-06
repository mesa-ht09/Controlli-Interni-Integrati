# CLAUDE CODE — DEVELOPMENT PROMPT
## PROCOMP GRC: Internal Controls Management Module
### Banca Mediolanum SPA

---

## MISSION

You are building **PROCOMP**, a web-based GRC (Governance, Risk & Compliance) internal controls management application. The client is **Banca Mediolanum SPA**. The full business requirements are in `TECHNICAL_SPEC.md`. Read it before writing any code.

---

## TECH STACK

```
Frontend + Backend: Python (Streamlit)
Database:           SQLite (dev) / PostgreSQL (prod)
File storage:       Local filesystem / configurable path
```

Single-file entry point: `streamlit_app.py`

---

## PROJECT STRUCTURE

```
/
  streamlit_app.py       ← main entry point, page routing
  /pages
    setup.py             ← master data CRUD + RCA matrix
    campaigns.py         ← campaign creation + tree view
    controls.py          ← control reporting (Control Owner)
    validation.py        ← control validation (UACEF)
    gaps.py              ← gap management
    reports.py           ← reporting module
    admin.py             ← user management + audit log
  /db
    schema.sql           ← full DDL
    seed.sql             ← sample data
    database.py          ← connection helpers + query functions
  /services
    campaign_service.py  ← campaign tree generation logic
    alert_service.py     ← alert threshold calculations
    report_service.py    ← report queries
  /uploads               ← evidence file storage
  requirements.txt
```

---

## STEP-BY-STEP IMPLEMENTATION PLAN

---

### STEP 1 — Database Schema (`db/schema.sql`)

Create all tables in SQL. Use SQLite syntax (INTEGER PRIMARY KEY, TEXT, REAL, BLOB).

**Enums as TEXT columns with CHECK constraints:**
```sql
-- RegulatoryScope: 'L262', 'L272', 'CSRD', 'Taxonomy'
-- ControlFrequency: 'Daily', 'Weekly', 'Decade', 'Monthly', 'Quarterly', 'SemiAnnual', 'Annual'
-- ControlStatus: 'Open', 'InProgress', 'Validating', 'Closed'
-- OccurrenceOutcome: 'OK', 'KO', 'NotProvided'
-- EfficacyRating: 'Effective', 'PartiallyEffective', 'PartiallyIneffective', 'Ineffective', 'InProgress', 'NotApplicable'
-- GapStatus: 'Open', 'InProgress', 'Closed'
-- UserRole: 'UACEF', 'ControlOwner', 'ControlAnnex', 'Admin'
-- CampaignStatus: 'Draft', 'Active', 'Closed'
```

**Tables to create:**
```
users
legal_entities
processes
sub_processes
activities
objectives
risks
controls
rca_matrix_entries          ← UNIQUE(scope, legal_entity_id, control_id)
campaigns
campaign_controls
control_occurrences
evidence_files
control_validations
occurrence_validations
gaps
mitigation_actions
alert_configs
alert_logs
audit_logs
```

**Standard columns on all tables:**
```sql
created_at  TEXT DEFAULT (datetime('now')),
created_by  INTEGER REFERENCES users(id),
updated_at  TEXT,
updated_by  INTEGER REFERENCES users(id)
```

**Soft delete on master data tables:**
```sql
is_deleted  INTEGER DEFAULT 0,
deleted_at  TEXT
```

---

### STEP 2 — Database Helpers (`db/database.py`)

```python
import sqlite3, os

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
    ...
```

---

### STEP 3 — Seed Data (`db/seed.sql`)

Insert sample data:
- 3 users: one per role (UACEF, ControlOwner, Admin)
- 3 LegalEntities (Mediolanum group companies)
- Sample processes per regulatory scope
- Sample controls with different frequencies
- One campaign in `Active` status with campaign controls and occurrences

---

### STEP 4 — Services

**`services/campaign_service.py` — Campaign tree generation:**
```python
def create_campaign(campaign_id: int):
    """
    1. Query rca_matrix_entries where scope=campaign.scope AND is_enabled=1
    2. For each control, create campaign_controls record
    3. Calculate expected occurrences based on frequency + campaign date range
    4. Create control_occurrences for each period
    5. Create alert_configs per control based on frequency rules
    """

def get_campaign_tree(campaign_id: int) -> dict:
    """Return nested dict: LegalEntity → Process → Control → Occurrences"""

def get_campaign_monitoring(campaign_id: int, filters: dict) -> list:
    """Return flat list of campaign controls with status + progress metrics"""
```

**`services/alert_service.py` — Alert thresholds:**
```python
def get_alert_threshold_date(frequency: str, period_end_date: str) -> str:
    """
    Daily/Weekly/Decade/Monthly → day 10 of next month
    Quarterly/SemiAnnual/Annual → day 10 of month after period end
    Returns ISO date string.
    """

def process_scheduled_alerts():
    """Check all active campaign controls. Send alert if past threshold and occurrence not submitted."""

def get_pending_alerts() -> list:
    """Return list of overdue occurrences."""
```

**`services/report_service.py`:**
```python
def get_historical_report(campaign_id: int, filters: dict) -> list
def get_open_session_report(campaign_id: int) -> list
def get_fact_table(query: dict) -> list
```

---

### STEP 5 — Streamlit App (`streamlit_app.py`)

```python
import streamlit as st
from db.database import init_db

init_db()

st.set_page_config(page_title="PROCOMP GRC", layout="wide")

# Simple session-based auth
if "user" not in st.session_state:
    # Show login form
    ...
else:
    # Show sidebar navigation based on user role
    ...
```

**Pages (in `/pages/`):**

| File | Description |
|---|---|
| `setup.py` | Tabbed interface: Legal Entities, Processes, Controls, RCA Matrix |
| `campaigns.py` | Campaign list, create form, tree view, monitoring dashboard |
| `controls.py` | Control Owner: occurrence list + submission form + evidence upload |
| `validation.py` | UACEF: validation queue + occurrence review + final validation |
| `gaps.py` | Gap list, open gap form, mitigation actions |
| `reports.py` | Historical report, open session report, CSV export |
| `admin.py` | User management, audit log viewer |

**Key UI patterns to use:**
- `st.tabs()` for tabbed views
- `st.dataframe()` / `st.data_editor()` for grids
- `st.form()` for all data entry
- `st.sidebar` for navigation + user info
- `st.file_uploader()` for evidence files (allowed: pdf, xlsx, docx, png, jpg, jpeg; max 20MB)
- `st.metric()` for KPI cards on dashboards
- `st.expander()` for collapsible tree nodes

---

### STEP 6 — Authentication

No Azure AD. Use simple username/password stored in `users` table (password hashed with `bcrypt`).

```python
# In streamlit_app.py
import bcrypt

def login(username, password):
    user = fetchone("SELECT * FROM users WHERE username=? AND is_deleted=0", (username,))
    if user and bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
        st.session_state["user"] = dict(user)
        return True
    return False
```

Role-based page access: check `st.session_state["user"]["role"]` at the top of each page and `st.stop()` if unauthorized.

---

### STEP 7 — File Evidence

```python
import os, uuid

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")

def save_evidence(uploaded_file, occurrence_id: int, uploaded_by: int) -> int:
    """Save file to UPLOAD_DIR, insert record into evidence_files, return file id."""
    file_id = str(uuid.uuid4())
    path = os.path.join(UPLOAD_DIR, file_id + "_" + uploaded_file.name)
    with open(path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    # insert into evidence_files ...
    return file_id
```

---

### STEP 8 — Configuration

**`requirements.txt`:**
```
streamlit>=1.35
bcrypt>=4.0
pandas>=2.0
plotly>=5.0
```

**`.env` (optional):**
```
DB_PATH=procomp.db
UPLOAD_DIR=uploads
```

---

## KEY BUSINESS RULES

- A `campaign_control` moves to `Validating` only when all its `control_occurrences` have a linked `occurrence_validations` record.
- A `gap` can only be opened on a `campaign_control` with status `Validating` or `Closed`.
- Alert threshold: Daily/Weekly/Decade/Monthly → day 10 of next month; Quarterly/SemiAnnual/Annual → day 10 of month after period end.
- File uploads: whitelist extensions `[pdf, xlsx, docx, png, jpg, jpeg]`, max 20MB.
- All write operations insert a row into `audit_logs` (table_name, record_id, action, changed_by, changed_at, old_value JSON, new_value JSON).

---

## PRIORITY DELIVERY ORDER

1. **MVP 1**: DB schema + seed + auth + setup pages (master data + RCA matrix)
2. **MVP 2**: Campaign creation + tree view + basic control listing
3. **MVP 3**: Control reporting (occurrence submission + evidence upload)
4. **MVP 4**: Control validation workflow
5. **MVP 5**: Gap management + mitigation actions
6. **MVP 6**: Alert logic (threshold check + in-app notifications)
7. **MVP 7**: Reporting module (historical, open session, CSV export)
8. **MVP 8**: Campaign monitoring dashboard (charts with Plotly)

---

## GETTING STARTED

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

On first run, `init_db()` creates the database, applies `schema.sql`, and runs `seed.sql`.

---

## HOW TO IMPLEMENT — AGENT EXECUTION RULES

### Use Planning Mode for Every MVP

Before writing any code for an MVP, **enter planning mode** (`/plan` or `Shift+Tab` twice in Claude Code). In planning mode:
1. List every file you will create or modify.
2. Write the function signatures you will implement.
3. Identify every SQL query you will need.
4. Exit planning mode only after the plan is confirmed.

Do not write code during planning mode.

---

### Anti-Overthinking Rules

- **One file at a time.** Complete and save one file before moving to the next. Never hold multiple files in context simultaneously.
- **No speculative code.** Only implement what the current MVP step requires. Do not add functions "for future use".
- **No abstractions before use.** If a helper is only used once, inline it. Extract only when used in 3+ places.
- **No defensive code for internal paths.** Only validate at the boundary (form inputs, file uploads). Trust your own functions.

---

### Anti-Max-Token Rules

Break each MVP into **atomic tasks**. Each task must fit in a single response. Never generate more than one complete file per response.

**Task sizing rules:**
- SQL schema: one table group per response (master data tables / campaign tables / audit tables)
- Python service: one function at a time for complex logic; group only trivial getters
- Streamlit page: one tab or one form per response
- Never generate `schema.sql` and `seed.sql` in the same response

**If a file exceeds ~150 lines, split the response:**
- Stop at a logical boundary (end of a function, end of a section).
- Output a `# CONTINUE` comment at the cut point.
- In the next response, continue from that exact point.

---

### Step-by-Step Execution Order

Follow this exact sequence. Do not start a step until the previous step produces working, runnable code.

#### Phase 0 — Scaffold (do first, before any MVP)
1. Create `requirements.txt`
2. Create `db/schema.sql` — master data tables only (`users`, `legal_entities`, `processes`, `sub_processes`, `activities`, `objectives`, `risks`, `controls`)
3. Create `db/schema.sql` — campaign + occurrence tables (`rca_matrix_entries`, `campaigns`, `campaign_controls`, `control_occurrences`, `evidence_files`)
4. Create `db/schema.sql` — validation + gap + audit tables (`control_validations`, `occurrence_validations`, `gaps`, `mitigation_actions`, `alert_configs`, `alert_logs`, `audit_logs`)
5. Create `db/seed.sql`
6. Create `db/database.py` (`get_conn`, `execute`, `fetchall`, `fetchone`, `init_db`)
7. Create `streamlit_app.py` — login form + session check only, no pages yet

Verify: `streamlit run streamlit_app.py` shows the login form.

#### Phase 1 — MVP 1: Auth + Setup
1. Implement login logic in `streamlit_app.py` (bcrypt check, `st.session_state["user"]`)
2. Implement sidebar navigation with role-based links
3. Create `pages/setup.py` — Legal Entities tab (list + add/edit form)
4. Create `pages/setup.py` — Processes tab
5. Create `pages/setup.py` — Controls tab
6. Create `pages/setup.py` — RCA Matrix tab (enable/disable entries per scope)
7. Create `pages/admin.py` — User management tab

Verify: Can log in, navigate to Setup, add a Legal Entity, enable a control in RCA matrix.

#### Phase 2 — MVP 2: Campaigns
1. Create `services/campaign_service.py` — `get_campaign_tree()` only
2. Create `services/campaign_service.py` — `create_campaign()` (occurrence generation logic)
3. Create `pages/campaigns.py` — campaign list view
4. Create `pages/campaigns.py` — campaign creation form
5. Create `pages/campaigns.py` — campaign tree view using `st.expander()`

Verify: Can create a campaign, see the tree with controls and occurrences.

#### Phase 3 — MVP 3: Control Reporting
1. Create `pages/controls.py` — occurrence list for current user's controls
2. Create `pages/controls.py` — occurrence submission form
3. Implement `save_evidence()` in `streamlit_app.py` or a dedicated `services/file_service.py`
4. Create `pages/controls.py` — evidence upload section inside occurrence form

Verify: Control Owner can submit an occurrence and upload a PDF.

#### Phase 4 — MVP 4: Validation
1. Create `pages/validation.py` — validation queue (list of controls in Validating status)
2. Create `pages/validation.py` — take charge action
3. Create `pages/validation.py` — per-occurrence validation form (outcome + note)
4. Create `pages/validation.py` — final validation form (efficacy rating + status update)

Verify: UACEF can take charge of a control, validate all occurrences, finalize with an efficacy rating.

#### Phase 5 — MVP 5: Gaps
1. Create `pages/gaps.py` — gap list
2. Create `pages/gaps.py` — open gap form (only available on Validating/Closed controls)
3. Create `pages/gaps.py` — mitigation action list + add form
4. Create `pages/gaps.py` — close gap action

Verify: Can open a gap, add a mitigation action, close the gap.

#### Phase 6 — MVP 6: Alerts
1. Create `services/alert_service.py` — `get_alert_threshold_date()`
2. Create `services/alert_service.py` — `get_pending_alerts()`
3. Create `services/alert_service.py` — `process_scheduled_alerts()`
4. Add alert banner in `streamlit_app.py` sidebar showing overdue occurrence count

Verify: Overdue occurrences appear in the sidebar alert count.

#### Phase 7 — MVP 7: Reports
1. Create `services/report_service.py` — `get_historical_report()`
2. Create `services/report_service.py` — `get_open_session_report()`
3. Create `pages/reports.py` — historical report table with filters + CSV export
4. Create `pages/reports.py` — open session report table

Verify: Can view a filtered report and download it as CSV.

#### Phase 8 — MVP 8: Monitoring Dashboard
1. Add Plotly bar chart of control statuses to `pages/campaigns.py` monitoring view
2. Add `st.metric()` KPI row (total controls, % closed, % with gaps)
3. Add audit log viewer tab to `pages/admin.py`

Verify: Campaign monitoring page shows charts and KPIs.

---

### Verification Checkpoint Format

After each phase, confirm:
```
[ ] App starts without errors
[ ] No Python exceptions in terminal
[ ] Role-based access blocks unauthorized users
[ ] Data written to DB is readable on next page load
```

If any checkpoint fails, fix it before proceeding to the next phase.

---

## REFERENCE DOCUMENT

Full business requirements are in `TECHNICAL_SPEC.md`. Read it before implementing any business logic.

---

*End of prompt — build the PROCOMP GRC platform.*
