from datetime import date, timedelta
from db.connection import get_connection
from services.rca_service import get_enabled_controls_for_campaign


# ── Campaign CRUD ─────────────────────────────────────────────────────────────

def list_campaigns(company_id: int | None = None, scope: str | None = None) -> list[dict]:
    conn = get_connection()
    q = """
        SELECT c.*, le.name AS company_name, u.username AS created_by_name
        FROM campaigns c
        LEFT JOIN legal_entities le ON c.company_id = le.id
        LEFT JOIN users u ON c.created_by = u.id
        WHERE 1=1
    """
    params = []
    if company_id:
        q += " AND c.company_id = ?"
        params.append(company_id)
    if scope:
        q += " AND c.matrix_scope = ?"
        params.append(scope)
    q += " ORDER BY c.created_at DESC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_campaign(campaign_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute("""
        SELECT c.*, le.name AS company_name
        FROM campaigns c
        LEFT JOIN legal_entities le ON c.company_id = le.id
        WHERE c.id = ?
    """, (campaign_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_campaign(name: str, scope: str, company_id: int,
                    start_date: str, end_date: str, competency_date: str,
                    created_by: int) -> int:
    conn = get_connection()

    c = conn.execute("""
        INSERT INTO campaigns (name, matrix_scope, company_id, start_date, end_date,
                               competency_date, status, created_by)
        VALUES (?, ?, ?, ?, ?, ?, 'Active', ?)
    """, (name, scope, company_id, start_date, end_date, competency_date, created_by))
    campaign_id = c.lastrowid

    # Auto-build campaign tree from RCA
    controls = get_enabled_controls_for_campaign(scope, company_id)
    for ctrl in controls:
        c2 = conn.execute("""
            INSERT INTO campaign_controls (campaign_id, control_id, status)
            VALUES (?, ?, 'Open')
        """, (campaign_id, ctrl["id"]))
        cc_id = c2.lastrowid

        # Generate occurrences based on frequency + date range
        occurrences = generate_occurrence_labels(start_date, end_date, ctrl["frequency"])
        for label in occurrences:
            conn.execute("""
                INSERT INTO control_occurrences (campaign_control_id, period_label)
                VALUES (?, ?)
            """, (cc_id, label))

        # Alert config
        threshold = _alert_threshold_day(ctrl["frequency"])
        conn.execute("""
            INSERT INTO alert_configs (campaign_id, control_id, frequency, alert_threshold_day)
            VALUES (?, ?, ?, ?)
        """, (campaign_id, ctrl["id"], ctrl["frequency"], threshold))

    conn.commit()
    conn.close()
    return campaign_id


def _alert_threshold_day(frequency: str) -> int:
    # For daily/weekly/decade/monthly: day 10 of next month
    # For quarterly/semi-annual/annual: day 10 of month after period end
    return 10


# ── Campaign Tree ─────────────────────────────────────────────────────────────

def get_campaign_tree(campaign_id: int) -> dict:
    conn = get_connection()

    # Load campaign controls with control details
    rows = conn.execute("""
        SELECT
            cc.id AS cc_id, cc.status AS cc_status,
            cc.control_owner_id,
            u.username AS owner_name,
            c.id AS control_id, c.name AS control_name, c.code AS control_code,
            c.frequency, c.description,
            le.id AS le_id, le.name AS le_name,
            p.id AS proc_id, p.name AS proc_name,
            r.legal_entity_id AS rca_le_id, r.process_id AS rca_proc_id
        FROM campaign_controls cc
        JOIN controls c ON cc.control_id = c.id
        JOIN campaigns camp ON cc.campaign_id = camp.id
        JOIN legal_entities le ON camp.company_id = le.id
        LEFT JOIN users u ON cc.control_owner_id = u.id
        LEFT JOIN rca_matrix r ON r.control_id = c.id AND r.scope = camp.matrix_scope
        LEFT JOIN processes p ON r.process_id = p.id
        WHERE cc.campaign_id = ?
        ORDER BY le.name, p.name, c.code
    """, (campaign_id,)).fetchall()

    # Count occurrences per campaign_control
    occ_counts = {}
    occ_rows = conn.execute("""
        SELECT cc.id AS cc_id,
               COUNT(*) AS total,
               SUM(CASE WHEN co.outcome IS NOT NULL THEN 1 ELSE 0 END) AS submitted
        FROM campaign_controls cc
        LEFT JOIN control_occurrences co ON co.campaign_control_id = cc.id
        WHERE cc.campaign_id = ?
        GROUP BY cc.id
    """, (campaign_id,)).fetchall()
    for r in occ_rows:
        occ_counts[r["cc_id"]] = {"total": r["total"], "submitted": r["submitted"]}

    conn.close()

    # Build nested structure
    tree = {}  # le_name → proc_name → [controls]
    for row in rows:
        le = row["le_name"] or "—"
        proc = row["proc_name"] or "—"
        tree.setdefault(le, {}).setdefault(proc, []).append({
            "cc_id": row["cc_id"],
            "control_id": row["control_id"],
            "control_code": row["control_code"],
            "control_name": row["control_name"],
            "frequency": row["frequency"],
            "description": row["description"],
            "status": row["cc_status"],
            "owner_name": row["owner_name"],
            "occurrences": occ_counts.get(row["cc_id"], {"total": 0, "submitted": 0}),
        })

    return tree


# ── Occurrence generation (exported for use in seed.py) ──────────────────────

def generate_occurrence_labels(start_date: str, end_date: str, frequency: str) -> list[str]:
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    labels = []

    if frequency == "Daily":
        current = start
        while current <= end:
            labels.append(current.isoformat())
            current += timedelta(days=1)
    elif frequency == "Weekly":
        current = start
        while current <= end:
            labels.append(f"Settimana {current.strftime('%Y-W%V')}")
            current += timedelta(weeks=1)
    elif frequency == "Decade":
        current = start
        while current <= end:
            if current.day <= 10:
                labels.append(f"{current.strftime('%Y-%m')}-D1")
                next_d = current.replace(day=11)
            elif current.day <= 20:
                labels.append(f"{current.strftime('%Y-%m')}-D2")
                next_d = current.replace(day=21)
            else:
                labels.append(f"{current.strftime('%Y-%m')}-D3")
                # jump to next month day 1
                if current.month == 12:
                    next_d = date(current.year + 1, 1, 1)
                else:
                    next_d = date(current.year, current.month + 1, 1)
            current = next_d
    elif frequency == "Monthly":
        year, month = start.year, start.month
        while date(year, month, 1) <= end:
            labels.append(f"{year}-{month:02d}")
            month += 1
            if month > 12:
                month = 1
                year += 1
    elif frequency == "Quarterly":
        year, month = start.year, start.month
        while date(year, month, 1) <= end:
            q = (month - 1) // 3 + 1
            label = f"{year}-Q{q}"
            if label not in labels:
                labels.append(label)
            month += 3
            if month > 12:
                month -= 12
                year += 1
    elif frequency == "SemiAnnual":
        year, month = start.year, start.month
        while date(year, month, 1) <= end:
            h = 1 if month <= 6 else 2
            label = f"{year}-S{h}"
            if label not in labels:
                labels.append(label)
            month += 6
            if month > 12:
                month -= 12
                year += 1
    elif frequency == "Annual":
        year = start.year
        while date(year, 1, 1) <= end:
            labels.append(str(year))
            year += 1

    return labels
