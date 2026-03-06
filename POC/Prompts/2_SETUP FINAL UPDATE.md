# SETUP FINAL UPDATE — Comparazione POC vs POC_pietro

Questo documento descrive in modo dettagliato tutte le differenze tra le due versioni e fornisce
una guida step-by-step per aggiornare la versione **POC** alla versione **POC_pietro**.

---

## RIEPILOGO GENERALE DELLE DIFFERENZE

| File | POC | POC_pietro | Tipo di modifica |
|---|---|---|---|
| `db/schema.sql` | Tabella `risks` senza `type`; nessuna tabella `procedures`, `control_risks`, `control_procedures`, `control_processes` | Aggiunge colonna `type` a `risks`; aggiunge 4 nuove tabelle | **Aggiunta schema** |
| `db/seed.sql` | Risks senza campo `type` | Risks con campo `type` valorizzato | **Aggiornamento dati** |
| `db/database.py` | `init_db()` semplice, nessuna migration | Aggiunge `_run_migrations()` e la chiama in `init_db()` | **Aggiunta logica** |
| `pages/setup.py` | 4 tab, senza gestione utenti/rischi/procedure nel setup | 8 tab, include utenti, procedure, rischi, audit log; modelli semplificati per LE/processi/controlli | **Riscrittura sostanziale** |
| `streamlit_app.py` | Sidebar con voce Admin; route `admin` attiva | Sidebar senza voce Admin; nessuna route `admin` | **Rimozione voce menu** |
| `pages/admin.py` | Presente e accessibile | Presente ma non raggiungibile dalla sidebar (funzionalita' spostata in setup.py) | **Deprecato/inaccessibile** |
| Tutti gli altri file | Identici | Identici | Nessuna modifica |

---

## STEP 1 — `db/schema.sql`: Aggiornare lo schema del database

### 1a. Aggiungere la colonna `type` alla tabella `risks`

**POC** (riga 93-105):
```sql
CREATE TABLE IF NOT EXISTS risks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    objective_id INTEGER REFERENCES objectives(id),
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT,
    is_deleted  INTEGER DEFAULT 0,
    ...
);
```

**POC_pietro** aggiunge `type TEXT` dopo `description`:
```sql
CREATE TABLE IF NOT EXISTS risks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    objective_id INTEGER REFERENCES objectives(id),
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT,
    type        TEXT,           -- <-- NUOVO CAMPO
    is_deleted  INTEGER DEFAULT 0,
    ...
);
```

**Azione**: Aggiungere `type TEXT,` dopo la riga `description TEXT,` nella definizione della tabella `risks`.

---

### 1b. Aggiungere la tabella `procedures` (nuova)

Inserire il seguente blocco **dopo** la definizione di `controls` e **prima** di `rca_matrix_entries`:

```sql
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
```

---

### 1c. Aggiungere le tabelle di giunzione many-to-many (nuove)

Inserire i seguenti tre blocchi **dopo** la tabella `procedures`:

```sql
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
```

---

## STEP 2 — `db/seed.sql`: Aggiornare i dati di seed

### 2a. Aggiornare gli INSERT dei `risks` aggiungendo il campo `type`

**POC** (riga 48-52):
```sql
INSERT OR IGNORE INTO risks (id, objective_id, code, name, description, created_by) VALUES
(1, 1, 'RSK-001', 'Errori nei dati finanziari',      'Rischio di errori nei report finanziari', 1),
(2, 1, 'RSK-002', 'Frodi contabili',                 'Rischio di manipolazione contabile',       1),
(3, 2, 'RSK-003', 'Riciclaggio di denaro',           'Rischio di transazioni illecite',          1),
(4, 3, 'RSK-004', 'Greenwashing',                    'Rischio di dichiarazioni ESG false',       1);
```

**POC_pietro** sostituisce con:
```sql
INSERT OR IGNORE INTO risks (id, objective_id, code, name, description, type, created_by) VALUES
(1, 1, 'RSK-001', 'Errori nei dati finanziari',      'Rischio di errori nei report finanziari', '262', 1),
(2, 1, 'RSK-002', 'Frodi contabili',                 'Rischio di manipolazione contabile',       '262', 1),
(3, 2, 'RSK-003', 'Riciclaggio di denaro',           'Rischio di transazioni illecite',          '231', 1),
(4, 3, 'RSK-004', 'Greenwashing',                    'Rischio di dichiarazioni ESG false',       'ESG', 1);
```

**Azione**: Aggiungere `type` alla lista delle colonne e inserire i valori `'262'`, `'262'`, `'231'`, `'ESG'` prima dell'ultimo campo `created_by` in ciascuna riga.

---

## STEP 3 — `db/database.py`: Aggiungere il sistema di migrazioni

### 3a. Aggiungere la funzione `_run_migrations()`

Dopo la funzione `init_db()`, aggiungere il seguente blocco:

```python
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
```

---

### 3b. Sostituire la funzione `init_db()`

**POC** (gestione condizionale con `db_exists`):
```python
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

        if not db_exists:
            seed_path = os.path.join(base_dir, "seed.sql")
            if os.path.exists(seed_path):
                with open(seed_path, "r", encoding="utf-8") as f:
                    conn.executescript(f.read())
                conn.commit()
        else:
            # Always try seed with INSERT OR IGNORE so it's idempotent
            seed_path = os.path.join(base_dir, "seed.sql")
            if os.path.exists(seed_path):
                with open(seed_path, "r", encoding="utf-8") as f:
                    conn.executescript(f.read())
                conn.commit()
    finally:
        conn.close()
```

**POC_pietro** (piu' semplice, con chiamata a `_run_migrations()` prima del seed):
```python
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
```

**Motivo**: La separazione in due blocchi `conn` garantisce che le migrazioni siano gia' applicate quando il seed viene eseguito, evitando errori su colonne non ancora esistenti.

---

## STEP 4 — `pages/setup.py`: Riscrittura sostanziale

Questo e' il file con le maggiori differenze. La versione POC_pietro:
- Passa da **4 tab** a **8 tab**
- Aggiunge nuove funzionalita' di gestione
- Semplifica i form esistenti (rimuovendo campi tecnici come `code`)

### 4a. Aggiornare gli import e le costanti in testa al file

**POC** importa solo:
```python
import streamlit as st
from db.database import fetchall, fetchone, execute, audit_log
from datetime import datetime
```

**POC_pietro** aggiunge:
```python
import streamlit as st
import os
import uuid
import bcrypt
from db.database import fetchall, fetchone, execute, audit_log
from datetime import datetime

UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "uploads", "procedures"
)

RISK_TYPES = ["231", "ESG", "262", "TAX"]
```

**Azione**: Aggiungere `import os`, `import uuid`, `import bcrypt`, la costante `UPLOAD_DIR` e `RISK_TYPES`.

---

### 4b. Aggiornare la funzione `show()`: espandere i tab

**POC**:
```python
def show():
    ...
    tab1, tab2, tab3, tab4 = st.tabs(["🏢 Legal Entities", "🔄 Processi", "🎛️ Controlli", "📐 Matrice RCA"])
    with tab1:
        _legal_entities_tab(user)
    with tab2:
        _processes_tab(user)
    with tab3:
        _controls_tab(user)
    with tab4:
        _rca_matrix_tab(user)
```

**POC_pietro**:
```python
def show():
    ...
    tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8 = st.tabs([
        "👥 Utenti", "🏢 Legal Entities", "🔄 Processi", "📄 Procedure",
        "⚠️ Rischi", "🎛️ Controlli", "📐 Matrice RCA", "📜 Audit Log"
    ])
    with tab1:
        _users_tab(user)
    with tab2:
        _legal_entities_tab(user)
    with tab3:
        _processes_tab(user)
    with tab4:
        _procedures_tab(user)
    with tab5:
        _risks_tab(user)
    with tab6:
        _controls_tab(user)
    with tab7:
        _rca_matrix_tab(user)
    with tab8:
        _audit_log_tab(user)
```

---

### 4c. Modificare `_legal_entities_tab()`: semplificare il form

**POC**: mostra colonne `id`, `code`, `name`, `description`; il form richiede `Codice *` e `Nome *`.

**POC_pietro**: mostra solo `id`, `name`, `description`; il form richiede solo `Nome *` e genera automaticamente il codice:

```python
# Nel form "add_le" — rimuovere il campo "code" e aggiungere la generazione automatica:
code = name.strip().upper().replace(" ", "_")[:20]
cur = execute(
    "INSERT INTO legal_entities (code, name, description, created_by) VALUES (?,?,?,?)",
    (code, name.strip(), desc.strip() or None, user["id"]),
)
```

Nella funzione `_edit_legal_entity()`:
- Rimuovere il campo `code` dal form di modifica
- Cambiare la query di display in `ORDER BY name` (invece di `ORDER BY code`)
- Mostrare solo `name` nelle opzioni del selectbox (invece di `f"{r['code']} — {r['name']}"`)
- La UPDATE non deve piu' aggiornare il campo `code`

---

### 4d. Modificare `_processes_tab()`: semplificare e aggiungere edit/delete

**POC**: mostra `id`, `code`, `name`, `regulatory_scope`; form con `Codice *`, `Nome *`, `Scope regolatorio`.

**POC_pietro**:
- Mostra solo `id`, `name`, `description`
- Form con solo `Nome *` e `Descrizione`; genera codice automaticamente con timestamp:
  ```python
  code = f"P-{datetime.now().strftime('%Y%m%d%H%M%S')}"
  ```
- Usa sempre `regulatory_scope = "L262"` (hardcoded, non mostrato all'utente)
- **Aggiunge** funzione `_edit_process(user)` con expander "Modifica / Elimina Processo"

La funzione `_edit_process()` da aggiungere:
```python
def _edit_process(user):
    rows = fetchall("SELECT * FROM processes WHERE is_deleted=0 ORDER BY name")
    if not rows:
        return
    options = {r["id"]: r["name"] for r in rows}
    with st.expander("✏️ Modifica / Elimina Processo"):
        sel_id = st.selectbox("Seleziona", list(options.keys()),
                              format_func=lambda x: options[x], key="edit_proc_sel")
        row = fetchone("SELECT * FROM processes WHERE id=?", (sel_id,))
        with st.form("edit_proc"):
            name = st.text_input("Nome", value=row["name"])
            desc = st.text_area("Descrizione", value=row["description"] or "")
            col1, col2 = st.columns(2)
            save = col1.form_submit_button("Salva modifiche")
            delete = col2.form_submit_button("🗑️ Elimina", type="secondary")
            if save:
                old = dict(row)
                execute(
                    "UPDATE processes SET name=?, description=?, updated_at=?, updated_by=? WHERE id=?",
                    (name, desc or None, datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("processes", sel_id, "UPDATE", user["id"],
                          old_value=old, new_value={"name": name})
                st.success("Aggiornato.")
                st.rerun()
            if delete:
                execute(
                    "UPDATE processes SET is_deleted=1, deleted_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("processes", sel_id, "DELETE", user["id"])
                st.success("Eliminato.")
                st.rerun()
```

Ricordarsi di chiamare `_edit_process(user)` in fondo a `_processes_tab()`.

---

### 4e. Aggiungere la funzione `_procedures_tab()` (nuova)

Questa e' una funzione completamente nuova che gestisce le procedure documentali con upload file:

```python
def _procedures_tab(user):
    st.subheader("Procedure")

    rows = fetchall("SELECT * FROM procedures WHERE is_deleted=0 ORDER BY name")
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])[["id", "name", "description", "original_name"]]
        df.rename(columns={"original_name": "file"}, inplace=True)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nessuna procedura presente.")

    with st.expander("➕ Aggiungi Procedura"):
        with st.form("add_proc_doc"):
            name = st.text_input("Nome *")
            desc = st.text_area("Descrizione")
            uploaded = st.file_uploader("File", key="proc_upload")
            if st.form_submit_button("Salva"):
                if not name:
                    st.error("Nome obbligatorio.")
                else:
                    file_path = None
                    original_name = None
                    if uploaded is not None:
                        os.makedirs(UPLOAD_DIR, exist_ok=True)
                        ext = os.path.splitext(uploaded.name)[1]
                        filename = f"{uuid.uuid4().hex}{ext}"
                        file_path = os.path.join(UPLOAD_DIR, filename)
                        with open(file_path, "wb") as f:
                            f.write(uploaded.getbuffer())
                        original_name = uploaded.name
                    try:
                        cur = execute(
                            """INSERT INTO procedures (name, description, file_path, original_name, created_by)
                               VALUES (?,?,?,?,?)""",
                            (name.strip(), desc.strip() or None, file_path, original_name, user["id"]),
                        )
                        audit_log("procedures", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"name": name})
                        st.success("Procedura aggiunta.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")

    _edit_procedure(user)


def _edit_procedure(user):
    rows = fetchall("SELECT * FROM procedures WHERE is_deleted=0 ORDER BY name")
    if not rows:
        return
    options = {r["id"]: r["name"] for r in rows}
    with st.expander("✏️ Modifica / Elimina Procedura"):
        sel_id = st.selectbox("Seleziona", list(options.keys()),
                              format_func=lambda x: options[x], key="edit_procdoc_sel")
        row = fetchone("SELECT * FROM procedures WHERE id=?", (sel_id,))
        with st.form("edit_procdoc"):
            name = st.text_input("Nome", value=row["name"])
            desc = st.text_area("Descrizione", value=row["description"] or "")
            new_file = st.file_uploader("Sostituisci file (opzionale)", key="proc_edit_upload")
            col1, col2 = st.columns(2)
            save = col1.form_submit_button("Salva modifiche")
            delete = col2.form_submit_button("🗑️ Elimina", type="secondary")
            if save:
                old = dict(row)
                file_path = row["file_path"]
                original_name = row["original_name"]
                if new_file is not None:
                    os.makedirs(UPLOAD_DIR, exist_ok=True)
                    ext = os.path.splitext(new_file.name)[1]
                    filename = f"{uuid.uuid4().hex}{ext}"
                    file_path = os.path.join(UPLOAD_DIR, filename)
                    with open(file_path, "wb") as f:
                        f.write(new_file.getbuffer())
                    original_name = new_file.name
                execute(
                    """UPDATE procedures SET name=?, description=?, file_path=?, original_name=?,
                       updated_at=?, updated_by=? WHERE id=?""",
                    (name, desc or None, file_path, original_name,
                     datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("procedures", sel_id, "UPDATE", user["id"],
                          old_value=old, new_value={"name": name})
                st.success("Aggiornato.")
                st.rerun()
            if delete:
                execute(
                    "UPDATE procedures SET is_deleted=1, deleted_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("procedures", sel_id, "DELETE", user["id"])
                st.success("Eliminato.")
                st.rerun()
```

---

### 4f. Aggiungere la funzione `_risks_tab()` (nuova)

Questa funzione sostituisce la gestione dei rischi che in POC era assente dal setup:

```python
def _risks_tab(user):
    st.subheader("Rischi")

    rows = fetchall("SELECT * FROM risks WHERE is_deleted=0 ORDER BY name")
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])[["id", "name", "description", "type"]]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nessun rischio presente.")

    with st.expander("➕ Aggiungi Rischio"):
        with st.form("add_risk"):
            name = st.text_input("Nome *")
            desc = st.text_area("Descrizione")
            risk_type = st.multiselect("Tipo", RISK_TYPES)
            if st.form_submit_button("Salva"):
                if not name:
                    st.error("Nome obbligatorio.")
                else:
                    try:
                        code = f"RSK-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                        type_value = ",".join(risk_type) if risk_type else None
                        cur = execute(
                            "INSERT INTO risks (code, name, description, type, created_by) VALUES (?,?,?,?,?)",
                            (code, name.strip(), desc.strip() or None, type_value, user["id"]),
                        )
                        audit_log("risks", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"name": name, "type": type_value})
                        st.success("Rischio aggiunto.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")

    _edit_risk(user)


def _edit_risk(user):
    rows = fetchall("SELECT * FROM risks WHERE is_deleted=0 ORDER BY name")
    if not rows:
        return
    options = {r["id"]: r["name"] for r in rows}
    with st.expander("✏️ Modifica / Elimina Rischio"):
        sel_id = st.selectbox("Seleziona", list(options.keys()),
                              format_func=lambda x: options[x], key="edit_risk_sel")
        row = fetchone("SELECT * FROM risks WHERE id=?", (sel_id,))
        current_types = row["type"].split(",") if row["type"] else []
        with st.form("edit_risk"):
            name = st.text_input("Nome", value=row["name"])
            desc = st.text_area("Descrizione", value=row["description"] or "")
            risk_type = st.multiselect("Tipo", RISK_TYPES, default=current_types)
            col1, col2 = st.columns(2)
            save = col1.form_submit_button("Salva modifiche")
            delete = col2.form_submit_button("🗑️ Elimina", type="secondary")
            if save:
                old = dict(row)
                type_value = ",".join(risk_type) if risk_type else None
                execute(
                    "UPDATE risks SET name=?, description=?, type=?, updated_at=?, updated_by=? WHERE id=?",
                    (name, desc or None, type_value, datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("risks", sel_id, "UPDATE", user["id"],
                          old_value=old, new_value={"name": name, "type": type_value})
                st.success("Aggiornato.")
                st.rerun()
            if delete:
                execute(
                    "UPDATE risks SET is_deleted=1, deleted_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("risks", sel_id, "DELETE", user["id"])
                st.success("Eliminato.")
                st.rerun()
```

---

### 4g. Riscrivere `_controls_tab()`: aggiungere relazioni many-to-many

**POC**: form con `Codice *`, `Nome *`, `Descrizione`, `Frequenza`, `Control Owner`, `Control Annex`, `Rischio` (singolo), `Attivita'` (singola). Nessuna funzione di edit/delete.

**POC_pietro**: form completamente diverso:
- Rimuove i campi `Codice`, `Frequenza`, `Control Annex`, `Attivita'` dall'interfaccia utente
- Genera il codice automaticamente con timestamp: `code = f"CTR-{datetime.now().strftime('%Y%m%d%H%M%S')}"`
- Frequenza hardcodata a `"Monthly"`
- Tutti gli utenti sono selezionabili come Owner (non solo ControlOwner/ControlAnnex)
- **Rischi**: da singolo a multiplo via `control_risks` (multiselect)
- **Procedure**: nuovo campo multiplo via `control_procedures` (multiselect)
- **Processi**: nuovo campo multiplo via `control_processes` (multiselect)
- Aggiunge `_edit_control()` con edit/delete completo

```python
def _controls_tab(user):
    st.subheader("Controlli")

    rows = fetchall("""
        SELECT c.id, c.name, c.description, u.full_name as owner
        FROM controls c
        LEFT JOIN users u ON u.id = c.owner_id
        WHERE c.is_deleted=0
        ORDER BY c.name
    """)
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)

    all_users = fetchall("SELECT id, full_name FROM users WHERE is_deleted=0 ORDER BY full_name")
    user_opts = {r["id"]: r["full_name"] for r in all_users}

    all_risks = fetchall("SELECT id, name FROM risks WHERE is_deleted=0 ORDER BY name")
    risk_opts = {r["id"]: r["name"] for r in all_risks}

    all_procedures = fetchall("SELECT id, name FROM procedures WHERE is_deleted=0 ORDER BY name")
    proc_opts = {r["id"]: r["name"] for r in all_procedures}

    all_processes = fetchall("SELECT id, name FROM processes WHERE is_deleted=0 ORDER BY name")
    process_opts = {r["id"]: r["name"] for r in all_processes}

    with st.expander("➕ Aggiungi Controllo"):
        with st.form("add_ctrl"):
            name = st.text_input("Nome *")
            desc = st.text_area("Descrizione")
            owner_id = (
                st.selectbox("Owner", list(user_opts.keys()),
                             format_func=lambda x: user_opts[x])
                if user_opts else None
            )
            sel_risks = st.multiselect("Rischi coperti", list(risk_opts.keys()),
                                       format_func=lambda x: risk_opts[x])
            sel_procs = st.multiselect("Procedure collegate", list(proc_opts.keys()),
                                       format_func=lambda x: proc_opts[x])
            sel_processes = st.multiselect("Processi collegati", list(process_opts.keys()),
                                           format_func=lambda x: process_opts[x])
            if st.form_submit_button("Salva"):
                if not name:
                    st.error("Nome obbligatorio.")
                else:
                    try:
                        code = f"CTR-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                        cur = execute(
                            """INSERT INTO controls (code, name, description, frequency, owner_id, created_by)
                               VALUES (?,?,?,?,?,?)""",
                            (code, name.strip(), desc or None, "Monthly", owner_id, user["id"]),
                        )
                        ctrl_id = cur.lastrowid
                        for rid in sel_risks:
                            execute("INSERT OR IGNORE INTO control_risks (control_id, risk_id) VALUES (?,?)",
                                    (ctrl_id, rid))
                        for pid in sel_procs:
                            execute("INSERT OR IGNORE INTO control_procedures (control_id, procedure_id) VALUES (?,?)",
                                    (ctrl_id, pid))
                        for prid in sel_processes:
                            execute("INSERT OR IGNORE INTO control_processes (control_id, process_id) VALUES (?,?)",
                                    (ctrl_id, prid))
                        audit_log("controls", ctrl_id, "INSERT", user["id"],
                                  new_value={"name": name})
                        st.success("Controllo aggiunto.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")

    _edit_control(user, user_opts, risk_opts, proc_opts, process_opts)
```

La funzione `_edit_control()` da aggiungere gestisce la modifica e l'eliminazione di un controllo esistente, aggiornando anche le relazioni many-to-many:

```python
def _edit_control(user, user_opts, risk_opts, proc_opts, process_opts):
    rows = fetchall("SELECT * FROM controls WHERE is_deleted=0 ORDER BY name")
    if not rows:
        return
    options = {r["id"]: r["name"] for r in rows}
    with st.expander("✏️ Modifica / Elimina Controllo"):
        sel_id = st.selectbox("Seleziona", list(options.keys()),
                              format_func=lambda x: options[x], key="edit_ctrl_sel")
        row = fetchone("SELECT * FROM controls WHERE id=?", (sel_id,))

        linked_risks = [r["risk_id"] for r in
                        fetchall("SELECT risk_id FROM control_risks WHERE control_id=?", (sel_id,))]
        linked_procs = [r["procedure_id"] for r in
                        fetchall("SELECT procedure_id FROM control_procedures WHERE control_id=?", (sel_id,))]
        linked_processes = [r["process_id"] for r in
                            fetchall("SELECT process_id FROM control_processes WHERE control_id=?", (sel_id,))]

        with st.form("edit_ctrl"):
            name = st.text_input("Nome", value=row["name"])
            desc = st.text_area("Descrizione", value=row["description"] or "")
            owner_id = (
                st.selectbox("Owner", list(user_opts.keys()),
                             format_func=lambda x: user_opts[x],
                             index=list(user_opts.keys()).index(row["owner_id"])
                             if row["owner_id"] in user_opts else 0)
                if user_opts else None
            )
            sel_risks = st.multiselect("Rischi coperti", list(risk_opts.keys()),
                                       default=linked_risks,
                                       format_func=lambda x: risk_opts[x])
            sel_procs = st.multiselect("Procedure collegate", list(proc_opts.keys()),
                                       default=linked_procs,
                                       format_func=lambda x: proc_opts[x])
            sel_processes = st.multiselect("Processi collegati", list(process_opts.keys()),
                                           default=linked_processes,
                                           format_func=lambda x: process_opts[x])
            col1, col2 = st.columns(2)
            save = col1.form_submit_button("Salva modifiche")
            delete = col2.form_submit_button("🗑️ Elimina", type="secondary")

            if save:
                old = dict(row)
                execute(
                    "UPDATE controls SET name=?, description=?, owner_id=?, updated_at=?, updated_by=? WHERE id=?",
                    (name, desc or None, owner_id, datetime.now().isoformat(), user["id"], sel_id),
                )
                execute("DELETE FROM control_risks WHERE control_id=?", (sel_id,))
                for rid in sel_risks:
                    execute("INSERT OR IGNORE INTO control_risks (control_id, risk_id) VALUES (?,?)",
                            (sel_id, rid))
                execute("DELETE FROM control_procedures WHERE control_id=?", (sel_id,))
                for pid in sel_procs:
                    execute("INSERT OR IGNORE INTO control_procedures (control_id, procedure_id) VALUES (?,?)",
                            (sel_id, pid))
                execute("DELETE FROM control_processes WHERE control_id=?", (sel_id,))
                for prid in sel_processes:
                    execute("INSERT OR IGNORE INTO control_processes (control_id, process_id) VALUES (?,?)",
                            (sel_id, prid))
                audit_log("controls", sel_id, "UPDATE", user["id"],
                          old_value=old, new_value={"name": name})
                st.success("Aggiornato.")
                st.rerun()

            if delete:
                execute(
                    "UPDATE controls SET is_deleted=1, deleted_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("controls", sel_id, "DELETE", user["id"])
                st.success("Eliminato.")
                st.rerun()
```

---

### 4h. Aggiungere `_users_tab()` spostata da `admin.py`

In POC_pietro la gestione utenti e' stata spostata da `pages/admin.py` dentro `pages/setup.py`.
Il codice e' identico a quello presente in `admin.py` con una differenza: la visualizzazione e'
visibile a tutti i ruoli (read-only per non-Admin), ma create/edit sono riservate agli Admin.

Aggiungere in `setup.py` la funzione `_users_tab(user)` con la logica seguente:
- Mostra la tabella di tutti gli utenti attivi
- Se il ruolo non e' Admin, mostra un messaggio "Solo gli Admin possono creare o modificare utenti" e termina
- Gli Admin vedono il form "Aggiungi Utente" e il form "Modifica / Disabilita Utente"

> Il codice completo di `_users_tab()` e' presente in `POC_pietro/pages/setup.py` righe 514-610.

---

### 4i. Aggiungere `_audit_log_tab()` spostata da `admin.py`

Analogamente, la visualizzazione dell'Audit Log e' stata spostata in `setup.py`.
Solo gli Admin possono visualizzarla (controllo esplicito all'inizio della funzione).

```python
def _audit_log_tab(user):
    if user["role"] != "Admin":
        st.info("Solo gli Admin possono visualizzare l'Audit Log.")
        return

    st.subheader("Audit Log")
    # ... (stesso codice presente in admin.py)
```

> Il codice completo di `_audit_log_tab()` e' presente in `POC_pietro/pages/setup.py` righe 664-697.

---

### 4j. Aggiornare `_rca_matrix_tab()`: adeguare alle nuove query

**Differenza minore**: la versione POC_pietro ordina per `name` invece di `code` e mostra
il nome invece del codice nei label dei checkbox e delle intestazioni.

```python
# POC:
legal_entities = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY code")
controls = fetchall("SELECT * FROM controls WHERE is_deleted=0 ORDER BY code")
# ...
st.markdown(f"#### {le['code']} — {le['name']}")
# checkbox label: f"{ctrl['code']} — {ctrl['name']} ({ctrl['frequency']})"

# POC_pietro:
legal_entities = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY name")
controls = fetchall("SELECT * FROM controls WHERE is_deleted=0 ORDER BY name")
# ...
st.markdown(f"#### {le['name']}")
# checkbox label: ctrl["name"]
```

---

## STEP 5 — `streamlit_app.py`: Rimuovere la voce Admin dalla sidebar

In POC_pietro la funzionalita' admin e' integrata nel Setup, quindi la voce "Admin" viene
rimossa dalla sidebar e il suo route eliminato.

### 5a. Rimuovere la voce "Admin" dalla sidebar (`show_sidebar()`)

**POC** (righe 138-139):
```python
if role == "Admin":
    pages.append(("👥 Admin", "admin"))
```

**POC_pietro**: queste due righe vanno **rimosse**.

### 5b. Rimuovere il route "admin" dalla funzione `route()`

**POC** (righe 169-170):
```python
elif page == "admin":
    import pages.admin as p; p.show()
```

**POC_pietro**: queste due righe vanno **rimosse**.

---

## RIEPILOGO ORDINE DI ESECUZIONE

Per applicare correttamente l'aggiornamento da POC a POC_pietro, seguire questo ordine:

| Ordine | File | Azione |
|---|---|---|
| 1 | `db/schema.sql` | Aggiungere `type TEXT` a `risks`; aggiungere tabelle `procedures`, `control_risks`, `control_procedures`, `control_processes` |
| 2 | `db/seed.sql` | Aggiornare INSERT dei `risks` aggiungendo il campo `type` |
| 3 | `db/database.py` | Aggiungere `_run_migrations()`; riscrivere `init_db()` |
| 4 | `pages/setup.py` | Aggiungere import/costanti; espandere a 8 tab; aggiornare LE/processi/controlli; aggiungere procedure/rischi/utenti/audit log |
| 5 | `streamlit_app.py` | Rimuovere voce "Admin" dalla sidebar e dal router |

> **Nota**: il file `pages/admin.py` rimane invariato ma diventa di fatto inaccessibile
> dall'interfaccia (non c'e' piu' la voce nel menu). Puo' essere mantenuto come fallback
> o eliminato a scelta.

---

## FILE NON MODIFICATI IN POC_PIETRO

I seguenti file sono **identici** nelle due versioni e non richiedono modifiche:

- `pages/campaigns.py`
- `pages/controls.py`
- `pages/gaps.py`
- `pages/validation.py`
- `pages/reports.py`
- `services/campaign_service.py`
- `services/alert_service.py`
- `services/report_service.py`
- `requirements.txt`
