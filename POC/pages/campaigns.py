import streamlit as st
import pandas as pd
from datetime import date
from db.database import fetchall, fetchone, execute, audit_log
from services.campaign_service import create_campaign, get_campaign_monitoring

# ─── Color tokens ─────────────────────────────────────────────────────────────
_CAMPAIGN_STATUS_STYLE = {
    "Active":      "background-color: #E8F5E9; color: #1B5E20",
    "Draft":       "background-color: #FFF8E1; color: #F57F17",
    "Closed":      "background-color: #ECEFF1; color: #546E7A",
}
_CTRL_STATUS_STYLE = {
    "Open":        "background-color: #FFF8E1; color: #F57F17",
    "InProgress":  "background-color: #E3F2FD; color: #1565C0",
    "Validating":  "background-color: #F3E5F5; color: #4A148C",
    "Closed":      "background-color: #E8F5E9; color: #1B5E20",
}
_OUTCOME_STYLE = {
    "OK":          "background-color: #E8F5E9; color: #1B5E20",
    "KO":          "background-color: #FFEBEE; color: #C62828",
    "NotProvided": "background-color: #ECEFF1; color: #546E7A",
}
_PLOTLY_STATUS_COLORS = {
    "Open":       "#F9A825",
    "InProgress": "#1565C0",
    "Validating": "#6A1B9A",
    "Closed":     "#2E7D32",
}

def _s(mapping):
    """Return a pandas Styler map function for the given value→style mapping."""
    return lambda val: mapping.get(val, "")


def show():
    user = st.session_state["user"]
    if user["role"] not in ("Admin", "UACEF", "ControlOwner", "ControlAnnex"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("📋 Campagne & Controlli")
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📋 Lista Campagne", "➕ Nuova Campagna", "📊 Monitoring",
        "📋 Le mie occorrenze", "📤 Invia occorrenza",
    ])

    with tab1:
        _campaign_list(user)
    with tab2:
        if user["role"] in ("Admin", "UACEF"):
            _campaign_create(user)
        else:
            st.info("Solo Admin e UACEF possono creare campagne.")
    with tab3:
        _campaign_monitoring(user)
    with tab4:
        _occurrence_list(user)
    with tab5:
        _occurrence_submit(user)


def _campaign_list(user):
    campaigns = fetchall("SELECT * FROM campaigns WHERE is_deleted=0 ORDER BY start_date DESC")
    if not campaigns:
        st.info("Nessuna campagna presente.")
        return

    df = pd.DataFrame([dict(r) for r in campaigns])[["id", "name", "scope", "start_date", "end_date", "status"]]
    st.dataframe(
        df.style.map(_s(_CAMPAIGN_STATUS_STYLE), subset=["status"]),
        use_container_width=True, hide_index=True,
    )

    # Campaign detail / tree view
    opts = {r["id"]: f"[{r['status']}] {r['name']} ({r['scope']})" for r in campaigns}
    sel_id = st.selectbox("Seleziona campagna per dettaglio", list(opts.keys()),
                          format_func=lambda x: opts[x], key="camp_detail_sel")

    camp = fetchone("SELECT * FROM campaigns WHERE id=?", (sel_id,))
    st.markdown(f"**{camp['name']}** | Scope: {camp['scope']} | {camp['start_date']} → {camp['end_date']} | Stato: `{camp['status']}`")

    # Status update (Admin/UACEF)
    if user["role"] in ("Admin", "UACEF"):
        new_status = st.selectbox("Cambia stato", ["Draft", "Active", "Closed"],
                                  index=["Draft", "Active", "Closed"].index(camp["status"]),
                                  key=f"camp_status_{sel_id}")
        col1, col2 = st.columns([1, 4])
        if col1.button("Aggiorna stato", key=f"upd_camp_{sel_id}"):
            from datetime import datetime
            execute(
                "UPDATE campaigns SET status=?, updated_at=?, updated_by=? WHERE id=?",
                (new_status, datetime.now().isoformat(), user["id"], sel_id),
            )
            if new_status == "Active":
                create_campaign(sel_id, user["id"])
            audit_log("campaigns", sel_id, "UPDATE", user["id"],
                      old_value={"status": camp["status"]}, new_value={"status": new_status})
            st.success(f"Stato aggiornato a {new_status}.")
            st.rerun()



def _campaign_create(user):
    st.subheader("Crea Nuova Campagna")
    with st.form("create_camp"):
        name = st.text_input("Nome campagna *")
        scope = st.selectbox("Scope regolatorio", ["L262", "L272", "CSRD", "Taxonomy"])
        col1, col2 = st.columns(2)
        start = col1.date_input("Data inizio *", value=date(date.today().year, 1, 1))
        end = col2.date_input("Data fine *", value=date(date.today().year, 12, 31))
        desc = st.text_area("Descrizione")
        activate_now = st.checkbox("Attiva subito (genera controlli e occorrenze)")

        if st.form_submit_button("Crea campagna"):
            if not name:
                st.error("Nome obbligatorio.")
            elif start >= end:
                st.error("La data fine deve essere successiva alla data inizio.")
            else:
                from datetime import datetime
                status = "Active" if activate_now else "Draft"
                cur = execute(
                    """INSERT INTO campaigns (name, scope, start_date, end_date, status, description, created_by)
                       VALUES (?,?,?,?,?,?,?)""",
                    (name.strip(), scope, start.isoformat(), end.isoformat(),
                     status, desc.strip() or None, user["id"]),
                )
                camp_id = cur.lastrowid
                audit_log("campaigns", camp_id, "INSERT", user["id"],
                          new_value={"name": name, "scope": scope, "status": status})

                if activate_now:
                    create_campaign(camp_id, user["id"])
                    st.success(f"Campagna creata e attivata! ID: {camp_id}")
                else:
                    st.success(f"Campagna creata in bozza. ID: {camp_id}")
                st.rerun()


def _campaign_monitoring(user):
    st.subheader("📊 Monitoring Campagne")

    campaigns = fetchall("SELECT * FROM campaigns WHERE is_deleted=0 AND status='Active' ORDER BY name")
    if not campaigns:
        st.info("Nessuna campagna attiva.")
        return

    opts = {r["id"]: f"{r['name']} ({r['scope']})" for r in campaigns}
    camp_id = st.selectbox("Campagna", list(opts.keys()), format_func=lambda x: opts[x], key="mon_camp")

    legal_entities = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY code")
    le_opts = {0: "Tutte"} | {r["id"]: r["code"] for r in legal_entities}
    status_opts = ["Tutti", "Open", "InProgress", "Validating", "Closed"]

    col1, col2 = st.columns(2)
    le_filter = col1.selectbox("Legal Entity", list(le_opts.keys()), format_func=lambda x: le_opts[x], key="mon_le")
    st_filter = col2.selectbox("Stato", status_opts, key="mon_status")

    filters = {}
    if le_filter:
        filters["le_id"] = le_filter
    if st_filter != "Tutti":
        filters["status"] = st_filter

    data = get_campaign_monitoring(camp_id, filters)
    if not data:
        st.info("Nessun dato.")
        return

    df = pd.DataFrame(data)

    # KPI metrics
    total = len(df)
    closed = len(df[df["status"] == "Closed"])
    with_gaps = len(df[df["gap_count"] > 0])
    pct_closed = round(closed / total * 100, 1) if total else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Controlli totali", total)
    c2.metric("Chiusi", closed)
    c3.metric("% Chiusi", f"{pct_closed}%")
    c4.metric("Con gap", with_gaps)

    st.markdown("---")
    display_cols = ["le_code", "ctrl_code", "ctrl_name", "frequency", "status",
                    "owner_name", "total_occ", "closed_occ", "gap_count"]
    st.dataframe(
        df[display_cols].style.map(_s(_CTRL_STATUS_STYLE), subset=["status"]),
        use_container_width=True, hide_index=True,
    )

    # Plotly chart
    try:
        import plotly.express as px
        status_counts = df.groupby("status").size().reset_index(name="count")
        fig = px.bar(
            status_counts, x="status", y="count", color="status",
            title="Distribuzione stati controlli", text="count",
            color_discrete_map=_PLOTLY_STATUS_COLORS,
        )
        fig.update_layout(
            plot_bgcolor="#F5F7FA",
            paper_bgcolor="#F5F7FA",
            font_color="#37474F",
        )
        st.plotly_chart(fig, use_container_width=True)
    except Exception:
        pass


# ─── Occurrences (from Controlli) ────────────────────────────────────────────

def _occurrence_list(user):
    st.subheader("Occorrenze assegnate")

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
    style_cols = {"status": _s(_CTRL_STATUS_STYLE), "outcome": _s(_OUTCOME_STYLE)}
    styled = df[cols].style
    for col, fn in style_cols.items():
        if col in df.columns:
            styled = styled.map(fn, subset=[col])
    st.dataframe(styled, use_container_width=True, hide_index=True)


def _occurrence_submit(user):
    st.subheader("Invia / Aggiorna Occorrenza")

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

            _update_campaign_control_status(occ["campaign_control_id"], user["id"])

            msg = f"Occorrenza inviata con esito **{outcome}**."
            if saved:
                msg += f" {saved} file allegati."
            if errors:
                msg += f" Errori upload: {'; '.join(errors)}"
            st.success(msg)
            st.rerun()


def _update_campaign_control_status(cc_id: int, user_id: int):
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
