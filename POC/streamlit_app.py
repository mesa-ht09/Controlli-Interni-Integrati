import streamlit as st
import bcrypt
import os
import uuid

# Must be first Streamlit call
st.set_page_config(page_title="PROCOMP GRC", layout="wide", page_icon="🏦")

from dotenv import load_dotenv
load_dotenv()

# Bootstrap DB before anything else
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db.database import init_db, fetchone, execute, audit_log

init_db()

UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf", "xlsx", "docx", "png", "jpg", "jpeg"}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


# ─── Auth helpers ───────────────────────────────────────────────────────────

def login(username: str, password: str) -> bool:
    user = fetchone(
        "SELECT * FROM users WHERE username=? AND is_deleted=0", (username,)
    )
    if user and bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
        st.session_state["user"] = dict(user)
        return True
    return False


def logout():
    st.session_state.pop("user", None)
    st.rerun()


def require_roles(*roles):
    """Call at top of a page to restrict access."""
    user = st.session_state.get("user")
    if not user or user["role"] not in roles:
        st.error("Accesso non autorizzato.")
        st.stop()


# ─── File upload helper ──────────────────────────────────────────────────────

def save_evidence(uploaded_file, occurrence_id: int, uploaded_by: int) -> int:
    ext = uploaded_file.name.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Estensione non consentita: {ext}")
    if uploaded_file.size > MAX_FILE_SIZE:
        raise ValueError("File troppo grande (max 20 MB)")

    file_uuid = str(uuid.uuid4())
    safe_name = file_uuid + "_" + uploaded_file.name
    file_path = os.path.join(UPLOAD_DIR, safe_name)

    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    cur = execute(
        """INSERT INTO evidence_files
           (occurrence_id, file_uuid, original_name, file_path, file_size, mime_type, uploaded_by, created_by)
           VALUES (?,?,?,?,?,?,?,?)""",
        (
            occurrence_id,
            file_uuid,
            uploaded_file.name,
            file_path,
            uploaded_file.size,
            uploaded_file.type,
            uploaded_by,
            uploaded_by,
        ),
    )
    audit_log("evidence_files", cur.lastrowid, "INSERT", uploaded_by,
              new_value={"occurrence_id": occurrence_id, "file": uploaded_file.name})
    return cur.lastrowid


# ─── Login page ──────────────────────────────────────────────────────────────

def show_login():
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.title("🏦 PROCOMP GRC")
        st.subheader("Banca Mediolanum SPA")
        st.markdown("---")
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Accedi", use_container_width=True)
            if submitted:
                if login(username, password):
                    st.rerun()
                else:
                    st.error("Credenziali non valide.")
        st.caption("Demo: admin/admin123 · owner1/owner123 · uacef1/uacef123")


# ─── Sidebar navigation ──────────────────────────────────────────────────────

def show_sidebar():
    user = st.session_state["user"]
    role = user["role"]

    with st.sidebar:
        st.markdown(f"### 👤 {user['full_name']}")
        st.caption(f"Ruolo: **{role}**")
        st.markdown("---")

        # Alert count badge
        from services.alert_service import get_pending_alerts
        alerts = get_pending_alerts()
        if alerts:
            st.warning(f"⚠️ {len(alerts)} occorrenze scadute")

        st.markdown("**Navigazione**")

        pages = []
        if role in ("Admin", "UACEF", "ControlOwner", "ControlAnnex"):
            pages.append(("🏠 Dashboard", "dashboard"))
        if role in ("Admin", "UACEF"):
            pages.append(("🤖 AI Procedure Assessment", "ai_assessment"))
        if role in ("Admin", "UACEF"):
            pages.append(("⚙️ Setup", "setup"))
        if role in ("Admin", "UACEF", "ControlOwner", "ControlAnnex"):
            pages.append(("📋 Campagne", "campaigns"))
        if role in ("UACEF", "Admin", "ControlOwner"):
            pages.append(("⚡ Gap", "gaps"))
        if role in ("UACEF", "Admin"):
            pages.append(("📊 Report", "reports"))

        for label, key in pages:
            if st.button(label, key=f"nav_{key}", use_container_width=True):
                st.session_state["page"] = key

        st.markdown("---")
        if st.button("🚪 Logout", use_container_width=True):
            logout()


# ─── Page router ─────────────────────────────────────────────────────────────

def route():
    page = st.session_state.get("page", "dashboard")

    if page == "dashboard":
        show_dashboard()
    elif page == "setup":
        import pages.setup as p; p.show()
    elif page == "campaigns":
        import pages.campaigns as p; p.show()
    elif page == "gaps":
        import pages.gaps as p; p.show()
    elif page == "reports":
        import pages.reports as p; p.show()
    elif page == "ai_assessment":
        import pages.ai_assessment as p; p.show()
    else:
        show_dashboard()


def show_dashboard():
    st.title("🏦 PROCOMP GRC — Dashboard")
    user = st.session_state["user"]
    role = user["role"]

    from db.database import fetchall
    campaigns = fetchall("SELECT * FROM campaigns WHERE is_deleted=0 AND status='Active'")
    total_controls = fetchone("SELECT COUNT(*) as n FROM campaign_controls")[0]
    closed = fetchone("SELECT COUNT(*) as n FROM campaign_controls WHERE status='Closed'")[0]
    with_gaps = fetchone("SELECT COUNT(DISTINCT campaign_control_id) as n FROM gaps WHERE is_deleted=0")[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Campagne attive", len(campaigns))
    c2.metric("Controlli totali", total_controls)
    c3.metric("Controlli chiusi", closed)
    c4.metric("Controlli con gap", with_gaps)

    st.markdown("---")
    st.subheader("Campagne attive")
    if campaigns:
        import pandas as pd
        _STATUS_STYLE = {
            "Active": "background-color: #E8F5E9; color: #1B5E20",
            "Draft":  "background-color: #FFF8E1; color: #F57F17",
            "Closed": "background-color: #ECEFF1; color: #546E7A",
        }
        df = pd.DataFrame([dict(r) for r in campaigns])
        cols = ["id", "name", "scope", "start_date", "end_date", "status"]
        st.dataframe(
            df[cols].style.map(lambda v: _STATUS_STYLE.get(v, ""), subset=["status"]),
            use_container_width=True, hide_index=True,
        )
    else:
        st.info("Nessuna campagna attiva.")


# ─── Main ────────────────────────────────────────────────────────────────────

if "user" not in st.session_state:
    show_login()
else:
    show_sidebar()
    route()
