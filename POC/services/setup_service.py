from db.connection import get_connection


# ── helpers ──────────────────────────────────────────────────────────────────

def _rows_to_dicts(rows) -> list[dict]:
    return [dict(r) for r in rows]


def toggle_active(table: str, record_id: int):
    conn = get_connection()
    conn.execute(f"UPDATE {table} SET is_active = 1 - is_active WHERE id = ?", (record_id,))
    conn.commit()
    conn.close()


# ── Legal Entities ────────────────────────────────────────────────────────────

def list_legal_entities(active_only=False) -> list[dict]:
    conn = get_connection()
    q = "SELECT * FROM legal_entities"
    if active_only:
        q += " WHERE is_active = 1"
    q += " ORDER BY name"
    rows = conn.execute(q).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_legal_entity(name: str, code: str) -> int:
    conn = get_connection()
    c = conn.execute("INSERT INTO legal_entities (name, code) VALUES (?, ?)", (name, code.upper()))
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


def update_legal_entity(record_id: int, name: str, code: str):
    conn = get_connection()
    conn.execute("UPDATE legal_entities SET name = ?, code = ? WHERE id = ?", (name, code.upper(), record_id))
    conn.commit()
    conn.close()


# ── Processes ─────────────────────────────────────────────────────────────────

def list_processes(legal_entity_id: int | None = None, active_only=False) -> list[dict]:
    conn = get_connection()
    q = """SELECT p.*, le.name AS legal_entity_name
           FROM processes p
           LEFT JOIN legal_entities le ON p.legal_entity_id = le.id
           WHERE 1=1"""
    params = []
    if legal_entity_id:
        q += " AND p.legal_entity_id = ?"
        params.append(legal_entity_id)
    if active_only:
        q += " AND p.is_active = 1"
    q += " ORDER BY p.name"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_process(legal_entity_id: int, name: str, code: str, description: str = "") -> int:
    conn = get_connection()
    c = conn.execute(
        "INSERT INTO processes (legal_entity_id, name, code, description) VALUES (?, ?, ?, ?)",
        (legal_entity_id, name, code, description)
    )
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


def update_process(record_id: int, name: str, code: str, description: str = ""):
    conn = get_connection()
    conn.execute("UPDATE processes SET name = ?, code = ?, description = ? WHERE id = ?",
                 (name, code, description, record_id))
    conn.commit()
    conn.close()


# ── Sub-processes ─────────────────────────────────────────────────────────────

def list_sub_processes(process_id: int | None = None) -> list[dict]:
    conn = get_connection()
    q = """SELECT sp.*, p.name AS process_name
           FROM sub_processes sp
           LEFT JOIN processes p ON sp.process_id = p.id
           WHERE 1=1"""
    params = []
    if process_id:
        q += " AND sp.process_id = ?"
        params.append(process_id)
    q += " ORDER BY sp.name"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_sub_process(process_id: int, name: str, code: str) -> int:
    conn = get_connection()
    c = conn.execute("INSERT INTO sub_processes (process_id, name, code) VALUES (?, ?, ?)",
                     (process_id, name, code))
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


# ── Activities ────────────────────────────────────────────────────────────────

def list_activities(sub_process_id: int | None = None) -> list[dict]:
    conn = get_connection()
    q = """SELECT a.*, sp.name AS sub_process_name
           FROM activities a
           LEFT JOIN sub_processes sp ON a.sub_process_id = sp.id
           WHERE 1=1"""
    params = []
    if sub_process_id:
        q += " AND a.sub_process_id = ?"
        params.append(sub_process_id)
    q += " ORDER BY a.name"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_activity(sub_process_id: int, name: str, code: str) -> int:
    conn = get_connection()
    c = conn.execute("INSERT INTO activities (sub_process_id, name, code) VALUES (?, ?, ?)",
                     (sub_process_id, name, code))
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


# ── Objectives ────────────────────────────────────────────────────────────────

def list_objectives(activity_id: int | None = None) -> list[dict]:
    conn = get_connection()
    q = """SELECT o.*, a.name AS activity_name
           FROM objectives o
           LEFT JOIN activities a ON o.activity_id = a.id
           WHERE 1=1"""
    params = []
    if activity_id:
        q += " AND o.activity_id = ?"
        params.append(activity_id)
    q += " ORDER BY o.name"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_objective(activity_id: int, name: str, code: str) -> int:
    conn = get_connection()
    c = conn.execute("INSERT INTO objectives (activity_id, name, code) VALUES (?, ?, ?)",
                     (activity_id, name, code))
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


# ── Risks ─────────────────────────────────────────────────────────────────────

def list_risks(active_only=False) -> list[dict]:
    conn = get_connection()
    q = "SELECT * FROM risks"
    if active_only:
        q += " WHERE is_active = 1"
    q += " ORDER BY name"
    rows = conn.execute(q).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_risk(name: str, code: str, weight: float = 1.0,
                significance: str = "", inherent_risk: str = "") -> int:
    conn = get_connection()
    c = conn.execute(
        "INSERT INTO risks (name, code, weight, significance, inherent_risk) VALUES (?, ?, ?, ?, ?)",
        (name, code.upper(), weight, significance, inherent_risk)
    )
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


def update_risk(record_id: int, name: str, weight: float, significance: str, inherent_risk: str):
    conn = get_connection()
    conn.execute(
        "UPDATE risks SET name = ?, weight = ?, significance = ?, inherent_risk = ? WHERE id = ?",
        (name, weight, significance, inherent_risk, record_id)
    )
    conn.commit()
    conn.close()


# ── Controls ──────────────────────────────────────────────────────────────────

FREQUENCIES = ["Daily", "Weekly", "Decade", "Monthly", "Quarterly", "SemiAnnual", "Annual"]
FREQ_LABELS = {
    "Daily": "Giornaliero", "Weekly": "Settimanale", "Decade": "Decadale",
    "Monthly": "Mensile", "Quarterly": "Trimestrale",
    "SemiAnnual": "Semestrale", "Annual": "Annuale"
}


def list_controls(active_only=False) -> list[dict]:
    conn = get_connection()
    q = "SELECT * FROM controls"
    if active_only:
        q += " WHERE is_active = 1"
    q += " ORDER BY code"
    rows = conn.execute(q).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_control(name: str, code: str, description: str = "",
                   operating_mode: str = "", frequency: str = "Monthly",
                   control_type: str = "") -> int:
    conn = get_connection()
    c = conn.execute(
        """INSERT INTO controls (name, code, description, operating_mode, frequency, control_type)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (name, code.upper(), description, operating_mode, frequency, control_type)
    )
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


def update_control(record_id: int, name: str, description: str,
                   operating_mode: str, frequency: str, control_type: str):
    conn = get_connection()
    conn.execute(
        """UPDATE controls SET name=?, description=?, operating_mode=?, frequency=?, control_type=?
           WHERE id=?""",
        (name, description, operating_mode, frequency, control_type, record_id)
    )
    conn.commit()
    conn.close()


# ── Procedures ────────────────────────────────────────────────────────────────

def list_procedures(active_only=False) -> list[dict]:
    conn = get_connection()
    q = "SELECT * FROM procedures"
    if active_only:
        q += " WHERE is_active = 1"
    q += " ORDER BY name"
    rows = conn.execute(q).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_procedure(name: str, code: str) -> int:
    conn = get_connection()
    c = conn.execute("INSERT INTO procedures (name, code) VALUES (?, ?)", (name, code.upper()))
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


# ── Users ─────────────────────────────────────────────────────────────────────

ROLES = ["Admin", "UACEF", "ControlOwner", "ControlAnnex"]


def list_users(active_only=False) -> list[dict]:
    conn = get_connection()
    q = """SELECT u.id, u.username, u.email, u.role, u.is_active, u.created_at,
                  le.name AS legal_entity_name
           FROM users u
           LEFT JOIN legal_entities le ON u.legal_entity_id = le.id"""
    if active_only:
        q += " WHERE u.is_active = 1"
    q += " ORDER BY u.username"
    rows = conn.execute(q).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def create_user(username: str, email: str, password: str,
                role: str, legal_entity_id: int | None) -> int:
    from passlib.hash import bcrypt
    pw_hash = bcrypt.hash(password)
    conn = get_connection()
    c = conn.execute(
        "INSERT INTO users (username, email, password_hash, role, legal_entity_id) VALUES (?, ?, ?, ?, ?)",
        (username, email, pw_hash, role, legal_entity_id)
    )
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


def update_user_role(record_id: int, role: str):
    conn = get_connection()
    conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, record_id))
    conn.commit()
    conn.close()
