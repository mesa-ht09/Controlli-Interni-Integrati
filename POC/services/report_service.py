from db.database import fetchall


def get_historical_report(campaign_id: int, filters: dict = None) -> list:
    """Closed campaign controls with efficacy rating."""
    sql = """
        SELECT cc.id as cc_id, cc.status as cc_status,
               camp.name as camp_name, camp.scope,
               le.code as le_code, le.name as le_name,
               c.code as ctrl_code, c.name as ctrl_name, c.frequency,
               u.full_name as owner_name,
               cv.efficacy_rating, cv.final_notes, cv.validated_at,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id) as total_occ,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id AND outcome='OK') as ok_occ,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id AND outcome='KO') as ko_occ,
               (SELECT COUNT(*) FROM gaps WHERE campaign_control_id=cc.id AND is_deleted=0) as gap_count
        FROM campaign_controls cc
        JOIN campaigns camp ON camp.id = cc.campaign_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN controls c ON c.id = cc.control_id
        LEFT JOIN users u ON u.id = c.owner_id
        LEFT JOIN control_validations cv ON cv.campaign_control_id = cc.id
        WHERE cc.campaign_id=? AND cc.status='Closed'
    """
    params = [campaign_id]

    if filters:
        if filters.get("le_id"):
            sql += " AND cc.legal_entity_id=?"
            params.append(filters["le_id"])
        if filters.get("efficacy_rating"):
            sql += " AND cv.efficacy_rating=?"
            params.append(filters["efficacy_rating"])

    sql += " ORDER BY le.code, c.code"
    return [dict(r) for r in fetchall(sql, params)]


def get_open_session_report(campaign_id: int) -> list:
    """All campaign controls with current status and occurrence progress."""
    sql = """
        SELECT cc.id as cc_id, cc.status as cc_status,
               camp.name as camp_name, camp.scope,
               le.code as le_code, le.name as le_name,
               c.code as ctrl_code, c.name as ctrl_name, c.frequency,
               u.full_name as owner_name,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id) as total_occ,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id AND status='Closed') as closed_occ,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id AND outcome='OK') as ok_occ,
               (SELECT COUNT(*) FROM control_occurrences WHERE campaign_control_id=cc.id AND outcome='KO') as ko_occ,
               (SELECT COUNT(*) FROM gaps WHERE campaign_control_id=cc.id AND is_deleted=0 AND status!='Closed') as open_gaps
        FROM campaign_controls cc
        JOIN campaigns camp ON camp.id = cc.campaign_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN controls c ON c.id = cc.control_id
        LEFT JOIN users u ON u.id = c.owner_id
        WHERE cc.campaign_id=?
        ORDER BY le.code, c.code
    """
    return [dict(r) for r in fetchall(sql, (campaign_id,))]


def get_fact_table(query: dict = None) -> list:
    """Full flat occurrence-level fact table for BI/export."""
    sql = """
        SELECT co.id as occ_id, co.period_start, co.period_end, co.status as occ_status,
               co.outcome, co.submitted_at,
               cc.id as cc_id, cc.status as cc_status,
               camp.name as camp_name, camp.scope, camp.start_date, camp.end_date,
               le.code as le_code, le.name as le_name,
               c.code as ctrl_code, c.name as ctrl_name, c.frequency,
               u.full_name as owner_name,
               cv.efficacy_rating,
               ov.outcome as val_outcome,
               (SELECT COUNT(*) FROM evidence_files WHERE occurrence_id=co.id) as evidence_count
        FROM control_occurrences co
        JOIN campaign_controls cc ON cc.id = co.campaign_control_id
        JOIN campaigns camp ON camp.id = cc.campaign_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN controls c ON c.id = cc.control_id
        LEFT JOIN users u ON u.id = c.owner_id
        LEFT JOIN control_validations cv ON cv.campaign_control_id=cc.id
        LEFT JOIN occurrence_validations ov ON ov.occurrence_id=co.id
        WHERE 1=1
    """
    params = []

    if query:
        if query.get("campaign_id"):
            sql += " AND cc.campaign_id=?"
            params.append(query["campaign_id"])
        if query.get("scope"):
            sql += " AND camp.scope=?"
            params.append(query["scope"])
        if query.get("le_id"):
            sql += " AND cc.legal_entity_id=?"
            params.append(query["le_id"])
        if query.get("from_date"):
            sql += " AND co.period_start>=?"
            params.append(query["from_date"])
        if query.get("to_date"):
            sql += " AND co.period_end<=?"
            params.append(query["to_date"])

    sql += " ORDER BY camp.name, le.code, c.code, co.period_start"
    return [dict(r) for r in fetchall(sql, params)]
