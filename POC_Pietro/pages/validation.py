import streamlit as st
import pandas as pd
from datetime import datetime
from db.database import fetchall, fetchone, execute, audit_log


def show():
    user = st.session_state["user"]
    if user["role"] not in ("UACEF", "Admin"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("🔍 Validazione Controlli (UACEF)")
    tab1, tab2, tab3 = st.tabs(["📋 Coda Validazione", "📝 Valida Occorrenze", "✔️ Validazione Finale"])

    with tab1:
        _validation_queue(user)
    with tab2:
        _validate_occurrences(user)
    with tab3:
        _final_validation(user)


def _validation_queue(user):
    st.subheader("Controlli in attesa di validazione")

    rows = fetchall("""
        SELECT cc.id, cc.status,
               camp.name as camp_name, camp.scope,
               le.code as le_code, le.name as le_name,
               c.code as ctrl_code, c.name as ctrl_name, c.frequency,
               u.full_name as owner_name,
               cv.id as validation_id, cv.validator_id, cv.taken_charge_at,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id) as total_occ,
               (SELECT COUNT(*) FROM occurrence_validations ov
                JOIN control_occurrences co ON co.id=ov.occurrence_id
                WHERE co.campaign_control_id=cc.id) as validated_occ
        FROM campaign_controls cc
        JOIN campaigns camp ON camp.id = cc.campaign_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN controls c ON c.id = cc.control_id
        LEFT JOIN users u ON u.id = c.owner_id
        LEFT JOIN control_validations cv ON cv.campaign_control_id=cc.id
        WHERE cc.status IN ('Validating','Closed')
        ORDER BY camp.name, le.code, c.code
    """)

    if not rows:
        st.info("Nessun controllo da validare.")
        return

    df = pd.DataFrame([dict(r) for r in rows])
    display_cols = ["id", "camp_name", "le_code", "ctrl_code", "ctrl_name",
                    "status", "owner_name", "total_occ", "validated_occ"]
    st.dataframe(df[display_cols], use_container_width=True, hide_index=True)

    # Take charge
    unassigned = [r for r in rows if not r["validation_id"]]
    if unassigned:
        st.markdown("---")
        st.subheader("Prendi in carico")
        opts = {r["id"]: f"{r['ctrl_code']} | {r['le_name']} | {r['camp_name']}" for r in unassigned}
        cc_sel = st.selectbox("Seleziona controllo", list(opts.keys()),
                              format_func=lambda x: opts[x], key="takecharge_sel")
        if st.button("✋ Prendi in carico", key="takecharge_btn"):
            cur = execute(
                """INSERT INTO control_validations
                   (campaign_control_id, validator_id, taken_charge_at, created_by)
                   VALUES (?,?,?,?)""",
                (cc_sel, user["id"], datetime.now().isoformat(), user["id"]),
            )
            audit_log("control_validations", cur.lastrowid, "INSERT", user["id"],
                      new_value={"campaign_control_id": cc_sel, "validator": user["id"]})
            st.success("Preso in carico.")
            st.rerun()


def _validate_occurrences(user):
    st.subheader("Valida occorrenze")

    # Controls taken charge by this user (or admin sees all)
    if user["role"] == "Admin":
        ccs = fetchall("""
            SELECT cc.id, c.code as ctrl_code, c.name as ctrl_name,
                   le.name as le_name, camp.name as camp_name
            FROM campaign_controls cc
            JOIN controls c ON c.id = cc.control_id
            JOIN legal_entities le ON le.id = cc.legal_entity_id
            JOIN campaigns camp ON camp.id = cc.campaign_id
            JOIN control_validations cv ON cv.campaign_control_id = cc.id
            WHERE cc.status IN ('Validating','Closed')
        """)
    else:
        ccs = fetchall("""
            SELECT cc.id, c.code as ctrl_code, c.name as ctrl_name,
                   le.name as le_name, camp.name as camp_name
            FROM campaign_controls cc
            JOIN controls c ON c.id = cc.control_id
            JOIN legal_entities le ON le.id = cc.legal_entity_id
            JOIN campaigns camp ON camp.id = cc.campaign_id
            JOIN control_validations cv ON cv.campaign_control_id = cc.id
            WHERE cc.status IN ('Validating','Closed') AND cv.validator_id=?
        """, (user["id"],))

    if not ccs:
        st.info("Nessun controllo preso in carico.")
        return

    opts = {r["id"]: f"{r['ctrl_code']} | {r['le_name']} | {r['camp_name']}" for r in ccs}
    cc_sel = st.selectbox("Controllo", list(opts.keys()), format_func=lambda x: opts[x], key="val_occ_cc")

    occurrences = fetchall("""
        SELECT co.*, ov.id as ov_id, ov.outcome as val_outcome, ov.notes as val_notes
        FROM control_occurrences co
        LEFT JOIN occurrence_validations ov ON ov.occurrence_id=co.id
        WHERE co.campaign_control_id=?
        ORDER BY co.period_start
    """, (cc_sel,))

    if not occurrences:
        st.info("Nessuna occorrenza.")
        return

    for occ in occurrences:
        with st.expander(
            f"📅 {occ['period_start']} → {occ['period_end']} | Esito CO: `{occ['outcome'] or 'N/D'}` | Val: `{occ['val_outcome'] or 'non validata'}`"
        ):
            # Evidence files
            files = fetchall("SELECT * FROM evidence_files WHERE occurrence_id=?", (occ["id"],))
            if files:
                st.caption(f"📎 Allegati: {', '.join(f['original_name'] for f in files)}")
            else:
                st.caption("Nessun allegato.")

            if occ["status"] not in ("Validating", "Closed") and not occ["ov_id"]:
                st.warning("Occorrenza non ancora sottomessa dal Control Owner.")
                continue

            with st.form(f"val_occ_{occ['id']}"):
                val_outcome = st.selectbox(
                    "Esito validazione",
                    ["OK", "KO", "NotProvided"],
                    index=["OK", "KO", "NotProvided"].index(occ["val_outcome"]) if occ["val_outcome"] else 0,
                )
                val_notes = st.text_area("Note validazione", value=occ["val_notes"] or "")
                if st.form_submit_button("Salva validazione occorrenza"):
                    if occ["ov_id"]:
                        execute(
                            """UPDATE occurrence_validations
                               SET outcome=?, notes=?, validated_at=?, updated_at=?, updated_by=?
                               WHERE id=?""",
                            (val_outcome, val_notes or None, datetime.now().isoformat(),
                             datetime.now().isoformat(), user["id"], occ["ov_id"]),
                        )
                        audit_log("occurrence_validations", occ["ov_id"], "UPDATE", user["id"],
                                  new_value={"outcome": val_outcome})
                    else:
                        cur = execute(
                            """INSERT INTO occurrence_validations
                               (occurrence_id, validator_id, outcome, notes, validated_at, created_by)
                               VALUES (?,?,?,?,?,?)""",
                            (occ["id"], user["id"], val_outcome, val_notes or None,
                             datetime.now().isoformat(), user["id"]),
                        )
                        audit_log("occurrence_validations", cur.lastrowid, "INSERT", user["id"],
                                  new_value={"occurrence_id": occ["id"], "outcome": val_outcome})
                    st.success("Validazione occorrenza salvata.")
                    st.rerun()


def _final_validation(user):
    st.subheader("Validazione finale campagna-controllo")

    if user["role"] == "Admin":
        ccs = fetchall("""
            SELECT cc.id, c.code as ctrl_code, c.name as ctrl_name,
                   le.name as le_name, camp.name as camp_name, cc.status,
                   cv.id as cv_id, cv.efficacy_rating
            FROM campaign_controls cc
            JOIN controls c ON c.id = cc.control_id
            JOIN legal_entities le ON le.id = cc.legal_entity_id
            JOIN campaigns camp ON camp.id = cc.campaign_id
            LEFT JOIN control_validations cv ON cv.campaign_control_id=cc.id
            WHERE cc.status IN ('Validating','Closed')
        """)
    else:
        ccs = fetchall("""
            SELECT cc.id, c.code as ctrl_code, c.name as ctrl_name,
                   le.name as le_name, camp.name as camp_name, cc.status,
                   cv.id as cv_id, cv.efficacy_rating
            FROM campaign_controls cc
            JOIN controls c ON c.id = cc.control_id
            JOIN legal_entities le ON le.id = cc.legal_entity_id
            JOIN campaigns camp ON camp.id = cc.campaign_id
            LEFT JOIN control_validations cv ON cv.campaign_control_id=cc.id
            WHERE cc.status IN ('Validating','Closed') AND cv.validator_id=?
        """, (user["id"],))

    if not ccs:
        st.info("Nessun controllo disponibile per validazione finale.")
        return

    opts = {r["id"]: f"{r['ctrl_code']} | {r['le_name']} | [{r['status']}]" for r in ccs}
    cc_sel = st.selectbox("Controllo", list(opts.keys()), format_func=lambda x: opts[x], key="final_val_cc")
    cc_row = next(r for r in ccs if r["id"] == cc_sel)

    # Check all occurrences are validated
    total_occ = fetchone("SELECT COUNT(*) as n FROM control_occurrences WHERE campaign_control_id=?", (cc_sel,))["n"]
    validated_occ = fetchone("""
        SELECT COUNT(*) as n FROM occurrence_validations ov
        JOIN control_occurrences co ON co.id=ov.occurrence_id
        WHERE co.campaign_control_id=?
    """, (cc_sel,))["n"]

    st.info(f"Occorrenze validate: {validated_occ}/{total_occ}")

    if validated_occ < total_occ:
        st.warning("Validare tutte le occorrenze prima della validazione finale.")

    with st.form("final_val_form"):
        ratings = ["Effective", "PartiallyEffective", "PartiallyIneffective",
                   "Ineffective", "InProgress", "NotApplicable"]
        current_rating = cc_row["efficacy_rating"] or "InProgress"
        rating = st.selectbox("Rating di efficacia", ratings,
                              index=ratings.index(current_rating) if current_rating in ratings else 0)
        final_notes = st.text_area("Note finali")
        close_control = st.checkbox("Chiudi il controllo (passa a Closed)")

        if st.form_submit_button("Salva validazione finale"):
            if cc_row["cv_id"]:
                execute(
                    """UPDATE control_validations
                       SET efficacy_rating=?, final_notes=?, validated_at=?, updated_at=?, updated_by=?
                       WHERE id=?""",
                    (rating, final_notes or None, datetime.now().isoformat(),
                     datetime.now().isoformat(), user["id"], cc_row["cv_id"]),
                )
                audit_log("control_validations", cc_row["cv_id"], "UPDATE", user["id"],
                          new_value={"efficacy_rating": rating})
            else:
                cur = execute(
                    """INSERT INTO control_validations
                       (campaign_control_id, validator_id, taken_charge_at, efficacy_rating,
                        final_notes, validated_at, created_by)
                       VALUES (?,?,?,?,?,?,?)""",
                    (cc_sel, user["id"], datetime.now().isoformat(), rating,
                     final_notes or None, datetime.now().isoformat(), user["id"]),
                )
                audit_log("control_validations", cur.lastrowid, "INSERT", user["id"],
                          new_value={"efficacy_rating": rating, "campaign_control_id": cc_sel})

            if close_control:
                execute(
                    "UPDATE campaign_controls SET status='Closed', updated_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), user["id"], cc_sel),
                )
                audit_log("campaign_controls", cc_sel, "UPDATE", user["id"],
                          new_value={"status": "Closed"})

            st.success("Validazione finale salvata.")
            st.rerun()
