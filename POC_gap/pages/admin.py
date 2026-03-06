import streamlit as st
import bcrypt
from db.database import fetchall, fetchone, execute, audit_log
from datetime import datetime


def show():
    user = st.session_state["user"]
    if user["role"] != "Admin":
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("👥 Admin — Gestione Utenti")
    tab1, tab2 = st.tabs(["👤 Utenti", "📜 Audit Log"])

    with tab1:
        _users_tab(user)
    with tab2:
        _audit_log_tab()


def _users_tab(current_user):
    rows = fetchall("SELECT id, username, full_name, email, role FROM users WHERE is_deleted=0 ORDER BY username")
    if rows:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)

    with st.expander("➕ Aggiungi Utente"):
        with st.form("add_user"):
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
                            (username.strip(), pw_hash, full_name.strip(), email.strip() or None,
                             role, current_user["id"]),
                        )
                        audit_log("users", cur.lastrowid, "INSERT", current_user["id"],
                                  new_value={"username": username, "role": role})
                        st.success("Utente creato.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore: {e}")

    users = fetchall("SELECT id, username, full_name, role FROM users WHERE is_deleted=0 ORDER BY username")
    if not users:
        return
    opts = {r["id"]: f"{r['username']} — {r['full_name']} ({r['role']})" for r in users}

    with st.expander("✏️ Modifica / Disabilita Utente"):
        sel_id = st.selectbox("Seleziona", list(opts.keys()), format_func=lambda x: opts[x], key="edit_user_sel")
        row = fetchone("SELECT * FROM users WHERE id=?", (sel_id,))
        with st.form("edit_user"):
            full_name = st.text_input("Nome completo", value=row["full_name"])
            email = st.text_input("Email", value=row["email"] or "")
            role = st.selectbox("Ruolo", ["Admin", "UACEF", "ControlOwner", "ControlAnnex"],
                                index=["Admin", "UACEF", "ControlOwner", "ControlAnnex"].index(row["role"]))
            new_pw = st.text_input("Nuova password (lascia vuoto per non cambiare)", type="password")
            col1, col2 = st.columns(2)
            save = col1.form_submit_button("Salva modifiche")
            disable = col2.form_submit_button("🚫 Disabilita utente", type="secondary")

            if save:
                old = dict(row)
                if new_pw:
                    pw_hash = bcrypt.hashpw(new_pw.encode(), bcrypt.gensalt()).decode()
                    execute(
                        """UPDATE users SET full_name=?, email=?, role=?, password_hash=?,
                           updated_at=?, updated_by=? WHERE id=?""",
                        (full_name, email or None, role, pw_hash,
                         datetime.now().isoformat(), current_user["id"], sel_id),
                    )
                else:
                    execute(
                        "UPDATE users SET full_name=?, email=?, role=?, updated_at=?, updated_by=? WHERE id=?",
                        (full_name, email or None, role, datetime.now().isoformat(), current_user["id"], sel_id),
                    )
                audit_log("users", sel_id, "UPDATE", current_user["id"], old_value=old,
                          new_value={"full_name": full_name, "role": role})
                st.success("Utente aggiornato.")
                st.rerun()

            if disable:
                if sel_id == current_user["id"]:
                    st.error("Non puoi disabilitare il tuo account.")
                else:
                    execute(
                        "UPDATE users SET is_deleted=1, deleted_at=?, updated_by=? WHERE id=?",
                        (datetime.now().isoformat(), current_user["id"], sel_id),
                    )
                    audit_log("users", sel_id, "DELETE", current_user["id"])
                    st.success("Utente disabilitato.")
                    st.rerun()


def _audit_log_tab():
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
