from datetime import date, timedelta
from db.database import fetchall, fetchone, execute, audit_log


def _occurrences_for_frequency(frequency: str, start: date, end: date) -> list[tuple[date, date]]:
    """Return list of (period_start, period_end) tuples for the given frequency."""
    periods = []
    cursor = start

    if frequency == "Daily":
        while cursor <= end:
            periods.append((cursor, cursor))
            cursor += timedelta(days=1)

    elif frequency == "Weekly":
        # Start from Monday of the week containing start
        cursor = start - timedelta(days=start.weekday())
        while cursor <= end:
            p_start = max(cursor, start)
            p_end = min(cursor + timedelta(days=6), end)
            periods.append((p_start, p_end))
            cursor += timedelta(weeks=1)

    elif frequency == "Decade":
        # Decades: 1-10, 11-20, 21-end of month
        y, m = start.year, start.month
        while date(y, m, 1) <= end:
            for d_start_day, d_end_day in [(1, 10), (11, 20), (21, None)]:
                import calendar
                last = d_end_day or calendar.monthrange(y, m)[1]
                p_start = date(y, m, d_start_day)
                p_end = date(y, m, last)
                if p_end >= start and p_start <= end:
                    periods.append((max(p_start, start), min(p_end, end)))
            m += 1
            if m > 12:
                m = 1
                y += 1

    elif frequency == "Monthly":
        y, m = start.year, start.month
        while True:
            import calendar
            p_start = date(y, m, 1)
            p_end = date(y, m, calendar.monthrange(y, m)[1])
            if p_start > end:
                break
            periods.append((max(p_start, start), min(p_end, end)))
            m += 1
            if m > 12:
                m = 1
                y += 1

    elif frequency == "Quarterly":
        quarters = [(1, 3), (4, 6), (7, 9), (10, 12)]
        for year in range(start.year, end.year + 1):
            for q_start_m, q_end_m in quarters:
                import calendar
                p_start = date(year, q_start_m, 1)
                p_end = date(year, q_end_m, calendar.monthrange(year, q_end_m)[1])
                if p_end >= start and p_start <= end:
                    periods.append((max(p_start, start), min(p_end, end)))

    elif frequency == "SemiAnnual":
        halves = [(1, 6), (7, 12)]
        for year in range(start.year, end.year + 1):
            for h_start_m, h_end_m in halves:
                import calendar
                p_start = date(year, h_start_m, 1)
                p_end = date(year, h_end_m, calendar.monthrange(year, h_end_m)[1])
                if p_end >= start and p_start <= end:
                    periods.append((max(p_start, start), min(p_end, end)))

    elif frequency == "Annual":
        for year in range(start.year, end.year + 1):
            p_start = date(year, 1, 1)
            p_end = date(year, 12, 31)
            if p_end >= start and p_start <= end:
                periods.append((max(p_start, start), min(p_end, end)))

    return periods


def create_campaign(campaign_id: int, created_by: int):
    """
    Generate campaign_controls + control_occurrences for an Active campaign.
    Uses rca_matrix_entries to find applicable controls.
    """
    campaign = fetchone("SELECT * FROM campaigns WHERE id=?", (campaign_id,))
    if not campaign:
        raise ValueError(f"Campaign {campaign_id} not found")

    scope = campaign["scope"]
    start = date.fromisoformat(campaign["start_date"])
    end = date.fromisoformat(campaign["end_date"])

    entries = fetchall(
        """SELECT rca.*, c.frequency, c.owner_id
           FROM rca_matrix_entries rca
           JOIN controls c ON c.id = rca.control_id
           WHERE rca.scope=? AND rca.is_enabled=1 AND c.is_deleted=0""",
        (scope,),
    )

    for entry in entries:
        # Create campaign_control
        existing = fetchone(
            "SELECT id FROM campaign_controls WHERE campaign_id=? AND control_id=? AND legal_entity_id=?",
            (campaign_id, entry["control_id"], entry["legal_entity_id"]),
        )
        if existing:
            cc_id = existing["id"]
        else:
            cur = execute(
                """INSERT INTO campaign_controls
                   (campaign_id, control_id, legal_entity_id, status, assigned_to, created_by)
                   VALUES (?,?,?,?,?,?)""",
                (campaign_id, entry["control_id"], entry["legal_entity_id"],
                 "Open", entry["owner_id"], created_by),
            )
            cc_id = cur.lastrowid
            audit_log("campaign_controls", cc_id, "INSERT", created_by,
                      new_value={"campaign_id": campaign_id, "control_id": entry["control_id"]})

        # Create occurrences
        periods = _occurrences_for_frequency(entry["frequency"], start, end)
        for p_start, p_end in periods:
            already = fetchone(
                "SELECT id FROM control_occurrences WHERE campaign_control_id=? AND period_start=? AND period_end=?",
                (cc_id, p_start.isoformat(), p_end.isoformat()),
            )
            if not already:
                cur2 = execute(
                    """INSERT INTO control_occurrences
                       (campaign_control_id, period_start, period_end, status, created_by)
                       VALUES (?,?,?,?,?)""",
                    (cc_id, p_start.isoformat(), p_end.isoformat(), "Open", created_by),
                )
                audit_log("control_occurrences", cur2.lastrowid, "INSERT", created_by,
                          new_value={"campaign_control_id": cc_id, "period": p_start.isoformat()})


def get_campaign_tree(campaign_id: int) -> dict:
    """Return nested dict: LegalEntity → Control → list[occurrences]"""
    cc_rows = fetchall(
        """SELECT cc.id as cc_id, cc.status as cc_status,
                  le.id as le_id, le.code as le_code, le.name as le_name,
                  c.id as c_id, c.code as c_code, c.name as c_name, c.frequency
           FROM campaign_controls cc
           JOIN legal_entities le ON le.id = cc.legal_entity_id
           JOIN controls c ON c.id = cc.control_id
           WHERE cc.campaign_id=?
           ORDER BY le.code, c.code""",
        (campaign_id,),
    )

    tree = {}
    for row in cc_rows:
        le_key = (row["le_id"], row["le_code"], row["le_name"])
        if le_key not in tree:
            tree[le_key] = {}
        ctrl_key = (row["c_id"], row["cc_id"], row["c_code"], row["c_name"], row["frequency"], row["cc_status"])
        occurrences = fetchall(
            "SELECT * FROM control_occurrences WHERE campaign_control_id=? ORDER BY period_start",
            (row["cc_id"],),
        )
        tree[le_key][ctrl_key] = [dict(o) for o in occurrences]

    return tree


def get_campaign_monitoring(campaign_id: int, filters: dict = None) -> list:
    """Return flat list of campaign controls with status + progress metrics."""
    sql = """
        SELECT cc.id, cc.status,
               le.code as le_code, le.name as le_name,
               c.code as ctrl_code, c.name as ctrl_name, c.frequency,
               u.full_name as owner_name,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id) as total_occ,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id AND status='Closed') as closed_occ,
               (SELECT COUNT(*) FROM gaps WHERE campaign_control_id=cc.id AND is_deleted=0) as gap_count
        FROM campaign_controls cc
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN controls c ON c.id = cc.control_id
        LEFT JOIN users u ON u.id = c.owner_id
        WHERE cc.campaign_id=?
    """
    params = [campaign_id]

    if filters:
        if filters.get("status"):
            sql += " AND cc.status=?"
            params.append(filters["status"])
        if filters.get("le_id"):
            sql += " AND cc.legal_entity_id=?"
            params.append(filters["le_id"])

    sql += " ORDER BY le.code, c.code"
    rows = fetchall(sql, params)
    return [dict(r) for r in rows]
