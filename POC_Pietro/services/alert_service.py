import calendar
from datetime import date, timedelta
from db.database import fetchall, execute


def get_alert_threshold_date(frequency: str, period_end_date: str) -> str:
    """
    Daily/Weekly/Decade/Monthly → day 10 of next month
    Quarterly/SemiAnnual/Annual → day 10 of month after period end
    Returns ISO date string.
    """
    period_end = date.fromisoformat(period_end_date)

    if frequency in ("Daily", "Weekly", "Decade", "Monthly"):
        # Day 10 of next month
        if period_end.month == 12:
            threshold = date(period_end.year + 1, 1, 10)
        else:
            threshold = date(period_end.year, period_end.month + 1, 10)
    else:
        # Quarterly / SemiAnnual / Annual → day 10 of month after period end
        if period_end.month == 12:
            threshold = date(period_end.year + 1, 1, 10)
        else:
            threshold = date(period_end.year, period_end.month + 1, 10)

    return threshold.isoformat()


def get_pending_alerts() -> list:
    """Return list of overdue occurrences (past threshold, not submitted)."""
    today = date.today().isoformat()
    rows = fetchall("""
        SELECT co.id as occurrence_id, co.period_start, co.period_end,
               c.code as ctrl_code, c.name as ctrl_name, c.frequency,
               le.name as le_name, camp.name as camp_name,
               u.full_name as owner_name
        FROM control_occurrences co
        JOIN campaign_controls cc ON cc.id = co.campaign_control_id
        JOIN controls c ON c.id = cc.control_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN campaigns camp ON camp.id = cc.campaign_id
        LEFT JOIN users u ON u.id = c.owner_id
        WHERE co.status IN ('Open','InProgress')
          AND camp.status = 'Active'
    """)

    overdue = []
    for row in rows:
        threshold = get_alert_threshold_date(row["frequency"], row["period_end"])
        if threshold < today:
            overdue.append(dict(row) | {"threshold_date": threshold})

    return overdue


def process_scheduled_alerts():
    """Check all active campaign controls and log alerts for overdue occurrences."""
    pending = get_pending_alerts()
    for item in pending:
        # Check if we already logged an alert today for this occurrence
        already = fetchall(
            """SELECT id FROM alert_logs
               WHERE campaign_control_id = (
                   SELECT campaign_control_id FROM control_occurrences WHERE id=?
               ) AND date(sent_at) = date('now')""",
            (item["occurrence_id"],),
        )
        if not already:
            cc_id_row = fetchall(
                "SELECT campaign_control_id FROM control_occurrences WHERE id=?",
                (item["occurrence_id"],),
            )
            if cc_id_row:
                execute(
                    """INSERT INTO alert_logs (campaign_control_id, alert_type, message)
                       VALUES (?,?,?)""",
                    (
                        cc_id_row[0]["campaign_control_id"],
                        "OVERDUE",
                        f"Occorrenza {item['occurrence_id']} ({item['period_start']}→{item['period_end']}) scaduta.",
                    ),
                )
