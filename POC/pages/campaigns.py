import streamlit as st
import pandas as pd
from datetime import date
from db.database import fetchall, fetchone, execute, audit_log
from services.campaign_service import create_campaign, get_campaign_tree, get_campaign_monitoring


def show():
    user = st.session_state["user"]
    if user["role"] not in ("Admin", "UACEF", "ControlOwner", "ControlAnnex"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("📋 Campagne")
    tab1, tab2, tab3 = st.tabs(["📋 Lista Campagne", "➕ Nuova Campagna", "📊 Monitoring"])

    with tab1:
        _campaign_list(user)
    with tab2:
        if user["role"] in ("Admin", "UACEF"):
            _campaign_create(user)
        else:
            st.info("Solo Admin e UACEF possono creare campagne.")
    with tab3:
        _campaign_monitoring(user)


def _campaign_list(user):
    campaigns = fetchall("SELECT * FROM campaigns WHERE is_deleted=0 ORDER BY start_date DESC")
    if not campaigns:
        st.info("Nessuna campagna presente.")
        return

    df = pd.DataFrame([dict(r) for r in campaigns])[["id", "name", "scope", "start_date", "end_date", "status"]]
    st.dataframe(df, use_container_width=True, hide_index=True)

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

    st.markdown("---")
    st.subheader("🌲 Albero Campagna")
    tree = get_campaign_tree(sel_id)
    if not tree:
        st.info("Nessun controllo nella campagna. Attivare la campagna per generare i controlli.")
        return

    for (le_id, le_code, le_name), controls in tree.items():
        with st.expander(f"🏢 {le_code} — {le_name}", expanded=True):
            for (c_id, cc_id, c_code, c_name, freq, cc_status), occurrences in controls.items():
                closed = sum(1 for o in occurrences if o["status"] == "Closed")
                total = len(occurrences)
                badge = f"`{cc_status}`"
                with st.expander(f"🎛️ {c_code} — {c_name} ({freq}) | Stato: {badge} | {closed}/{total} occ."):
                    if occurrences:
                        occ_df = pd.DataFrame(occurrences)[["id", "period_start", "period_end", "status", "outcome", "submitted_at"]]
                        st.dataframe(occ_df, use_container_width=True, hide_index=True)
                    else:
                        st.caption("Nessuna occorrenza.")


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
    st.dataframe(df[["le_code", "ctrl_code", "ctrl_name", "frequency", "status",
                      "owner_name", "total_occ", "closed_occ", "gap_count"]],
                 use_container_width=True, hide_index=True)

    # Plotly chart
    try:
        import plotly.express as px
        status_counts = df.groupby("status").size().reset_index(name="count")
        fig = px.bar(status_counts, x="status", y="count", color="status",
                     title="Distribuzione stati controlli", text="count")
        st.plotly_chart(fig, use_container_width=True)
    except Exception:
        pass
