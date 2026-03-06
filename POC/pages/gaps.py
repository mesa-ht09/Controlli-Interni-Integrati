import streamlit as st
import pandas as pd
from datetime import datetime
from db.database import fetchall, fetchone, execute, audit_log


def show():
    user = st.session_state["user"]
    if user["role"] not in ("UACEF", "Admin", "ControlOwner"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("⚡ Gap Management")
    tab1, tab2, tab3 = st.tabs(["📋 Lista Gap", "➕ Apri Gap", "🔧 Azioni di Mitigazione"])

    with tab1:
        _gap_list(user)
    with tab2:
        _open_gap(user)
    with tab3:
        _mitigation_actions(user)


def _gap_list(user):
    st.subheader("Gap aperti")

    rows = fetchall("""
        SELECT g.id, g.title, g.status, g.opened_at, g.closed_at,
               c.code as ctrl_code, c.name as ctrl_name,
               le.name as le_name, camp.name as camp_name,
               u.full_name as opened_by_name,
               (SELECT COUNT(*) FROM mitigation_actions ma WHERE ma.gap_id=g.id AND ma.is_deleted=0) as action_count
        FROM gaps g
        JOIN campaign_controls cc ON cc.id = g.campaign_control_id
        JOIN controls c ON c.id = cc.control_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN campaigns camp ON camp.id = cc.campaign_id
        LEFT JOIN users u ON u.id = g.opened_by
        WHERE g.is_deleted=0
        ORDER BY g.opened_at DESC
    """)

    if not rows:
        st.info("Nessun gap aperto.")
        return

    df = pd.DataFrame([dict(r) for r in rows])
    st.dataframe(
        df[["id", "camp_name", "le_name", "ctrl_code", "ctrl_name", "title",
            "status", "opened_at", "closed_at", "action_count"]],
        use_container_width=True, hide_index=True,
    )

    # Close gap
    open_gaps = [r for r in rows if r["status"] != "Closed"]
    if open_gaps and user["role"] in ("UACEF", "Admin"):
        st.markdown("---")
        opts = {r["id"]: f"[{r['status']}] {r['title']} — {r['ctrl_code']}" for r in open_gaps}
        gap_sel = st.selectbox("Chiudi gap", list(opts.keys()), format_func=lambda x: opts[x], key="close_gap_sel")
        if st.button("✅ Chiudi gap selezionato"):
            execute(
                "UPDATE gaps SET status='Closed', closed_at=?, closed_by=?, updated_at=?, updated_by=? WHERE id=?",
                (datetime.now().isoformat(), user["id"],
                 datetime.now().isoformat(), user["id"], gap_sel),
            )
            audit_log("gaps", gap_sel, "UPDATE", user["id"], new_value={"status": "Closed"})
            st.success("Gap chiuso.")
            st.rerun()


def _open_gap(user):
    st.subheader("Apri nuovo gap")
    st.info("Un gap può essere aperto solo su un controllo in stato Validating o Closed.")

    eligible_ccs = fetchall("""
        SELECT cc.id,
               c.code as ctrl_code, c.name as ctrl_name,
               le.name as le_name, camp.name as camp_name, cc.status
        FROM campaign_controls cc
        JOIN controls c ON c.id = cc.control_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN campaigns camp ON camp.id = cc.campaign_id
        WHERE cc.status IN ('Validating','Closed')
        ORDER BY camp.name, le.name, c.code
    """)

    if not eligible_ccs:
        st.warning("Nessun controllo in stato Validating o Closed disponibile.")
        return

    opts = {r["id"]: f"{r['ctrl_code']} | {r['le_name']} | {r['camp_name']} [{r['status']}]"
            for r in eligible_ccs}
    with st.form("open_gap"):
        cc_id = st.selectbox("Controllo *", list(opts.keys()), format_func=lambda x: opts[x])
        title = st.text_input("Titolo gap *")
        description = st.text_area("Descrizione")
        if st.form_submit_button("Apri gap"):
            if not title:
                st.error("Il titolo è obbligatorio.")
            else:
                cur = execute(
                    """INSERT INTO gaps
                       (campaign_control_id, title, description, status, opened_by, opened_at, created_by)
                       VALUES (?,?,?,?,?,?,?)""",
                    (cc_id, title.strip(), description.strip() or None,
                     "Open", user["id"], datetime.now().isoformat(), user["id"]),
                )
                audit_log("gaps", cur.lastrowid, "INSERT", user["id"],
                          new_value={"title": title, "campaign_control_id": cc_id})
                st.success(f"Gap aperto: {title}")
                st.rerun()


def _mitigation_actions(user):
    st.subheader("Azioni di mitigazione")

    gaps = fetchall("""
        SELECT g.id, g.title, g.status,
               c.code as ctrl_code, le.name as le_name
        FROM gaps g
        JOIN campaign_controls cc ON cc.id=g.campaign_control_id
        JOIN controls c ON c.id=cc.control_id
        JOIN legal_entities le ON le.id=cc.legal_entity_id
        WHERE g.is_deleted=0
        ORDER BY g.opened_at DESC
    """)

    if not gaps:
        st.info("Nessun gap disponibile.")
        return

    opts = {r["id"]: f"[{r['status']}] {r['title']} — {r['ctrl_code']} | {r['le_name']}" for r in gaps}
    gap_sel = st.selectbox("Gap", list(opts.keys()), format_func=lambda x: opts[x], key="ma_gap_sel")

    actions = fetchall("""
        SELECT ma.*, u.full_name as owner_name
        FROM mitigation_actions ma
        LEFT JOIN users u ON u.id=ma.owner_id
        WHERE ma.gap_id=? AND ma.is_deleted=0
        ORDER BY ma.due_date
    """, (gap_sel,))

    if actions:
        df = pd.DataFrame([dict(r) for r in actions])
        st.dataframe(df[["id", "title", "status", "due_date", "owner_name"]], use_container_width=True, hide_index=True)

        # Update status of existing actions
        act_opts = {r["id"]: f"{r['title']} [{r['status']}]" for r in actions}
        act_sel = st.selectbox("Aggiorna stato azione", list(act_opts.keys()),
                               format_func=lambda x: act_opts[x], key="upd_ma_sel")
        col1, col2 = st.columns(2)
        if col1.button("▶️ InProgress", key="ma_inprog"):
            execute("UPDATE mitigation_actions SET status='InProgress', updated_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), user["id"], act_sel))
            st.rerun()
        if col2.button("✅ Closed", key="ma_close"):
            execute("UPDATE mitigation_actions SET status='Closed', closed_at=?, updated_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), datetime.now().isoformat(), user["id"], act_sel))
            st.rerun()
    else:
        st.info("Nessuna azione di mitigazione per questo gap.")

    st.markdown("---")
    users_all = fetchall("SELECT id, full_name FROM users WHERE is_deleted=0 ORDER BY full_name")
    user_opts = {r["id"]: r["full_name"] for r in users_all}

    with st.expander("➕ Aggiungi azione di mitigazione"):
        with st.form("add_ma"):
            title = st.text_input("Titolo *")
            description = st.text_area("Descrizione")
            due_date = st.date_input("Scadenza")
            owner_id = st.selectbox("Responsabile", list(user_opts.keys()),
                                    format_func=lambda x: user_opts[x]) if user_opts else None
            if st.form_submit_button("Aggiungi"):
                if not title:
                    st.error("Il titolo è obbligatorio.")
                else:
                    cur = execute(
                        """INSERT INTO mitigation_actions
                           (gap_id, title, description, due_date, owner_id, status, created_by)
                           VALUES (?,?,?,?,?,?,?)""",
                        (gap_sel, title.strip(), description.strip() or None,
                         due_date.isoformat() if due_date else None,
                         owner_id, "Open", user["id"]),
                    )
                    audit_log("mitigation_actions", cur.lastrowid, "INSERT", user["id"],
                              new_value={"gap_id": gap_sel, "title": title})
                    st.success("Azione aggiunta.")
                    st.rerun()
