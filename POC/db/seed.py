from db.connection import get_connection
from db.migrations import run_migrations
from passlib.hash import bcrypt


def seed():
    run_migrations()
    conn = get_connection()
    c = conn.cursor()

    # Skip if already seeded
    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
        conn.close()
        return

    # --- Legal Entities ---
    c.execute("INSERT INTO legal_entities (name, code) VALUES (?, ?)", ("Banca Mediolanum SPA", "BM-SPA"))
    le1 = c.lastrowid
    c.execute("INSERT INTO legal_entities (name, code) VALUES (?, ?)", ("Mediolanum Asset Management", "MAM"))
    le2 = c.lastrowid
    c.execute("INSERT INTO legal_entities (name, code) VALUES (?, ?)", ("Mediolanum International Life", "MIL"))
    le3 = c.lastrowid

    # --- Processes ---
    c.execute("INSERT INTO processes (legal_entity_id, name, code, description) VALUES (?, ?, ?, ?)",
              (le1, "Gestione del Rischio Operativo", "PROC-001", "Processo di identificazione e gestione rischi operativi"))
    p1 = c.lastrowid
    c.execute("INSERT INTO processes (legal_entity_id, name, code, description) VALUES (?, ?, ?, ?)",
              (le1, "Compliance Normativa", "PROC-002", "Monitoraggio conformità normativa L.262 e L.272"))
    p2 = c.lastrowid
    c.execute("INSERT INTO processes (legal_entity_id, name, code, description) VALUES (?, ?, ?, ?)",
              (le2, "Rendicontazione ESG", "PROC-003", "Processo di rendicontazione CSRD e Tassonomia EU"))
    p3 = c.lastrowid

    # --- Sub-processes ---
    c.execute("INSERT INTO sub_processes (process_id, name, code) VALUES (?, ?, ?)", (p1, "Rilevazione Anomalie", "SP-001"))
    sp1 = c.lastrowid
    c.execute("INSERT INTO sub_processes (process_id, name, code) VALUES (?, ?, ?)", (p2, "Verifica Obblighi L.262", "SP-002"))
    sp2 = c.lastrowid

    # --- Activities ---
    c.execute("INSERT INTO activities (sub_process_id, name, code) VALUES (?, ?, ?)", (sp1, "Monitoraggio Transazioni", "ACT-001"))
    act1 = c.lastrowid
    c.execute("INSERT INTO activities (sub_process_id, name, code) VALUES (?, ?, ?)", (sp2, "Verifica Segnalazioni", "ACT-002"))
    act2 = c.lastrowid

    # --- Objectives ---
    c.execute("INSERT INTO objectives (activity_id, name, code) VALUES (?, ?, ?)", (act1, "Prevenire transazioni non autorizzate", "OBJ-001"))
    c.execute("INSERT INTO objectives (activity_id, name, code) VALUES (?, ?, ?)", (act2, "Garantire conformità segnalazioni", "OBJ-002"))

    # --- Procedures ---
    c.execute("INSERT INTO procedures (name, code) VALUES (?, ?)", ("Procedura Controllo Interno L.262", "PRC-262"))
    prc1 = c.lastrowid
    c.execute("INSERT INTO procedures (name, code) VALUES (?, ?)", ("Procedura Controllo Interno L.272", "PRC-272"))
    prc2 = c.lastrowid
    c.execute("INSERT INTO procedures (name, code) VALUES (?, ?)", ("Procedura CSRD Reporting", "PRC-CSRD"))
    prc3 = c.lastrowid

    # --- Risks ---
    c.execute("INSERT INTO risks (name, code, weight, significance, inherent_risk) VALUES (?, ?, ?, ?, ?)",
              ("Rischio di Non Conformità Normativa", "RSK-001", 3.0, "Alta", "Alto"))
    r1 = c.lastrowid
    c.execute("INSERT INTO risks (name, code, weight, significance, inherent_risk) VALUES (?, ?, ?, ?, ?)",
              ("Rischio Operativo Informatico", "RSK-002", 2.0, "Media", "Medio"))
    r2 = c.lastrowid
    c.execute("INSERT INTO risks (name, code, weight, significance, inherent_risk) VALUES (?, ?, ?, ?, ?)",
              ("Rischio di Reporting ESG", "RSK-003", 2.5, "Alta", "Medio-Alto"))
    r3 = c.lastrowid

    # --- Controls ---
    c.execute("""INSERT INTO controls (name, code, description, operating_mode, frequency, control_type)
                 VALUES (?, ?, ?, ?, ?, ?)""",
              ("Verifica Riconciliazione Conti", "CTR-001",
               "Controllo mensile della riconciliazione dei conti bancari",
               "Verifica manuale dei saldi contabili tramite confronto con estratti conto",
               "Monthly", "Preventivo"))
    ctrl1 = c.lastrowid
    c.execute("""INSERT INTO controls (name, code, description, operating_mode, frequency, control_type)
                 VALUES (?, ?, ?, ?, ?, ?)""",
              ("Monitoraggio Accessi Sistemi", "CTR-002",
               "Verifica settimanale dei log di accesso ai sistemi critici",
               "Analisi automatica dei log con revisione manuale delle anomalie",
               "Weekly", "Rilevativo"))
    ctrl2 = c.lastrowid
    c.execute("""INSERT INTO controls (name, code, description, operating_mode, frequency, control_type)
                 VALUES (?, ?, ?, ?, ?, ?)""",
              ("Revisione Segnalazioni L.262", "CTR-003",
               "Controllo trimestrale delle segnalazioni verso Banca d'Italia",
               "Revisione documentale delle segnalazioni e verifica completezza",
               "Quarterly", "Direttivo"))
    ctrl3 = c.lastrowid
    c.execute("""INSERT INTO controls (name, code, description, operating_mode, frequency, control_type)
                 VALUES (?, ?, ?, ?, ?, ?)""",
              ("Audit Conformità CSRD", "CTR-004",
               "Verifica semestrale della conformità agli obblighi CSRD",
               "Analisi documentale e interviste ai responsabili ESG",
               "SemiAnnual", "Preventivo"))
    ctrl4 = c.lastrowid
    c.execute("""INSERT INTO controls (name, code, description, operating_mode, frequency, control_type)
                 VALUES (?, ?, ?, ?, ?, ?)""",
              ("Controllo Giornaliero Transazioni", "CTR-005",
               "Verifica giornaliera delle transazioni sopra soglia",
               "Controllo automatico con alert manuale per eccezioni",
               "Daily", "Rilevativo"))
    ctrl5 = c.lastrowid

    # --- Users ---
    pw_admin = bcrypt.hash("admin123")
    pw_uacef = bcrypt.hash("uacef123")
    pw_owner = bcrypt.hash("owner123")

    c.execute("INSERT INTO users (username, email, password_hash, role, legal_entity_id) VALUES (?, ?, ?, ?, ?)",
              ("admin", "admin@mediolanum.it", pw_admin, "Admin", le1))
    uid_admin = c.lastrowid
    c.execute("INSERT INTO users (username, email, password_hash, role, legal_entity_id) VALUES (?, ?, ?, ?, ?)",
              ("uacef_user", "uacef@mediolanum.it", pw_uacef, "UACEF", le1))
    uid_uacef = c.lastrowid
    c.execute("INSERT INTO users (username, email, password_hash, role, legal_entity_id) VALUES (?, ?, ?, ?, ?)",
              ("owner_user", "owner@mediolanum.it", pw_owner, "ControlOwner", le1))
    uid_owner = c.lastrowid

    # --- RCA Matrix entries ---
    rca_entries = [
        ("L262", le1, p1, prc1, r1, ctrl1),
        ("L262", le1, p2, prc1, r1, ctrl3),
        ("L272", le1, p1, prc2, r2, ctrl2),
        ("L272", le1, p2, prc2, r2, ctrl5),
        ("CSRD", le2, p3, prc3, r3, ctrl4),
    ]
    for scope, le, proc, prc, risk, ctrl in rca_entries:
        c.execute("""INSERT OR IGNORE INTO rca_matrix
                     (scope, legal_entity_id, process_id, procedure_id, risk_id, control_id, is_enabled)
                     VALUES (?, ?, ?, ?, ?, ?, 1)""",
                  (scope, le, proc, prc, risk, ctrl))

    # --- Sample Active Campaign ---
    c.execute("""INSERT INTO campaigns (name, matrix_scope, company_id, start_date, end_date, competency_date, status, created_by)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
              ("Campagna L.262 Q1 2026", "L262", le1, "2026-01-01", "2026-03-31", "2026-03-31", "Active", uid_uacef))
    camp1 = c.lastrowid

    # Build campaign_controls from RCA entries for L262 / le1
    rca_rows = c.execute("""
        SELECT control_id FROM rca_matrix
        WHERE scope = 'L262' AND legal_entity_id = ? AND is_enabled = 1
    """, (le1,)).fetchall()

    for row in rca_rows:
        ctrl_id = row["control_id"]
        c.execute("""INSERT INTO campaign_controls (campaign_id, control_id, control_owner_id, status)
                     VALUES (?, ?, ?, 'Open')""", (camp1, ctrl_id, uid_owner))
        cc_id = c.lastrowid

        # Get control frequency to generate occurrences
        ctrl_row = c.execute("SELECT frequency FROM controls WHERE id = ?", (ctrl_id,)).fetchone()
        frequency = ctrl_row["frequency"] if ctrl_row else "Monthly"

        occurrences = _generate_occurrence_labels("2026-01-01", "2026-03-31", frequency)
        for label in occurrences:
            c.execute("""INSERT INTO control_occurrences (campaign_control_id, period_label)
                         VALUES (?, ?)""", (cc_id, label))

        # Alert config
        threshold = 10
        c.execute("""INSERT INTO alert_configs (campaign_id, control_id, frequency, alert_threshold_day)
                     VALUES (?, ?, ?, ?)""", (camp1, ctrl_id, frequency, threshold))

    conn.commit()
    conn.close()
    print("Database seeded successfully.")


def _generate_occurrence_labels(start_date: str, end_date: str, frequency: str) -> list:
    from datetime import date, timedelta
    import calendar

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
            day = current.day
            if day <= 10:
                labels.append(f"{current.strftime('%Y-%m')}-D1")
            elif day <= 20:
                labels.append(f"{current.strftime('%Y-%m')}-D2")
            else:
                labels.append(f"{current.strftime('%Y-%m')}-D3")
            current += timedelta(days=10)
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
            labels.append(f"{year}-Q{q}")
            month += 3
            if month > 12:
                month -= 12
                year += 1
    elif frequency == "SemiAnnual":
        year, month = start.year, start.month
        while date(year, month, 1) <= end:
            h = 1 if month <= 6 else 2
            labels.append(f"{year}-S{h}")
            month += 6
            if month > 12:
                month -= 12
                year += 1
    elif frequency == "Annual":
        year = start.year
        while date(year, 1, 1) <= end:
            labels.append(str(year))
            year += 1

    # Deduplicate preserving order
    seen = set()
    unique = []
    for lbl in labels:
        if lbl not in seen:
            seen.add(lbl)
            unique.append(lbl)
    return unique


if __name__ == "__main__":
    seed()
    print("Done.")
