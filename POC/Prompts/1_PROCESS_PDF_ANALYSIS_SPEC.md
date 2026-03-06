# Process PDF Analysis — Implementation Specification

## Feature: PDF Upload + AI Risk & Control Extraction for Processes

### Overview

In the **Setup → Processi** tab, each process row in the table should allow the user to upload a PDF document (e.g. a process description, procedure manual, or regulatory framework document). The application will:

1. Store the uploaded PDF file on disk and record its metadata in the database.
2. Use **docling** to convert the PDF to a structured Markdown string.
3. Pass the Markdown to a **Claude LLM** with a dedicated extraction prompt.
4. Parse the structured JSON response from the LLM.
5. Persist the extracted risks and controls back to the `processes` table.
6. Display the two new columns — **`extracted_risks`** and **`extracted_controls`** — in the processes data table.

---

## 1. Database Changes (`db/schema.sql`)

### 1.1 Alter `processes` table

Add the following columns to the `processes` table definition:

```sql
-- New columns to add to the processes table
doc_file_uuid       TEXT,                        -- UUID of the uploaded source PDF
doc_file_path       TEXT,                        -- Absolute path to the stored PDF
doc_original_name   TEXT,                        -- Original filename as uploaded
doc_markdown        TEXT,                        -- Full markdown extracted by docling
extracted_risks     TEXT,                        -- JSON array string of extracted risks
extracted_controls  TEXT,                        -- JSON array string of extracted controls
extraction_status   TEXT DEFAULT 'none'          -- 'none' | 'pending' | 'done' | 'error'
  CHECK(extraction_status IN ('none','pending','done','error')),
extraction_error    TEXT,                        -- Last error message if extraction failed
extracted_at        TEXT                         -- ISO datetime of last successful extraction
```

In SQLite this must be done via `ALTER TABLE` migration statements (one per column), added to a new migration block at the bottom of `schema.sql` inside `init_db()` or in a dedicated `db/migrations.py` file:

```sql
ALTER TABLE processes ADD COLUMN doc_file_uuid     TEXT;
ALTER TABLE processes ADD COLUMN doc_file_path     TEXT;
ALTER TABLE processes ADD COLUMN doc_original_name TEXT;
ALTER TABLE processes ADD COLUMN doc_markdown      TEXT;
ALTER TABLE processes ADD COLUMN extracted_risks   TEXT;
ALTER TABLE processes ADD COLUMN extracted_controls TEXT;
ALTER TABLE processes ADD COLUMN extraction_status TEXT DEFAULT 'none';
ALTER TABLE processes ADD COLUMN extraction_error  TEXT;
ALTER TABLE processes ADD COLUMN extracted_at      TEXT;
```

### 1.2 Migration helper in `db/database.py`

Add a `migrate_db()` function that wraps each `ALTER TABLE` in a `try/except` so re-runs are idempotent (SQLite raises `OperationalError: duplicate column name` on repeated `ALTER`):

```python
def migrate_db():
    migrations = [
        "ALTER TABLE processes ADD COLUMN doc_file_uuid TEXT",
        "ALTER TABLE processes ADD COLUMN doc_file_path TEXT",
        "ALTER TABLE processes ADD COLUMN doc_original_name TEXT",
        "ALTER TABLE processes ADD COLUMN doc_markdown TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_risks TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_controls TEXT",
        "ALTER TABLE processes ADD COLUMN extraction_status TEXT DEFAULT 'none'",
        "ALTER TABLE processes ADD COLUMN extraction_error TEXT",
        "ALTER TABLE processes ADD COLUMN extracted_at TEXT",
    ]
    for sql in migrations:
        try:
            execute(sql)
        except Exception:
            pass  # column already exists
```

Call `migrate_db()` immediately after `init_db()` in `streamlit_app.py`.

---

## 2. New Service File (`services/process_analysis_service.py`)

Create a new file containing three functions:

### 2.1 `extract_markdown_from_pdf(file_path: str) -> str`

Uses **docling** (`pip install docling`) to convert a PDF to Markdown:

```python
from docling.document_converter import DocumentConverter

def extract_markdown_from_pdf(file_path: str) -> str:
    converter = DocumentConverter()
    result = converter.convert(file_path)
    return result.document.export_to_markdown()
```

### 2.2 `analyze_process_document(markdown_text: str) -> dict`

Calls the Claude API (via `anthropic` SDK) with the extraction prompt defined in Section 4. Returns a parsed dict with keys `"risks"` and `"controls"`.

```python
import anthropic, json

def analyze_process_document(markdown_text: str) -> dict:
    client = anthropic.Anthropic()   # reads ANTHROPIC_API_KEY from env
    prompt = _build_extraction_prompt(markdown_text)
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = message.content[0].text
    # Strip markdown fences if present
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(raw)
```

### 2.3 `run_process_analysis(process_id: int, user_id: int)`

Orchestrates the full pipeline: read file path → call docling → call LLM → persist results.

```python
from datetime import datetime
from db.database import fetchone, execute, audit_log

def run_process_analysis(process_id: int, user_id: int):
    proc = fetchone("SELECT * FROM processes WHERE id=?", (process_id,))
    if not proc or not proc["doc_file_path"]:
        raise ValueError("No PDF uploaded for this process.")

    # Mark as pending
    execute(
        "UPDATE processes SET extraction_status='pending', updated_at=?, updated_by=? WHERE id=?",
        (datetime.now().isoformat(), user_id, process_id),
    )

    try:
        markdown = extract_markdown_from_pdf(proc["doc_file_path"])
        result = analyze_process_document(markdown)

        execute(
            """UPDATE processes
               SET doc_markdown=?, extracted_risks=?, extracted_controls=?,
                   extraction_status='done', extraction_error=NULL, extracted_at=?,
                   updated_at=?, updated_by=?
               WHERE id=?""",
            (
                markdown,
                json.dumps(result.get("risks", []), ensure_ascii=False),
                json.dumps(result.get("controls", []), ensure_ascii=False),
                datetime.now().isoformat(),
                datetime.now().isoformat(),
                user_id,
                process_id,
            ),
        )
        audit_log("processes", process_id, "UPDATE", user_id,
                  new_value={"extraction_status": "done",
                             "risks_count": len(result.get("risks", [])),
                             "controls_count": len(result.get("controls", []))})
    except Exception as e:
        execute(
            "UPDATE processes SET extraction_status='error', extraction_error=?, updated_at=?, updated_by=? WHERE id=?",
            (str(e), datetime.now().isoformat(), user_id, process_id),
        )
        raise
```

---

## 3. Changes to `pages/setup.py` — `_processes_tab` function

### 3.1 Rewrite `_processes_tab`

The current function shows a static `st.dataframe` with columns `["id", "code", "name", "regulatory_scope"]`. Replace it with a richer per-row expander layout that:

- Shows the summary table at the top (adding `extraction_status` column).
- Below the table, renders one `st.expander` per process containing:
  - Current metadata (code, name, scope, description).
  - **PDF upload widget** + a "Analyze" button.
  - Status badge for the extraction pipeline.
  - Rendered `extracted_risks` and `extracted_controls` columns (parsed from stored JSON).

### 3.2 Updated `_processes_tab` — full replacement

```python
def _processes_tab(user):
    import json
    import pandas as pd
    st.subheader("Processi")

    rows = fetchall("SELECT * FROM processes WHERE is_deleted=0 ORDER BY code")

    # ── Summary table ──────────────────────────────────────────────
    if rows:
        def _risks_summary(r):
            if not r["extracted_risks"]:
                return "—"
            items = json.loads(r["extracted_risks"])
            return f"{len(items)} rischi" if items else "—"

        def _controls_summary(r):
            if not r["extracted_controls"]:
                return "—"
            items = json.loads(r["extracted_controls"])
            return f"{len(items)} controlli" if items else "—"

        display = []
        for r in rows:
            display.append({
                "ID": r["id"],
                "Codice": r["code"],
                "Nome": r["name"],
                "Scope": r["regulatory_scope"],
                "Documento": r["doc_original_name"] or "—",
                "Stato analisi": r["extraction_status"] or "none",
                "Rischi estratti": _risks_summary(r),
                "Controlli estratti": _controls_summary(r),
            })
        st.dataframe(pd.DataFrame(display), use_container_width=True, hide_index=True)
    else:
        st.info("Nessun processo presente.")

    # ── Per-process detail expanders ───────────────────────────────
    for row in (rows or []):
        with st.expander(f"📄 {row['code']} — {row['name']}"):
            _process_detail_panel(row, user)

    # ── Add new process form ────────────────────────────────────────
    with st.expander("➕ Aggiungi Processo"):
        # ... (existing add-process form, unchanged)
```

### 3.3 New helper `_process_detail_panel(row, user)`

Add this function to `pages/setup.py`. It handles the PDF upload, triggers analysis, and renders results.

```python
def _process_detail_panel(row, user):
    import json
    from services.process_analysis_service import run_process_analysis

    proc_id = row["id"]
    status = row["extraction_status"] or "none"

    # Status badge
    badge_map = {
        "none": "⬜ Non analizzato",
        "pending": "🔄 Analisi in corso...",
        "done": "✅ Analizzato",
        "error": "❌ Errore",
    }
    st.caption(badge_map.get(status, status))
    if status == "error" and row["extraction_error"]:
        st.error(f"Errore: {row['extraction_error']}")

    # ── PDF Upload section ──────────────────────────────────────────
    st.markdown("**Carica documento di processo (PDF)**")
    uploaded = st.file_uploader(
        "Seleziona PDF",
        type=["pdf"],
        key=f"proc_pdf_{proc_id}",
        help="Caricare il documento descrittivo del processo. docling estrarrà il testo e l'LLM identificherà rischi e controlli.",
    )

    col_upload, col_analyze = st.columns([2, 1])

    # Save uploaded file
    if uploaded is not None:
        if col_upload.button("💾 Salva PDF", key=f"save_pdf_{proc_id}"):
            import uuid, os
            from streamlit_app import UPLOAD_DIR
            file_uuid = str(uuid.uuid4())
            file_path = os.path.join(UPLOAD_DIR, f"{file_uuid}_{uploaded.name}")
            with open(file_path, "wb") as f:
                f.write(uploaded.getbuffer())
            from datetime import datetime
            execute(
                """UPDATE processes
                   SET doc_file_uuid=?, doc_file_path=?, doc_original_name=?,
                       extraction_status='none', extracted_risks=NULL, extracted_controls=NULL,
                       doc_markdown=NULL, extracted_at=NULL,
                       updated_at=?, updated_by=?
                   WHERE id=?""",
                (file_uuid, file_path, uploaded.name,
                 datetime.now().isoformat(), user["id"], proc_id),
            )
            audit_log("processes", proc_id, "UPDATE", user["id"],
                      new_value={"doc_original_name": uploaded.name})
            st.success(f"PDF salvato: {uploaded.name}")
            st.rerun()

    # Show current file info
    if row["doc_original_name"]:
        st.caption(f"📎 File corrente: **{row['doc_original_name']}**")

    # Trigger analysis button
    can_analyze = bool(row["doc_file_path"]) and status not in ("pending",)
    if col_analyze.button(
        "🤖 Analizza con AI",
        key=f"analyze_{proc_id}",
        disabled=not can_analyze,
        help="Estrae il testo dal PDF con docling e invia all'LLM per identificare rischi e controlli.",
    ):
        with st.spinner("Analisi in corso..."):
            try:
                run_process_analysis(proc_id, user["id"])
                st.success("Analisi completata.")
                st.rerun()
            except Exception as e:
                st.error(f"Errore durante l'analisi: {e}")

    # ── Results section ─────────────────────────────────────────────
    if status == "done":
        st.markdown("---")
        col_r, col_c = st.columns(2)

        # Risks column
        with col_r:
            st.markdown("#### ⚠️ Rischi identificati")
            risks_raw = row["extracted_risks"]
            if risks_raw:
                risks = json.loads(risks_raw)
                for i, risk in enumerate(risks, 1):
                    with st.container(border=True):
                        st.markdown(f"**{i}. {risk['name']}**")
                        if risk.get("description"):
                            st.caption(risk["description"])
                        if risk.get("severity"):
                            st.caption(f"Severità: `{risk['severity']}`")
            else:
                st.info("Nessun rischio estratto.")

        # Controls column
        with col_c:
            st.markdown("#### 🎛️ Controlli suggeriti")
            controls_raw = row["extracted_controls"]
            if controls_raw:
                controls = json.loads(controls_raw)
                for i, ctrl in enumerate(controls, 1):
                    with st.container(border=True):
                        st.markdown(f"**{i}. {ctrl['name']}**")
                        if ctrl.get("description"):
                            st.caption(ctrl["description"])
                        if ctrl.get("frequency"):
                            st.caption(f"Frequenza suggerita: `{ctrl['frequency']}`")
                        if ctrl.get("control_type"):
                            st.caption(f"Tipo: `{ctrl['control_type']}`")
            else:
                st.info("Nessun controllo estratto.")

        # Optional: show raw markdown in expander
        if row["doc_markdown"]:
            with st.expander("📃 Markdown estratto dal PDF"):
                st.markdown(row["doc_markdown"][:5000] +
                            ("\n\n_[troncato...]_" if len(row["doc_markdown"]) > 5000 else ""))
```

---

## 4. LLM Extraction Prompt

### 4.1 Prompt function `_build_extraction_prompt(markdown_text: str) -> str`

Add this function inside `services/process_analysis_service.py`:

```python
def _build_extraction_prompt(markdown_text: str) -> str:
    return f"""You are a GRC (Governance, Risk & Compliance) expert specializing in internal controls for regulated financial institutions. You have deep knowledge of Italian regulatory frameworks: Legge 262/2005 (L262), D.Lgs 231/2001, AML/KYC regulations (L272), CSRD sustainability reporting, and EU Taxonomy.

## TASK

Analyze the following process description document (converted from PDF to Markdown) and extract:
1. **Risks** — operational, regulatory, financial, and reputational risks inherent in this process.
2. **Controls** — specific internal control activities that are explicitly described or clearly implied by the text as being required to mitigate the identified risks.

## EXTRACTION RULES

### For RISKS:
- Extract only risks that are explicitly mentioned OR directly inferable from the process activities described.
- Do NOT invent generic risks not grounded in the document text.
- For each risk provide:
  - `name`: short risk label (max 10 words), in the same language as the document
  - `description`: one-sentence explanation grounded in the document text
  - `severity`: one of `"High"` / `"Medium"` / `"Low"` — assess based on regulatory context and language signals (e.g. "critico", "obbligatorio", "sanzione")
  - `risk_type`: one of `"Operational"` / `"Regulatory"` / `"Financial"` / `"Reputational"` / `"IT"` / `"Fraud"`
  - `source_excerpt`: a short verbatim or near-verbatim quote from the document that supports this risk (max 30 words)

### For CONTROLS:
- Extract only control activities that are explicitly described as duties, checks, verifications, approvals, or reconciliations within the document.
- Do NOT invent controls not referenced in the text.
- For each control provide:
  - `name`: short control label (max 10 words), in the same language as the document
  - `description`: one-sentence description of what the control does
  - `frequency`: inferred cadence — one of `"Daily"` / `"Weekly"` / `"Monthly"` / `"Quarterly"` / `"SemiAnnual"` / `"Annual"` / `"OnEvent"` / `"Unknown"`
  - `control_type`: one of `"Preventive"` / `"Detective"` / `"Corrective"`
  - `related_risk_index`: zero-based index into the `risks` array of the risk this control primarily mitigates (integer or null if cross-cutting)
  - `control_owner_role`: the role or function responsible as mentioned in the document (free text, or null if not mentioned)
  - `source_excerpt`: a short verbatim or near-verbatim quote from the document supporting this control (max 30 words)

## OUTPUT FORMAT

Respond ONLY with a valid JSON object. No explanations, no markdown fences, no extra text.

```json
{{
  "risks": [
    {{
      "name": "...",
      "description": "...",
      "severity": "High|Medium|Low",
      "risk_type": "Operational|Regulatory|Financial|Reputational|IT|Fraud",
      "source_excerpt": "..."
    }}
  ],
  "controls": [
    {{
      "name": "...",
      "description": "...",
      "frequency": "Daily|Weekly|Monthly|Quarterly|SemiAnnual|Annual|OnEvent|Unknown",
      "control_type": "Preventive|Detective|Corrective",
      "related_risk_index": 0,
      "control_owner_role": "...",
      "source_excerpt": "..."
    }}
  ]
}}
```

## DOCUMENT TO ANALYZE

{markdown_text}
"""
```

> **Note on the closing fence:** The `json` fence in the prompt above is part of the prompt instructions shown to the model. In Python string, the `{{` and `}}` are escaped braces (since the string uses `.format()` — if using f-string, escape all literal `{` / `}` in the JSON example as `{{` / `}}`).

---

## 5. Dependencies to Add (`requirements.txt`)

```
docling>=2.0
anthropic>=0.30
```

`docling` requires system-level dependencies for PDF parsing (poppler). On most systems install via:

```bash
pip install docling
# On Windows, docling uses its own bundled binaries — no extra system install needed.
```

Set the API key before running:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
# Or add to .env file:
# ANTHROPIC_API_KEY=sk-ant-...
```

---

## 6. Summary of All File Changes

| File | Change type | What changes |
|---|---|---|
| `db/schema.sql` | Add columns | 9 new columns on `processes` table |
| `db/database.py` | Add function | `migrate_db()` — idempotent `ALTER TABLE` runner |
| `streamlit_app.py` | Call `migrate_db()` | One line after `init_db()` |
| `services/process_analysis_service.py` | **New file** | `extract_markdown_from_pdf`, `analyze_process_document`, `run_process_analysis`, `_build_extraction_prompt` |
| `pages/setup.py` | Modify `_processes_tab` | Replace static dataframe with summary table + per-row expanders |
| `pages/setup.py` | **New helper** | `_process_detail_panel(row, user)` |
| `requirements.txt` | Add packages | `docling>=2.0`, `anthropic>=0.30` |

---

## 7. Data Flow Diagram

```
User uploads PDF
       │
       ▼
[pages/setup.py]
_process_detail_panel()
  └─ saves file to /uploads/
  └─ writes doc_file_uuid, doc_file_path, doc_original_name to processes table
       │
       ▼ (user clicks "Analizza con AI")
[services/process_analysis_service.py]
run_process_analysis(process_id)
  │
  ├─ extract_markdown_from_pdf(file_path)
  │     └─ docling DocumentConverter → Markdown string
  │
  ├─ analyze_process_document(markdown)
  │     └─ anthropic.Anthropic().messages.create(...)
  │           prompt: _build_extraction_prompt(markdown)
  │           model: claude-sonnet-4-6
  │           response: JSON {risks: [...], controls: [...]}
  │
  └─ UPDATE processes SET
         doc_markdown = <markdown>,
         extracted_risks = <json>,
         extracted_controls = <json>,
         extraction_status = 'done'
               │
               ▼
[pages/setup.py]
_process_detail_panel()  (re-rendered after st.rerun())
  └─ displays risks in left column
  └─ displays controls in right column
  └─ shows extracted markdown in collapsible expander
```

---

## 8. Expected JSON Output Schema

Example of what the LLM should return for an AML process document:

```json
{
  "risks": [
    {
      "name": "Mancata identificazione cliente ad alto rischio",
      "description": "Il processo di onboarding potrebbe non rilevare clienti con profilo di rischio AML elevato se i controlli KYC sono incompleti.",
      "severity": "High",
      "risk_type": "Regulatory",
      "source_excerpt": "la verifica dell'identità del cliente deve essere completata prima dell'apertura del conto"
    },
    {
      "name": "Ritardo nella segnalazione di operazioni sospette",
      "description": "Il mancato rispetto delle scadenze di segnalazione all'UIF espone la banca a sanzioni amministrative.",
      "severity": "High",
      "risk_type": "Regulatory",
      "source_excerpt": "le segnalazioni devono essere trasmesse entro 30 giorni dal rilevamento"
    }
  ],
  "controls": [
    {
      "name": "Verifica KYC documenti identità cliente",
      "description": "Controllo preventivo che verifica la completezza e autenticità dei documenti di identità prima dell'onboarding.",
      "frequency": "OnEvent",
      "control_type": "Preventive",
      "related_risk_index": 0,
      "control_owner_role": "Responsabile Compliance",
      "source_excerpt": "il responsabile compliance verifica i documenti prima dell'attivazione del conto"
    },
    {
      "name": "Monitoraggio mensile operazioni sospette",
      "description": "Revisione mensile del registro delle operazioni per identificare pattern anomali.",
      "frequency": "Monthly",
      "control_type": "Detective",
      "related_risk_index": 1,
      "control_owner_role": "UACEF",
      "source_excerpt": "revisione mensile del registro transazioni da parte dell'UACEF"
    }
  ]
}
```
