import streamlit as st
import pandas as pd
from datetime import datetime
from db.database import fetchall, fetchone, execute, audit_log


def show():
    user = st.session_state["user"]
    if user["role"] not in ("ControlOwner", "ControlAnnex", "Admin"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("✅ Controlli — Rendicontazione Occorrenze")
    tab1, tab2 = st.tabs(["📋 Le mie occorrenze", "📤 Invia occorrenza"])

    with tab1:
        _occurrence_list(user)
    with tab2:
        _occurrence_submit(user)


def _occurrence_list(user):
    st.subheader("Occorrenze assegnate")

    # Admin sees all; ControlOwner/Annex sees own
    if user["role"] == "Admin":
        sql = """
            SELECT co.id, co.period_start, co.period_end, co.status, co.outcome,
                   co.submitted_at, co.campaign_control_id,
                   c.code as ctrl_code, c.name as ctrl_name,
                   le.name as le_name, camp.name as camp_name,
                   u.full_name as owner_name
            FROM control_occurrences co
            JOIN campaign_controls cc ON cc.id = co.campaign_control_id
            JOIN controls c ON c.id = cc.control_id
            JOIN legal_entities le ON le.id = cc.legal_entity_id
            JOIN campaigns camp ON camp.id = cc.campaign_id
            LEFT JOIN users u ON u.id = c.owner_id
            ORDER BY co.period_start DESC
            LIMIT 200
        """
        rows = fetchall(sql)
    else:
        sql = """
            SELECT co.id, co.period_start, co.period_end, co.status, co.outcome,
                   co.submitted_at, co.campaign_control_id,
                   c.code as ctrl_code, c.name as ctrl_name,
                   le.name as le_name, camp.name as camp_name
            FROM control_occurrences co
            JOIN campaign_controls cc ON cc.id = co.campaign_control_id
            JOIN controls c ON c.id = cc.control_id
            JOIN legal_entities le ON le.id = cc.legal_entity_id
            JOIN campaigns camp ON camp.id = cc.campaign_id
            WHERE c.owner_id=? OR c.annex_id=?
            ORDER BY co.period_start DESC
            LIMIT 200
        """
        rows = fetchall(sql, (user["id"], user["id"]))

    if not rows:
        st.info("Nessuna occorrenza trovata.")
        return

    df = pd.DataFrame([dict(r) for r in rows])
    cols = ["id", "camp_name", "le_name", "ctrl_code", "ctrl_name",
            "period_start", "period_end", "status", "outcome", "submitted_at"]
    if "owner_name" in df.columns:
        cols.append("owner_name")
    st.dataframe(df[cols], use_container_width=True, hide_index=True)


def _occurrence_submit(user):
    st.subheader("Invia / Aggiorna Occorrenza")

    # Find open occurrences for this user's controls
    if user["role"] == "Admin":
        open_occ = fetchall("""
            SELECT co.id, co.period_start, co.period_end,
                   c.code as ctrl_code, c.name as ctrl_name, le.name as le_name
            FROM control_occurrences co
            JOIN campaign_controls cc ON cc.id = co.campaign_control_id
            JOIN controls c ON c.id = cc.control_id
            JOIN legal_entities le ON le.id = cc.legal_entity_id
            WHERE co.status IN ('Open','InProgress')
            ORDER BY co.period_start
        """)
    else:
        open_occ = fetchall("""
            SELECT co.id, co.period_start, co.period_end,
                   c.code as ctrl_code, c.name as ctrl_name, le.name as le_name
            FROM control_occurrences co
            JOIN campaign_controls cc ON cc.id = co.campaign_control_id
            JOIN controls c ON c.id = cc.control_id
            JOIN legal_entities le ON le.id = cc.legal_entity_id
            WHERE co.status IN ('Open','InProgress')
              AND (c.owner_id=? OR c.annex_id=?)
            ORDER BY co.period_start
        """, (user["id"], user["id"]))

    if not open_occ:
        st.info("Nessuna occorrenza aperta da rendicontare.")
        return

    opts = {r["id"]: f"{r['ctrl_code']} | {r['le_name']} | {r['period_start']} → {r['period_end']}"
            for r in open_occ}
    occ_id = st.selectbox("Seleziona occorrenza", list(opts.keys()),
                          format_func=lambda x: opts[x], key="submit_occ_sel")

    occ = fetchone("SELECT * FROM control_occurrences WHERE id=?", (occ_id,))
    existing_files = fetchall("SELECT * FROM evidence_files WHERE occurrence_id=?", (occ_id,))

    if existing_files:
        st.caption(f"📎 File già allegati: {', '.join(f['original_name'] for f in existing_files)}")

    with st.form("submit_occ"):
        outcome = st.selectbox("Esito *", ["OK", "KO", "NotProvided"],
                               index=["OK", "KO", "NotProvided"].index(occ["outcome"]) if occ["outcome"] else 0)
        notes = st.text_area("Note", value=occ["notes"] or "")
        uploaded_files = st.file_uploader(
            "Allegati (pdf, xlsx, docx, png, jpg, jpeg — max 20MB)",
            accept_multiple_files=True,
            type=["pdf", "xlsx", "docx", "png", "jpg", "jpeg"],
        )
        if st.form_submit_button("Invia occorrenza"):
            old = dict(occ)
            execute(
                """UPDATE control_occurrences
                   SET outcome=?, notes=?, status='Validating', submitted_at=?, submitted_by=?,
                       updated_at=?, updated_by=?
                   WHERE id=?""",
                (outcome, notes or None, datetime.now().isoformat(), user["id"],
                 datetime.now().isoformat(), user["id"], occ_id),
            )
            audit_log("control_occurrences", occ_id, "UPDATE", user["id"],
                      old_value=old, new_value={"outcome": outcome, "status": "Validating"})

            # Upload evidence
            saved = 0
            errors = []
            for f in (uploaded_files or []):
                try:
                    import sys, os
                    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                    from streamlit_app import save_evidence
                    save_evidence(f, occ_id, user["id"])
                    saved += 1
                except Exception as e:
                    errors.append(str(e))

            # Update campaign_control status
            _update_campaign_control_status(occ["campaign_control_id"], user["id"])

            msg = f"Occorrenza inviata con esito **{outcome}**."
            if saved:
                msg += f" {saved} file allegati."
            if errors:
                msg += f" Errori upload: {'; '.join(errors)}"
            st.success(msg)
            st.rerun()


def _update_campaign_control_status(cc_id: int, user_id: int):
    """Move campaign_control to Validating when all occurrences are submitted."""
    total = fetchone("SELECT COUNT(*) as n FROM control_occurrences WHERE campaign_control_id=?", (cc_id,))["n"]
    submitted = fetchone(
        "SELECT COUNT(*) as n FROM control_occurrences WHERE campaign_control_id=? AND status NOT IN ('Open','InProgress')",
        (cc_id,),
    )["n"]

    if total > 0 and submitted >= total:
        execute(
            "UPDATE campaign_controls SET status='Validating', updated_at=?, updated_by=? WHERE id=? AND status!='Closed'",
            (datetime.now().isoformat(), user_id, cc_id),
        )
        audit_log("campaign_controls", cc_id, "UPDATE", user_id,
                  new_value={"status": "Validating"})
    elif submitted > 0:
        execute(
            "UPDATE campaign_controls SET status='InProgress', updated_at=?, updated_by=? WHERE id=? AND status='Open'",
            (datetime.now().isoformat(), user_id, cc_id),
        )
