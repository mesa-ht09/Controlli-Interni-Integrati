import os
import uuid
from datetime import datetime
from db.connection import get_connection

UPLOADS_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads")
ALLOWED_EXTENSIONS = {"pdf", "xlsx", "docx", "png", "jpg", "jpeg"}
MAX_FILE_SIZE_MB = 20


def get_controls_for_owner(campaign_id: int, user_id: int, role: str) -> list[dict]:
    conn = get_connection()
    q = """
        SELECT
            cc.id AS cc_id, cc.status, cc.control_owner_id,
            c.id AS control_id, c.name AS control_name, c.code AS control_code,
            c.frequency, c.description, c.operating_mode,
            u.username AS owner_name,
            COUNT(co.id) AS total_occurrences,
            SUM(CASE WHEN co.outcome IS NOT NULL THEN 1 ELSE 0 END) AS submitted_occurrences
        FROM campaign_controls cc
        JOIN controls c ON cc.control_id = c.id
        LEFT JOIN users u ON cc.control_owner_id = u.id
        LEFT JOIN control_occurrences co ON co.campaign_control_id = cc.id
        WHERE cc.campaign_id = ?
    """
    params = [campaign_id]

    if role == "ControlOwner":
        q += " AND cc.control_owner_id = ?"
        params.append(user_id)

    q += " GROUP BY cc.id ORDER BY c.code"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_occurrences(campaign_control_id: int) -> list[dict]:
    conn = get_connection()
    rows = conn.execute("""
        SELECT
            co.*,
            ef.file_name AS evidence_file_name,
            ef.id AS evidence_file_id
        FROM control_occurrences co
        LEFT JOIN evidence_files ef ON ef.occurrence_id = co.id
        WHERE co.campaign_control_id = ?
        ORDER BY co.period_label
    """, (campaign_control_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_occurrence(occurrence_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute("""
        SELECT
            co.*,
            cc.campaign_id, cc.control_id, cc.control_owner_id, cc.status AS cc_status,
            c.name AS control_name, c.code AS control_code,
            c.description, c.operating_mode, c.frequency,
            ef.file_name AS evidence_file_name, ef.id AS evidence_file_id
        FROM control_occurrences co
        JOIN campaign_controls cc ON co.campaign_control_id = cc.id
        JOIN controls c ON cc.control_id = c.id
        LEFT JOIN evidence_files ef ON ef.occurrence_id = co.id
        WHERE co.id = ?
    """, (occurrence_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def submit_occurrence(occurrence_id: int, outcome: str, competency_date: str,
                      notes: str, uploaded_by: int):
    conn = get_connection()
    conn.execute("""
        UPDATE control_occurrences
        SET outcome = ?, competency_date = ?, notes = ?,
            submitted_at = datetime('now')
        WHERE id = ?
    """, (outcome, competency_date, notes, occurrence_id))

    # Update campaign_control status to InProgress if still Open
    conn.execute("""
        UPDATE campaign_controls SET status = 'InProgress'
        WHERE id = (SELECT campaign_control_id FROM control_occurrences WHERE id = ?)
          AND status = 'Open'
    """, (occurrence_id,))

    conn.commit()
    conn.close()


def save_evidence_file(occurrence_id: int, file_bytes: bytes, file_name: str,
                       content_type: str, uploaded_by: int) -> int:
    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Tipo di file non consentito: .{ext}")

    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise ValueError(f"File troppo grande: {size_mb:.1f}MB (max {MAX_FILE_SIZE_MB}MB)")

    os.makedirs(UPLOADS_DIR, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}_{file_name}"
    file_path = os.path.join(UPLOADS_DIR, unique_name)

    with open(file_path, "wb") as f:
        f.write(file_bytes)

    conn = get_connection()
    c = conn.execute("""
        INSERT INTO evidence_files (occurrence_id, file_name, file_path, content_type, size_bytes, uploaded_by)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (occurrence_id, file_name, file_path, content_type, len(file_bytes), uploaded_by))
    rid = c.lastrowid
    conn.commit()
    conn.close()
    return rid


def get_evidence_file(file_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute("SELECT * FROM evidence_files WHERE id = ?", (file_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def bulk_submit_occurrences(occurrence_ids: list[int], outcome: str, uploaded_by: int):
    conn = get_connection()
    placeholders = ",".join("?" * len(occurrence_ids))
    conn.execute(f"""
        UPDATE control_occurrences
        SET outcome = ?, submitted_at = datetime('now')
        WHERE id IN ({placeholders})
    """, [outcome] + occurrence_ids)
    conn.commit()
    conn.close()


def set_admin_note(occurrence_id: int, note: str, campaign_control_id: int | None = None):
    """Admin/UACEF can add an admin note to any occurrence."""
    conn = get_connection()
    # We store admin note in a separate field — add it if not yet in schema
    # Using notes field with a prefix as a simple approach
    existing = conn.execute(
        "SELECT notes FROM control_occurrences WHERE id = ?", (occurrence_id,)
    ).fetchone()
    conn.execute(
        "UPDATE control_occurrences SET notes = ? WHERE id = ?",
        (note, occurrence_id)
    )
    conn.commit()
    conn.close()
