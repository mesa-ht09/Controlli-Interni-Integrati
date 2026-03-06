import streamlit as st
from db.database import fetchall, fetchone, execute, audit_log
from datetime import datetime


def show():
    user = st.session_state["user"]
    if user["role"] not in ("Admin", "UACEF"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("⚙️ Setup — Dati Master")
    tab1, tab2, tab3, tab4 = st.tabs(["🏢 Legal Entities", "🔄 Processi", "🎛️ Controlli", "📐 Matrice RCA"])

    with tab1:
        _legal_entities_tab(user)
    with tab2:
        _processes_tab(user)
    with tab3:
        _controls_tab(user)
    with tab4:
        _rca_matrix_tab(user)


# ─── Legal Entities ──────────────────────────────────────────────────────────

def _legal_entities_tab(user):
    st.subheader("Legal Entities")

    rows = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY code")
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])[["id", "code", "name", "description"]]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nessuna legal entity presente.")

    with st.expander("➕ Aggiungi Legal Entity"):
        with st.form("add_le"):
            code = st.text_input("Codice *")
            name = st.text_input("Nome *")
            desc = st.text_area("Descrizione")
            if st.form_submit_button("Salva"):
                if not code or not name:
                    st.error("Codice e Nome sono obbligatori.")
                else:
                    try:
                        cur = execute(
                            "INSERT INTO legal_entities (code, name, description, created_by) VALUES (?,?,?,?)",
                            (code.strip(), name.strip(), desc.strip() or None, user["id"]),
                        )
                        audit_log("legal_entities", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"code": code, "name": name})
                        st.success("Legal entity aggiunta.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")

    _edit_legal_entity(user)


def _edit_legal_entity(user):
    rows = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY code")
    if not rows:
        return
    options = {r["id"]: f"{r['code']} — {r['name']}" for r in rows}
    with st.expander("✏️ Modifica / Elimina Legal Entity"):
        sel_id = st.selectbox("Seleziona", list(options.keys()), format_func=lambda x: options[x], key="edit_le_sel")
        row = fetchone("SELECT * FROM legal_entities WHERE id=?", (sel_id,))
        with st.form("edit_le"):
            code = st.text_input("Codice", value=row["code"])
            name = st.text_input("Nome", value=row["name"])
            desc = st.text_area("Descrizione", value=row["description"] or "")
            col1, col2 = st.columns(2)
            save = col1.form_submit_button("Salva modifiche")
            delete = col2.form_submit_button("🗑️ Elimina", type="secondary")
            if save:
                old = dict(row)
                execute(
                    "UPDATE legal_entities SET code=?, name=?, description=?, updated_at=?, updated_by=? WHERE id=?",
                    (code, name, desc or None, datetime.now().isoformat(), user["id"], sel_id),
                )
                audit_log("legal_entities", sel_id, "UPDATE", user["id"], old_value=old,
                          new_value={"code": code, "name": name})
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
    st.subheader("Processi")
    rows = fetchall("SELECT * FROM processes WHERE is_deleted=0 ORDER BY code")
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])[["id", "code", "name", "regulatory_scope"]]
        st.dataframe(df, use_container_width=True, hide_index=True)

    with st.expander("➕ Aggiungi Processo"):
        with st.form("add_proc"):
            code = st.text_input("Codice *")
            name = st.text_input("Nome *")
            scope = st.selectbox("Scope regolatorio", ["L262", "L272", "CSRD", "Taxonomy"])
            desc = st.text_area("Descrizione")
            if st.form_submit_button("Salva"):
                if not code or not name:
                    st.error("Codice e Nome obbligatori.")
                else:
                    try:
                        cur = execute(
                            "INSERT INTO processes (code, name, regulatory_scope, description, created_by) VALUES (?,?,?,?,?)",
                            (code.strip(), name.strip(), scope, desc.strip() or None, user["id"]),
                        )
                        audit_log("processes", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"code": code, "name": name, "scope": scope})
                        st.success("Processo aggiunto.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")


# ─── Controls ────────────────────────────────────────────────────────────────

def _controls_tab(user):
    st.subheader("Controlli")
    rows = fetchall("""
        SELECT c.id, c.code, c.name, c.frequency,
               u.full_name as owner_name
        FROM controls c
        LEFT JOIN users u ON u.id = c.owner_id
        WHERE c.is_deleted=0
        ORDER BY c.code
    """)
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)

    owners = fetchall("SELECT id, full_name FROM users WHERE role IN ('ControlOwner','ControlAnnex') AND is_deleted=0")
    owner_opts = {r["id"]: r["full_name"] for r in owners}
    annexes = {r["id"]: r["full_name"] for r in owners}

    risks = fetchall("SELECT id, code, name FROM risks WHERE is_deleted=0 ORDER BY code")
    risk_opts = {r["id"]: f"{r['code']} — {r['name']}" for r in risks}

    activities = fetchall("SELECT id, code, name FROM activities WHERE is_deleted=0 ORDER BY code")
    act_opts = {r["id"]: f"{r['code']} — {r['name']}" for r in activities}

    with st.expander("➕ Aggiungi Controllo"):
        with st.form("add_ctrl"):
            code = st.text_input("Codice *")
            name = st.text_input("Nome *")
            desc = st.text_area("Descrizione")
            freq = st.selectbox("Frequenza", ["Daily", "Weekly", "Decade", "Monthly", "Quarterly", "SemiAnnual", "Annual"])
            owner_id = st.selectbox("Control Owner", list(owner_opts.keys()), format_func=lambda x: owner_opts[x]) if owner_opts else None
            annex_id = st.selectbox("Control Annex", list(annexes.keys()), format_func=lambda x: annexes[x]) if annexes else None
            risk_id = st.selectbox("Rischio", [None] + list(risk_opts.keys()),
                                   format_func=lambda x: "(nessuno)" if x is None else risk_opts[x])
            act_id = st.selectbox("Attività", [None] + list(act_opts.keys()),
                                  format_func=lambda x: "(nessuno)" if x is None else act_opts[x])
            if st.form_submit_button("Salva"):
                if not code or not name:
                    st.error("Codice e Nome obbligatori.")
                else:
                    try:
                        cur = execute(
                            """INSERT INTO controls
                               (code, name, description, frequency, owner_id, annex_id, risk_id, activity_id, created_by)
                               VALUES (?,?,?,?,?,?,?,?,?)""",
                            (code.strip(), name.strip(), desc or None, freq,
                             owner_id, annex_id, risk_id, act_id, user["id"]),
                        )
                        audit_log("controls", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"code": code, "name": name, "frequency": freq})
                        st.success("Controllo aggiunto.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")


# ─── RCA Matrix ──────────────────────────────────────────────────────────────

def _rca_matrix_tab(user):
    st.subheader("Matrice RCA — Abilita/Disabilita Controlli per Scope")

    scopes = ["L262", "L272", "CSRD", "Taxonomy"]
    scope = st.selectbox("Scope regolatorio", scopes, key="rca_scope")

    legal_entities = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY code")
    controls = fetchall("SELECT * FROM controls WHERE is_deleted=0 ORDER BY code")

    if not legal_entities or not controls:
        st.warning("Aggiungi Legal Entities e Controlli prima di configurare la matrice RCA.")
        return

    st.markdown(f"**Scope: {scope}** — Seleziona quali controlli sono applicabili per ogni legal entity.")

    for le in legal_entities:
        st.markdown(f"#### {le['code']} — {le['name']}")
        for ctrl in controls:
            entry = fetchone(
                "SELECT * FROM rca_matrix_entries WHERE scope=? AND legal_entity_id=? AND control_id=?",
                (scope, le["id"], ctrl["id"]),
            )
            is_enabled = bool(entry["is_enabled"]) if entry else False
            new_val = st.checkbox(
                f"{ctrl['code']} — {ctrl['name']} ({ctrl['frequency']})",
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
                              new_value={"scope": scope, "le": le["code"], "ctrl": ctrl["code"]})
