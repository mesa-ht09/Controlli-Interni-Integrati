from db.connection import get_connection

SCOPES = ["L262", "L272", "CSRD", "Taxonomy"]


def get_rca_matrix(scope: str) -> list[dict]:
    conn = get_connection()
    rows = conn.execute("""
        SELECT
            r.id,
            r.scope,
            r.is_enabled,
            le.id AS legal_entity_id,  le.name AS legal_entity_name,
            p.id  AS process_id,       p.name  AS process_name,
            prc.id AS procedure_id,    prc.name AS procedure_name,
            rk.id  AS risk_id,         rk.name  AS risk_name,
            c.id   AS control_id,      c.name   AS control_name,
            c.code AS control_code,    c.frequency AS control_frequency
        FROM rca_matrix r
        LEFT JOIN legal_entities le  ON r.legal_entity_id = le.id
        LEFT JOIN processes p        ON r.process_id      = p.id
        LEFT JOIN procedures prc     ON r.procedure_id    = prc.id
        LEFT JOIN risks rk           ON r.risk_id         = rk.id
        LEFT JOIN controls c         ON r.control_id      = c.id
        WHERE r.scope = ?
        ORDER BY le.name, p.name, c.code
    """, (scope,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_rca_entry(scope: str, legal_entity_id: int, process_id: int | None,
                  procedure_id: int | None, risk_id: int | None, control_id: int) -> int:
    conn = get_connection()
    c = conn.execute("""
        INSERT OR IGNORE INTO rca_matrix
            (scope, legal_entity_id, process_id, procedure_id, risk_id, control_id, is_enabled)
        VALUES (?, ?, ?, ?, ?, ?, 1)
    """, (scope, legal_entity_id, process_id, procedure_id, risk_id, control_id))
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return rid


def remove_rca_entry(entry_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM rca_matrix WHERE id = ?", (entry_id,))
    conn.commit()
    conn.close()


def toggle_rca_entry(entry_id: int, is_enabled: bool):
    conn = get_connection()
    conn.execute("UPDATE rca_matrix SET is_enabled = ? WHERE id = ?",
                 (1 if is_enabled else 0, entry_id))
    conn.commit()
    conn.close()


def get_enabled_controls_for_campaign(scope: str, company_id: int) -> list[dict]:
    conn = get_connection()
    rows = conn.execute("""
        SELECT
            c.id, c.name, c.code, c.frequency, c.description, c.operating_mode,
            r.legal_entity_id,
            r.process_id,
            p.name AS process_name,
            le.name AS legal_entity_name
        FROM rca_matrix r
        JOIN controls c       ON r.control_id      = c.id
        JOIN legal_entities le ON r.legal_entity_id = le.id
        LEFT JOIN processes p  ON r.process_id      = p.id
        WHERE r.scope = ? AND r.legal_entity_id = ? AND r.is_enabled = 1 AND c.is_active = 1
    """, (scope, company_id)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
