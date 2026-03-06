import streamlit as st
import pandas as pd
from db.database import fetchall
from services.report_service import get_historical_report, get_open_session_report, get_fact_table


def show():
    user = st.session_state["user"]
    if user["role"] not in ("UACEF", "Admin"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("📊 Report")
    tab1, tab2, tab3 = st.tabs(["📜 Report Storico", "🔓 Sessione Aperta", "📦 Fact Table (Export)"])

    with tab1:
        _historical_report()
    with tab2:
        _open_session_report()
    with tab3:
        _fact_table_export()


def _campaign_selector(key: str):
    campaigns = fetchall("SELECT * FROM campaigns WHERE is_deleted=0 ORDER BY start_date DESC")
    if not campaigns:
        st.info("Nessuna campagna disponibile.")
        return None
    opts = {r["id"]: f"{r['name']} ({r['scope']}) [{r['status']}]" for r in campaigns}
    return st.selectbox("Campagna", list(opts.keys()), format_func=lambda x: opts[x], key=key)


def _historical_report():
    st.subheader("Report Storico — Controlli Chiusi")

    camp_id = _campaign_selector("hist_camp")
    if not camp_id:
        return

    legal_entities = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY code")
    le_opts = {0: "Tutte"} | {r["id"]: r["code"] for r in legal_entities}
    ratings = ["Tutti", "Effective", "PartiallyEffective", "PartiallyIneffective",
               "Ineffective", "InProgress", "NotApplicable"]

    col1, col2 = st.columns(2)
    le_filter = col1.selectbox("Legal Entity", list(le_opts.keys()), format_func=lambda x: le_opts[x], key="hist_le")
    rating_filter = col2.selectbox("Efficacy Rating", ratings, key="hist_rating")

    filters = {}
    if le_filter:
        filters["le_id"] = le_filter
    if rating_filter != "Tutti":
        filters["efficacy_rating"] = rating_filter

    data = get_historical_report(camp_id, filters)
    if not data:
        st.info("Nessun dato per i filtri selezionati.")
        return

    df = pd.DataFrame(data)
    st.metric("Controlli chiusi", len(df))

    st.dataframe(
        df[["le_code", "ctrl_code", "ctrl_name", "frequency", "owner_name",
            "efficacy_rating", "total_occ", "ok_occ", "ko_occ", "gap_count", "validated_at"]],
        use_container_width=True, hide_index=True,
    )

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Scarica CSV", csv, "historical_report.csv", "text/csv")


def _open_session_report():
    st.subheader("Report Sessione Aperta — Stato corrente campagna")

    camp_id = _campaign_selector("open_camp")
    if not camp_id:
        return

    data = get_open_session_report(camp_id)
    if not data:
        st.info("Nessun dato.")
        return

    df = pd.DataFrame(data)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Totale controlli", len(df))
    c2.metric("Chiusi", len(df[df["cc_status"] == "Closed"]))
    c3.metric("In validazione", len(df[df["cc_status"] == "Validating"]))
    c4.metric("Gap aperti", int(df["open_gaps"].sum()))

    st.dataframe(
        df[["le_code", "ctrl_code", "ctrl_name", "frequency", "cc_status",
            "owner_name", "total_occ", "closed_occ", "ok_occ", "ko_occ", "open_gaps"]],
        use_container_width=True, hide_index=True,
    )

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Scarica CSV", csv, "open_session_report.csv", "text/csv")

    # Plotly status distribution
    try:
        import plotly.express as px
        sc = df.groupby("cc_status").size().reset_index(name="count")
        fig = px.pie(sc, names="cc_status", values="count", title="Distribuzione stati")
        st.plotly_chart(fig, use_container_width=True)
    except Exception:
        pass


def _fact_table_export():
    st.subheader("Fact Table — Export completo occorrenze")

    campaigns = fetchall("SELECT * FROM campaigns WHERE is_deleted=0 ORDER BY start_date DESC")
    if not campaigns:
        st.info("Nessuna campagna.")
        return
    camp_opts = {0: "Tutte"} | {r["id"]: f"{r['name']} ({r['scope']})" for r in campaigns}

    legal_entities = fetchall("SELECT * FROM legal_entities WHERE is_deleted=0 ORDER BY code")
    le_opts = {0: "Tutte"} | {r["id"]: r["code"] for r in legal_entities}
    scopes = ["Tutti", "L262", "L272", "CSRD", "Taxonomy"]

    col1, col2, col3 = st.columns(3)
    camp_filter = col1.selectbox("Campagna", list(camp_opts.keys()), format_func=lambda x: camp_opts[x], key="ft_camp")
    le_filter = col2.selectbox("Legal Entity", list(le_opts.keys()), format_func=lambda x: le_opts[x], key="ft_le")
    scope_filter = col3.selectbox("Scope", scopes, key="ft_scope")

    col4, col5 = st.columns(2)
    from_date = col4.date_input("Da data", key="ft_from", value=None)
    to_date = col5.date_input("A data", key="ft_to", value=None)

    query = {}
    if camp_filter:
        query["campaign_id"] = camp_filter
    if le_filter:
        query["le_id"] = le_filter
    if scope_filter != "Tutti":
        query["scope"] = scope_filter
    if from_date:
        query["from_date"] = from_date.isoformat()
    if to_date:
        query["to_date"] = to_date.isoformat()

    if st.button("🔍 Esegui query"):
        data = get_fact_table(query)
        if not data:
            st.info("Nessun dato.")
            return
        df = pd.DataFrame(data)
        st.metric("Occorrenze trovate", len(df))
        st.dataframe(df, use_container_width=True, hide_index=True)
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Scarica CSV", csv, "fact_table.csv", "text/csv")
