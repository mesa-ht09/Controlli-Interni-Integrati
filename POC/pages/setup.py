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


def show():
    user = st.session_state["user"]
    if user["role"] not in ("Admin", "UACEF"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("⚙️ Setup — Dati Master")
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


# ─── Users ───────────────────────────────────────────────────────────────────

def _users_tab(user):
    st.subheader("Utenti di Sistema")

    rows = fetchall("SELECT id, username, full_name, email, role FROM users WHERE is_deleted=0 ORDER BY full_name")
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nessun utente presente.")

    if user["role"] != "Admin":
        st.info("Solo gli Admin possono creare o modificare utenti.")
        return

    with st.expander("➕ Aggiungi Utente"):
        with st.form("add_user_setup"):
            username = st.text_input("Username *")
            full_name = st.text_input("Nome completo *")
            email = st.text_input("Email")
            role = st.selectbox("Ruolo", ["Admin", "UACEF", "ControlOwner", "ControlAnnex"])
            password = st.text_input("Password *", type="password")
            if st.form_submit_button("Crea utente"):
                if not username or not full_name or not password:
                    st.error("Username, nome e password sono obbligatori.")
                else:
                    try:
                        pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
                        cur = execute(
                            """INSERT INTO users (username, password_hash, full_name, email, role, created_by)
                               VALUES (?,?,?,?,?,?)""",
                            (username.strip(), pw_hash, full_name.strip(),
                             email.strip() or None, role, user["id"]),
                        )
                        audit_log("users", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"username": username, "role": role})
                        st.success("Utente creato.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")

    users_list = fetchall("SELECT id, username, full_name, role FROM users WHERE is_deleted=0 ORDER BY full_name")
    if not users_list:
        return
    opts = {r["id"]: f"{r['full_name']} ({r['username']})" for r in users_list}

    with st.expander("✏️ Modifica / Disabilita Utente"):
        sel_id = st.selectbox("Seleziona", list(opts.keys()),
                              format_func=lambda x: opts[x], key="edit_user_setup_sel")
        row = fetchone("SELECT * FROM users WHERE id=?", (sel_id,))
        with st.form("edit_user_setup"):
            full_name = st.text_input("Nome completo", value=row["full_name"])
            email = st.text_input("Email", value=row["email"] or "")
            role = st.selectbox(
                "Ruolo", ["Admin", "UACEF", "ControlOwner", "ControlAnnex"],
                index=["Admin", "UACEF", "ControlOwner", "ControlAnnex"].index(row["role"])
            )
            new_pw = st.text_input("Nuova password (lascia vuoto per non cambiare)", type="password")
            col1, col2 = st.columns(2)
            save = col1.form_submit_button("Salva modifiche")
            disable = col2.form_submit_button("🚫 Disabilita", type="secondary")

            if save:
                old = dict(row)
                if new_pw:
                    pw_hash = bcrypt.hashpw(new_pw.encode(), bcrypt.gensalt()).decode()
                    execute(
                        """UPDATE users SET full_name=?, email=?, role=?, password_hash=?,
                           updated_at=?, updated_by=? WHERE id=?""",
                        (full_name, email or None, role, pw_hash,
                         datetime.now().isoformat(), user["id"], sel_id),
                    )
                else:
                    execute(
                        "UPDATE users SET full_name=?, email=?, role=?, updated_at=?, updated_by=? WHERE id=?",
                        (full_name, email or None, role, datetime.now().isoformat(), user["id"], sel_id),
                    )
                audit_log("users", sel_id, "UPDATE", user["id"],
                          old_value=old, new_value={"full_name": full_name, "role": role})
                st.success("Utente aggiornato.")
                st.rerun()

            if disable:
                if sel_id == user["id"]:
                    st.error("Non puoi disabilitare il tuo account.")
                else:
                    execute(
                        "UPDATE users SET is_deleted=1, deleted_at=?, updated_by=? WHERE id=?",
                        (datetime.now().isoformat(), user["id"], sel_id),
                    )
                    audit_log("users", sel_id, "DELETE", user["id"])
                    st.success("Utente disabilitato.")
                    st.rerun()


# ─── Legal Entities ──────────────────────────────────────────────────────────

def _legal_entities_tab(user):
    st.subheader("Legal Entities")

    rows = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY name")
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])[["id", "name", "description"]]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nessuna legal entity presente.")

    with st.expander("➕ Aggiungi Legal Entity"):
        with st.form("add_le"):
            name = st.text_input("Nome *")
            desc = st.text_area("Descrizione")
            if st.form_submit_button("Salva"):
                if not name:
                    st.error("Nome obbligatorio.")
                else:
                    try:
                        code = name.strip().upper().replace(" ", "_")[:20]
                        cur = execute(
                            "INSERT INTO legal_entities (code, name, description, created_by) VALUES (?,?,?,?)",
                            (code, name.strip(), desc.strip() or None, user["id"]),
                        )
                        audit_log("legal_entities", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"name": name})
                        st.success("Legal entity aggiunta.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")

    _edit_legal_entity(user)


def _edit_legal_entity(user):
    rows = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY name")
    if not rows:
        return
    options = {r["id"]: r["name"] for r in rows}
    with st.expander("✏️ Modifica / Elimina Legal Entity"):
        sel_id = st.selectbox("Seleziona", list(options.keys()), format_func=lambda x: options[x], key="edit_le_sel")
        row = fetchone("SELECT * FROM legal_entities WHERE id=?", (sel_id,))
        with st.form("edit_le"):
            name = st.text_input("Nome", value=row["name"])
            desc = st.text_area("Descrizione", value=row["description"] or "")
            col1, col2 = st.columns(2)
            save = col1.form_submit_button("Salva modifiche")
            delete = col2.form_submit_button("🗑️ Elimina", type="secondary")
            if save:
                old = dict(row)
                execute(
                    "UPDATE legal_entities SET name=?, description=?, updated_at=?, updated_by=? WHERE id=?",
                    (name, desc or None, datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("legal_entities", sel_id, "UPDATE", user["id"], old_value=old,
                          new_value={"name": name})
                st.success("Aggiornato.")
                st.rerun()
            if delete:
                execute(
                    "UPDATE legal_entities SET is_deleted=1, deleted_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("legal_entities", sel_id, "DELETE", user["id"])
                st.success("Eliminato.")
                st.rerun()


# ─── Processes ───────────────────────────────────────────────────────────────

def _processes_tab(user):
    import json
    import pandas as pd
    st.subheader("Processi")

    rows = fetchall("SELECT * FROM processes WHERE is_deleted=0 ORDER BY name")

    # Summary table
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
                "Nome": r["name"],
                "Descrizione": r["description"] or "—",
                "Documento": r["doc_original_name"] or "—",
                "Stato analisi": r["extraction_status"] or "none",
                "Rischi estratti": _risks_summary(r),
                "Controlli estratti": _controls_summary(r),
            })
        st.dataframe(pd.DataFrame(display), use_container_width=True, hide_index=True)
    else:
        st.info("Nessun processo presente.")

    # Per-process detail expanders
    for row in (rows or []):
        with st.expander(f"📄 {row['name']}"):
            _process_detail_panel(row, user)

    # Add new process form
    with st.expander("➕ Aggiungi Processo"):
        with st.form("add_proc"):
            name = st.text_input("Nome *")
            desc = st.text_area("Descrizione")
            if st.form_submit_button("Salva"):
                if not name:
                    st.error("Nome obbligatorio.")
                else:
                    try:
                        code = f"P-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                        cur = execute(
                            "INSERT INTO processes (code, name, regulatory_scope, description, created_by) VALUES (?,?,?,?,?)",
                            (code, name.strip(), "L262", desc.strip() or None, user["id"]),
                        )
                        audit_log("processes", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"code": code, "name": name})
                        st.success("Processo aggiunto.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")

    _edit_process(user)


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


def _process_detail_panel(row, user):
    import json
    import uuid
    import os
    from datetime import datetime as _dt
    from services.process_analysis_service import run_process_analysis

    proc_id = row["id"]
    # Re-fetch to get a fresh dict with all migrated columns
    row = dict(fetchone("SELECT * FROM processes WHERE id=?", (proc_id,)))
    status = row.get("extraction_status") or "none"

    badge_map = {
        "none": "⬜ Non analizzato",
        "pending": "🔄 Analisi in corso...",
        "done": "✅ Analizzato",
        "error": "❌ Errore",
    }
    st.caption(badge_map.get(status, status))
    if status == "error" and row.get("extraction_error"):
        st.error(f"Errore: {row['extraction_error']}")

    st.markdown("**Carica documento di processo (PDF)**")
    uploaded = st.file_uploader(
        "Seleziona PDF",
        type=["pdf"],
        key=f"proc_pdf_{proc_id}",
        help="Caricare il documento descrittivo del processo. docling estrarrà il testo e l'LLM identificherà rischi e controlli.",
    )

    col_upload, col_analyze = st.columns([2, 1])

    if uploaded is not None:
        if col_upload.button("💾 Salva PDF", key=f"save_pdf_{proc_id}"):
            UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "uploads"))
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            file_uuid = str(uuid.uuid4())
            file_path = os.path.join(UPLOAD_DIR, f"{file_uuid}_{uploaded.name}")
            with open(file_path, "wb") as f:
                f.write(uploaded.getbuffer())
            execute(
                """UPDATE processes
                   SET doc_file_uuid=?, doc_file_path=?, doc_original_name=?,
                       extraction_status='none', extracted_risks=NULL, extracted_controls=NULL,
                       doc_markdown=NULL, extracted_at=NULL,
                       updated_at=?, updated_by=?
                   WHERE id=?""",
                (file_uuid, file_path, uploaded.name,
                 _dt.now().isoformat(), user["id"], proc_id),
            )
            audit_log("processes", proc_id, "UPDATE", user["id"],
                      new_value={"doc_original_name": uploaded.name})
            st.success(f"PDF salvato: {uploaded.name}")
            st.rerun()

    if row.get("doc_original_name"):
        st.caption(f"📎 File corrente: **{row['doc_original_name']}**")

    can_analyze = bool(row.get("doc_file_path")) and status not in ("pending",)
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

    if status == "done":
        st.markdown("---")
        col_r, col_c = st.columns(2)

        with col_r:
            st.markdown("#### ⚠️ Rischi identificati")
            risks_raw = row.get("extracted_risks")
            if risks_raw:
                try:
                    risks = json.loads(risks_raw)
                    for risk in risks:
                        with st.container(border=True):
                            # Support both new format (id) and old format (name)
                            label = risk.get("id") or risk.get("name", "")
                            desc = risk.get("description", "")
                            st.markdown(f"**{label}** — {desc}" if label else desc)
                            cols = st.columns(2)
                            cat = risk.get("category") or risk.get("risk_type")
                            if cat:
                                cols[0].caption(f"Categoria: `{cat}`")
                            phase = risk.get("process_phase")
                            if phase:
                                cols[1].caption(f"Fase: `{phase}`")
                            driver = risk.get("likelihood_driver") or risk.get("severity")
                            if driver:
                                st.caption(f"Driver/Severità: `{driver}`")
                except Exception as e:
                    st.error(f"Errore nel rendering rischi: {e}")
            else:
                st.info("Nessun rischio estratto.")

        with col_c:
            st.markdown("#### 🎛️ Controlli")
            controls_raw = row.get("extracted_controls")
            if controls_raw:
                try:
                    controls = json.loads(controls_raw)
                    for ctrl in controls:
                        with st.container(border=True):
                            label = ctrl.get("id") or ctrl.get("name", "")
                            desc = ctrl.get("description", "")
                            st.markdown(f"**{label}** — {desc}" if label else desc)
                            cols = st.columns(2)
                            if ctrl.get("control_type"):
                                cols[0].caption(f"Tipo: `{ctrl['control_type']}`")
                            owner = ctrl.get("owner") or ctrl.get("control_owner_role")
                            if owner:
                                cols[1].caption(f"Owner: {owner}")
                            linked = ctrl.get("linked_risk_ids")
                            if linked:
                                st.caption(f"Rischi: {', '.join(linked)}")
                except Exception as e:
                    st.error(f"Errore nel rendering controlli: {e}")
            else:
                st.info("Nessun controllo estratto.")

        # Gaps section
        gaps_raw = row.get("extracted_gaps")
        if gaps_raw:
            try:
                gaps = json.loads(gaps_raw)
                if gaps:
                    st.markdown("#### 🔴 Gap rischio-controllo")
                    for gap in gaps:
                        with st.container(border=True):
                            st.markdown(f"**{gap.get('risk_id', '')}** — {gap.get('explanation', '')}")
            except Exception:
                pass

        if row.get("doc_markdown"):
            with st.expander("📃 Markdown estratto dal PDF"):
                md = row["doc_markdown"]
                st.markdown(md[:5000] + ("\n\n_[troncato...]_" if len(md) > 5000 else ""))


# ─── Procedures ──────────────────────────────────────────────────────────────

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


# ─── Risks ────────────────────────────────────────────────────────────────────

def _risks_tab(user):
    st.subheader("Rischi")

    rows = fetchall("SELECT * FROM risks WHERE is_deleted=0 ORDER BY name")
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])
        cols = [c for c in ["id", "name", "description", "type"] if c in df.columns]
        st.dataframe(df[cols], use_container_width=True, hide_index=True)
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


# ─── Controls ────────────────────────────────────────────────────────────────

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


# ─── RCA Matrix ──────────────────────────────────────────────────────────────

def _rca_matrix_tab(user):
    st.subheader("Matrice RCA — Abilita/Disabilita Controlli per Scope")

    scopes = ["L262", "L272", "CSRD", "Taxonomy"]
    scope = st.selectbox("Scope regolatorio", scopes, key="rca_scope")

    legal_entities = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY name")
    controls = fetchall("SELECT * FROM controls WHERE is_deleted=0 ORDER BY name")

    if not legal_entities or not controls:
        st.warning("Aggiungi Legal Entities e Controlli prima di configurare la matrice RCA.")
        return

    st.markdown(f"**Scope: {scope}** — Seleziona quali controlli sono applicabili per ogni legal entity.")

    for le in legal_entities:
        st.markdown(f"#### {le['name']}")
        for ctrl in controls:
            entry = fetchone(
                "SELECT * FROM rca_matrix_entries WHERE scope=? AND legal_entity_id=? AND control_id=?",
                (scope, le["id"], ctrl["id"]),
            )
            is_enabled = bool(entry["is_enabled"]) if entry else False
            new_val = st.checkbox(
                ctrl["name"],
                value=is_enabled,
                key=f"rca_{scope}_{le['id']}_{ctrl['id']}",
            )
            if new_val != is_enabled:
                if entry:
                    execute(
                        "UPDATE rca_matrix_entries SET is_enabled=?, updated_at=?, updated_by=? WHERE id=?",
                        (1 if new_val else 0, datetime.now().isoformat(), user["id"], entry["id"]),
                    )
                    audit_log("rca_matrix_entries", entry["id"], "UPDATE", user["id"],
                              old_value={"is_enabled": is_enabled}, new_value={"is_enabled": new_val})
                else:
                    cur = execute(
                        """INSERT INTO rca_matrix_entries
                           (scope, legal_entity_id, control_id, is_enabled, created_by)
                           VALUES (?,?,?,?,?)""",
                        (scope, le["id"], ctrl["id"], 1 if new_val else 0, user["id"]),
                    )
                    audit_log("rca_matrix_entries", cur.lastrowid, "INSERT", user["id"],
                              new_value={"scope": scope, "le": le["name"], "ctrl": ctrl["name"]})


# ─── Audit Log ───────────────────────────────────────────────────────────────

def _audit_log_tab(user):
    if user["role"] != "Admin":
        st.info("Solo gli Admin possono visualizzare l'Audit Log.")
        return

    st.subheader("Audit Log")

    col1, col2 = st.columns(2)
    table_filter = col1.text_input("Filtra per tabella")
    action_filter = col2.selectbox("Azione", ["Tutte", "INSERT", "UPDATE", "DELETE"])

    sql = """
        SELECT al.id, al.table_name, al.record_id, al.action,
               u.username as changed_by, al.changed_at, al.old_value, al.new_value
        FROM audit_logs al
        LEFT JOIN users u ON u.id = al.changed_by
        WHERE 1=1
    """
    params = []
    if table_filter:
        sql += " AND al.table_name LIKE ?"
        params.append(f"%{table_filter}%")
    if action_filter != "Tutte":
        sql += " AND al.action = ?"
        params.append(action_filter)
    sql += " ORDER BY al.id DESC LIMIT 500"

    rows = fetchall(sql, params)
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nessun log presente.")
