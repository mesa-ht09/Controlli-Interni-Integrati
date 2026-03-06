-- PROCOMP GRC Seed Data

-- Users (passwords: admin123, owner123, uacef123)
INSERT OR IGNORE INTO users (id, username, password_hash, full_name, email, role) VALUES
(1, 'admin',  '$2b$12$yygp5vkC3YHT9pCvh5hrMOL6ln6C5q/FUyzpCPOW.uUtwIeKRdC2a', 'Administrator',     'admin@mediolanum.it',  'Admin'),
(2, 'owner1', '$2b$12$/nAg05DChmQHnqkEc2kyzOUvWwJL3ViyTb57S1t.Av6uoeoMtjOhm', 'Marco Rossi',       'marco.rossi@mediolanum.it', 'ControlOwner'),
(3, 'uacef1', '$2b$12$PrK5QDPircOa..5/c6hdouX1m8gxfcgeBNoxwhMign/guJXPOgDuS', 'Giulia Bianchi',    'giulia.bianchi@mediolanum.it', 'UACEF'),
(4, 'annex1', '$2b$12$/nAg05DChmQHnqkEc2kyzOUvWwJL3ViyTb57S1t.Av6uoeoMtjOhm', 'Luca Verdi',        'luca.verdi@mediolanum.it', 'ControlAnnex');

-- Legal Entities
INSERT OR IGNORE INTO legal_entities (id, code, name, description, created_by) VALUES
(1, 'BM',  'Banca Mediolanum SPA',          'Capogruppo bancaria',               1),
(2, 'MGR', 'Mediolanum Gestione Rischi SRL', 'Società di gestione rischi',        1),
(3, 'MIS', 'Mediolanum International Funds', 'Fondi di investimento internazionali', 1);

-- Processes
INSERT OR IGNORE INTO processes (id, code, name, regulatory_scope, description, created_by) VALUES
(1, 'P-L262-01', 'Informativa Finanziaria',      'L262',    'Processo di controllo sull informativa finanziaria', 1),
(2, 'P-L262-02', 'Chiusura Contabile',           'L262',    'Processo di chiusura e riconciliazione contabile',  1),
(3, 'P-L272-01', 'Antiriciclaggio',              'L272',    'Processo AML e conformità normativa',               1),
(4, 'P-CSRD-01', 'Reporting di Sostenibilità',   'CSRD',    'Processo di rendicontazione ESG',                   1),
(5, 'P-TAX-01',  'Tassonomia Verde',             'Taxonomy','Classificazione attività eco-compatibili',          1);

-- Sub-Processes
INSERT OR IGNORE INTO sub_processes (id, process_id, code, name, created_by) VALUES
(1, 1, 'SP-L262-01-A', 'Raccolta dati finanziari',     1),
(2, 1, 'SP-L262-01-B', 'Validazione dati',              1),
(3, 2, 'SP-L262-02-A', 'Riconciliazione banche',        1),
(4, 3, 'SP-L272-01-A', 'KYC clienti',                   1),
(5, 4, 'SP-CSRD-01-A', 'Raccolta dati ESG',             1);

-- Activities
INSERT OR IGNORE INTO activities (id, sub_process_id, code, name, created_by) VALUES
(1, 1, 'ACT-001', 'Estrazione dati da ERP',            1),
(2, 1, 'ACT-002', 'Controllo completezza dati',        1),
(3, 2, 'ACT-003', 'Review dati da controller',         1),
(4, 3, 'ACT-004', 'Riconciliazione conti correnti',    1),
(5, 4, 'ACT-005', 'Verifica profilo cliente',          1),
(6, 5, 'ACT-006', 'Calcolo emissioni CO2',             1);

-- Objectives
INSERT OR IGNORE INTO objectives (id, code, name, created_by) VALUES
(1, 'OBJ-001', 'Accuratezza Reporting Finanziario', 1),
(2, 'OBJ-002', 'Conformità Normativa AML',          1),
(3, 'OBJ-003', 'Sostenibilità ESG',                  1);

-- Risks
INSERT OR IGNORE INTO risks (id, objective_id, code, name, description, type, created_by) VALUES
(1, 1, 'RSK-001', 'Errori nei dati finanziari',      'Rischio di errori nei report finanziari', '262', 1),
(2, 1, 'RSK-002', 'Frodi contabili',                 'Rischio di manipolazione contabile',       '262', 1),
(3, 2, 'RSK-003', 'Riciclaggio di denaro',           'Rischio di transazioni illecite',          '231', 1),
(4, 3, 'RSK-004', 'Greenwashing',                    'Rischio di dichiarazioni ESG false',       'ESG', 1);

-- Controls
INSERT OR IGNORE INTO controls (id, code, name, description, frequency, owner_id, annex_id, risk_id, activity_id, created_by) VALUES
(1, 'CTR-001', 'Riconciliazione mensile conti',       'Riconciliazione mensile di tutti i conti bancari',         'Monthly',    2, 4, 1, 4, 1),
(2, 'CTR-002', 'Verifica KYC clienti nuovi',          'Verifica identità e profilo rischio clienti nuovi',        'Weekly',     2, 4, 3, 5, 1),
(3, 'CTR-003', 'Review trimestrale dati ESG',         'Revisione trimestrale dei dati di sostenibilità',          'Quarterly',  2, 4, 4, 6, 1),
(4, 'CTR-004', 'Estrazione giornaliera dati ERP',     'Estrazione e verifica dei dati dal sistema ERP',           'Daily',      2, 4, 1, 1, 1),
(5, 'CTR-005', 'Reporting semestrale L262',           'Predisposizione report semestrale ex L.262',               'SemiAnnual', 2, 4, 2, 3, 1);

-- RCA Matrix Entries
INSERT OR IGNORE INTO rca_matrix_entries (scope, legal_entity_id, control_id, is_enabled, created_by) VALUES
('L262', 1, 1, 1, 1),
('L262', 1, 4, 1, 1),
('L262', 1, 5, 1, 1),
('L262', 2, 1, 1, 1),
('L262', 2, 5, 1, 1),
('L272', 1, 2, 1, 1),
('L272', 2, 2, 1, 1),
('CSRD', 1, 3, 1, 1),
('CSRD', 3, 3, 1, 1),
('Taxonomy', 1, 3, 1, 1);

-- Active Campaign
INSERT OR IGNORE INTO campaigns (id, name, scope, start_date, end_date, status, description, created_by) VALUES
(1, 'Campagna L262 2025', 'L262', '2025-01-01', '2025-12-31', 'Active', 'Campagna annuale controlli L262', 1);

-- Campaign Controls
INSERT OR IGNORE INTO campaign_controls (id, campaign_id, control_id, legal_entity_id, status, assigned_to, created_by) VALUES
(1, 1, 1, 1, 'InProgress', 2, 1),
(2, 1, 4, 1, 'Open',       2, 1),
(3, 1, 5, 1, 'Open',       2, 1),
(4, 1, 1, 2, 'Open',       2, 1),
(5, 1, 5, 2, 'Open',       2, 1);

-- Control Occurrences for campaign_control 1 (Monthly - Jan/Feb/Mar 2025)
INSERT OR IGNORE INTO control_occurrences (id, campaign_control_id, period_start, period_end, status, outcome, notes, submitted_at, submitted_by, created_by) VALUES
(1, 1, '2025-01-01', '2025-01-31', 'Closed',     'OK',  'Riconciliazione completata senza anomalie', '2025-02-05 10:00:00', 2, 1),
(2, 1, '2025-02-01', '2025-02-28', 'Validating', 'OK',  'Riconciliazione completata',                '2025-03-04 09:00:00', 2, 1),
(3, 1, '2025-03-01', '2025-03-31', 'Open',       NULL,  NULL, NULL, NULL, 1);

-- Control Occurrences for campaign_control 2 (Daily - sample week)
INSERT OR IGNORE INTO control_occurrences (id, campaign_control_id, period_start, period_end, status, created_by) VALUES
(4, 2, '2025-01-01', '2025-01-01', 'Open', 1),
(5, 2, '2025-01-02', '2025-01-02', 'Open', 1);
