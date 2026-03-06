import streamlit as st
from db.migrations import run_migrations
from db.seed import seed
from services.auth_service import login

# Initialize DB on first run
@st.cache_resource
def init_db():
    seed()

init_db()

st.set_page_config(
    page_title="PROCOMP — Controlli Interni",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROLE_COLORS = {
    "Admin": "#e74c3c",
    "UACEF": "#2980b9",
    "ControlOwner": "#27ae60",
    "ControlAnnex": "#8e44ad",
}

ROLE_LABELS = {
    "Admin": "Amministratore",
    "UACEF": "Responsabile Compliance (UACEF)",
    "ControlOwner": "Titolare Controllo",
    "ControlAnnex": "Annesso Controllo",
}


def show_login():
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("## PROCOMP GRC")
        st.markdown("### Modulo Controlli Interni — Banca Mediolanum")
        st.divider()

        with st.form("login_form"):
            username = st.text_input("Nome utente")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Accedi", use_container_width=True)

        if submitted:
            user = login(username, password)
            if user:
                st.session_state["user"] = user
                st.rerun()
            else:
                st.error("Credenziali non valide. Riprovare.")

        st.caption("Utenti demo: `admin` / `admin123` · `uacef_user` / `uacef123` · `owner_user` / `owner123`")


def show_sidebar():
    user = st.session_state.get("user")
    if not user:
        return

    role = user["role"]
    color = ROLE_COLORS.get(role, "#7f8c8d")
    label = ROLE_LABELS.get(role, role)

    with st.sidebar:
        st.markdown(f"### PROCOMP GRC")
        st.divider()
        st.markdown(f"**{user['username']}**")
        st.markdown(
            f'<span style="background:{color};color:white;padding:2px 8px;border-radius:4px;font-size:12px">{label}</span>',
            unsafe_allow_html=True,
        )
        st.divider()
        if st.button("Esci", use_container_width=True):
            del st.session_state["user"]
            st.rerun()


def main():
    user = st.session_state.get("user")

    if not user:
        show_login()
        return

    show_sidebar()

    st.title("PROCOMP — Dashboard")
    st.markdown("Benvenuto nel modulo di gestione dei **Controlli Interni**.")
    st.divider()

    role = user["role"]

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### Navigazione rapida")
        if role in ("Admin", "UACEF"):
            st.page_link("pages/1_Anagrafiche.py", label="Anagrafiche (Setup)", icon="🗂️")
            st.page_link("pages/2_RCA_Matrix.py", label="Matrice RCA", icon="🔗")
        st.page_link("pages/3_Campaigns.py", label="Campagne", icon="📋")
        st.page_link("pages/4_Control_Reporting.py", label="Rendicontazione Controlli", icon="✅")

    with col2:
        st.markdown("### Ruolo e permessi")
        permissions = {
            "Admin": ["Anagrafiche", "Matrice RCA", "Campagne", "Rendicontazione", "Gestione Utenti"],
            "UACEF": ["Anagrafiche", "Matrice RCA", "Campagne", "Rendicontazione", "Validazione"],
            "ControlOwner": ["Campagne (visualizzazione)", "Rendicontazione Controlli"],
            "ControlAnnex": ["Campagne (visualizzazione)", "Rendicontazione Controlli"],
        }
        for perm in permissions.get(role, []):
            st.markdown(f"- {perm}")


if __name__ == "__main__":
    main()
