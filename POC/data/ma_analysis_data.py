# M&A Risk & Control Analysis — static dataset
# Source: MA_Risk_Control_Analysis_v2.docx  (GR_LG_P_n.46_v.02)
# Framework: COSO Internal Control + ISO 31000:2018

RISKS = [
    {"id": "R01", "cat": "Operational",  "phase": "Origination",                "desc": "M&A opportunity developed outside funzione global strategy channel, leading to uncoordinated initiatives misaligned with Industrial Plan.", "reg": "N/A"},
    {"id": "R02", "cat": "Operational",  "phase": "Origination",                "desc": "Clean Team not constituted promptly, causing uncontrolled dissemination of commercially sensitive deal information.", "reg": "N/A"},
    {"id": "R03", "cat": "Operational",  "phase": "Origination",                "desc": "No Referente di Progetto nominated, creating accountability and coordination gaps throughout the process.", "reg": "N/A"},
    {"id": "R04", "cat": "Operational",  "phase": "Feasibility Analysis",       "desc": "Preliminary feasibility analysis incomplete or superficial, producing insufficient data for Gate 1 decision.", "reg": "N/A"},
    {"id": "R05", "cat": "Operational",  "phase": "Gate 1 / Gate 2",            "desc": "Gate dossier submitted to Comitato Capital Allocation materially incomplete, leading to decisions based on inadequate information.", "reg": "N/A"},
    {"id": "R06", "cat": "Operational",  "phase": "Due Diligence / Gate 2",     "desc": "Working Group members not enrolled in Clean Team, breaching information-barrier integrity.", "reg": "N/A"},
    {"id": "R07", "cat": "Operational",  "phase": "Due Diligence / Gate 2",     "desc": "Specialist Working Group functions fail to deliver timely inputs, delaying the Gate 2 dossier.", "reg": "N/A"},
    {"id": "R08", "cat": "Operational",  "phase": "Signing / Closing",          "desc": "Integration/separation plan not initiated between signing and closing, causing day-one operational failures.", "reg": "N/A"},
    {"id": "R09", "cat": "Operational",  "phase": "Monitoring",                 "desc": "Post-closing contractual obligations missed due to absence of a structured monitoring calendar.", "reg": "N/A"},
    {"id": "R10", "cat": "Operational",  "phase": "Feasibility Analysis",       "desc": "M&A pipeline not updated quarterly, impairing Group-level capital allocation and strategic planning.", "reg": "N/A"},
    {"id": "R11", "cat": "Regulatory",   "phase": "Origination / Due Diligence","desc": "Exchange of commercially sensitive information with competitors before Clean Team is operational — antitrust violation.", "reg": "TFEU Art.101 · L.287/1990 · Codice Etico FS"},
    {"id": "R12", "cat": "Regulatory",   "phase": "Gate 2 / Signing / Closing", "desc": "Failure to notify antitrust authorities when merger control thresholds are met.", "reg": "EUMR 139/2004 · L.287/1990 Art.16 · Reg.UE 2022/2560"},
    {"id": "R13", "cat": "Regulatory",   "phase": "Feasibility / Due Diligence","desc": "State aid compatibility not assessed in time, resulting in unauthorized state aid and obligation to recover funds.", "reg": "TFEU Art.107-109 · EU State Aid Reg. 2015/1589"},
    {"id": "R14", "cat": "Regulatory",   "phase": "All phases",                 "desc": "Corruption, bribery or improper payments in connection with the M&A transaction.", "reg": "D.Lgs.231/2001 · Policy Anti-Corruption FS · Codice Etico FS"},
    {"id": "R15", "cat": "Regulatory",   "phase": "All phases",                 "desc": "Breach of insider trading / market abuse regulations through improper handling of price-sensitive information.", "reg": "MAR 596/2014 · TUF D.Lgs.58/1998 · Reg. FS info privilegiate"},
    {"id": "R16", "cat": "Regulatory",   "phase": "Due Diligence / Gate 2",     "desc": "Personal data shared with external advisors or in VDR without adequate DPA or transfer safeguards — GDPR violation.", "reg": "GDPR 2016/679 Art.28 & 46 · Framework DP Gruppo FS"},
    {"id": "R17", "cat": "Regulatory",   "phase": "Origination / Feasibility",  "desc": "Engagement with a sanctions-exposed counterpart without adequate screening.", "reg": "Sanction Policy FS · Reg.UE 269/2014, 833/2014 · OFAC SDN"},
    {"id": "R18", "cat": "Regulatory",   "phase": "Gate 2",                     "desc": "Related Parties not identified before Gate 2, bypassing mandatory related-party governance process.", "reg": "Policy Parti Correlate FS · Codice Civile Art.2391 · Modello Governance FS"},
    {"id": "R19", "cat": "Financial",    "phase": "Due Diligence / Gate 2",     "desc": "Incorrect or manipulated valuation (WACC, Business Plan, synergies) leading to material overpayment.", "reg": "IAS/IFRS 3 (if applicable)"},
    {"id": "R20", "cat": "Financial",    "phase": "Gate 2 / Binding Offer",     "desc": "Binding Offer signed without full Comitato Capital Allocation Gate 2 authorization — unauthorized financial commitment.", "reg": "Modello Governance FS · Sistema deleghe e poteri FS"},
    {"id": "R21", "cat": "Financial",    "phase": "Signing / Closing",          "desc": "Funding not confirmed before signing SPA, creating closing risk and potential breach of payment obligations.", "reg": "N/A"},
    {"id": "R22", "cat": "Financial",    "phase": "Monitoring",                 "desc": "Post-execution financial performance deviates materially from Business Plan without timely detection.", "reg": "IAS 36 impairment testing (if applicable)"},
    {"id": "R23", "cat": "Financial",    "phase": "Gate 2 (Advisor Selection)", "desc": "Advisor selection does not comply with Group procurement rules.", "reg": "D.Lgs.36/2023 · Regolamento Procurement FS"},
    {"id": "R24", "cat": "Reputational", "phase": "Feasibility / Due Diligence","desc": "Integrity Due Diligence inadequate, resulting in association with a party involved in corruption or organized crime.", "reg": "D.Lgs.231/2001 · Policy Anti-Corruption FS · D.Lgs.231/2007 AML"},
    {"id": "R25", "cat": "Reputational", "phase": "All phases",                 "desc": "Confidential deal information leaked externally before authorized communication.", "reg": "Framework Classificaz. Info FS · MAR 596/2014 · Codice Etico FS"},
    {"id": "R26", "cat": "Reputational", "phase": "All phases",                 "desc": "Personnel have undisclosed conflicts of interest, biasing transaction terms or advisor selection.", "reg": "Codice Etico FS · Codice Civile Art.2391 · D.Lgs.231/2001 · Policy Anti-Corruption FS"},
    {"id": "R27", "cat": "Reputational", "phase": "Signing / Closing",          "desc": "Cyber incident at target between signing and closing materially alters risk profile but is not detected in time.", "reg": "GDPR 2016/679 · DORA 2022/2554 · Framework DP Gruppo FS"},
]

CONTROLS = [
    {"id": "C01", "type": "Preventive", "risks": ["R01", "R04"],                          "desc": "Mandatory channelling of all M&A proposals through funzione global strategy & international di Holding from Origination."},
    {"id": "C02", "type": "Preventive", "risks": ["R02", "R11", "R15", "R25"],            "desc": "Clean Team constitution with NDA subscription required from each member before access to deal information."},
    {"id": "C03", "type": "Preventive", "risks": ["R02", "R25"],                          "desc": "Clean Team managed on a nominative basis; extensions and removals require explicit management."},
    {"id": "C04", "type": "Preventive", "risks": ["R05", "R25"],                          "desc": "Dedicated project repository opened by funzione M&A per initiative for all relevant documentation."},
    {"id": "C05", "type": "Preventive", "risks": ["R03", "R07"],                          "desc": "Nomination of a Referente di Progetto as single focal point for the proposing entity."},
    {"id": "C06", "type": "Preventive", "risks": ["R17", "R24"],                          "desc": "Preliminary compliance desk analysis on target and counterparts by funzione compliance di Holding."},
    {"id": "C07", "type": "Preventive", "risks": ["R04", "R10"],                          "desc": "Strategic coherence verification: alignment with Group Industrial Plan is mandatory in feasibility analysis."},
    {"id": "C08", "type": "Preventive", "risks": ["R11", "R12", "R14"],                   "desc": "Preliminary antitrust, legal, corporate and compliance analysis mandatory for Gate 1 dossier."},
    {"id": "C09", "type": "Preventive", "risks": ["R05", "R20"],                          "desc": "Mandatory Gate 1 nulla osta from Comitato Capital Allocation before proceeding to Due Diligence."},
    {"id": "C10", "type": "Preventive", "risks": ["R23"],                                 "desc": "Advisor selection subject to existing Group procurement procedures."},
    {"id": "C11", "type": "Preventive", "risks": ["R06", "R25"],                          "desc": "Working Group membership restricted to Clean Team members during due diligence."},
    {"id": "C12", "type": "Preventive", "risks": ["R04", "R07", "R12", "R13", "R16", "R17", "R19"], "desc": "Multi-specialist Working Group covering all material risk areas."},
    {"id": "C13", "type": "Preventive", "risks": ["R19"],                                 "desc": "WACC elaboration by funzione finanza di Holding for methodologically consistent target valuation."},
    {"id": "C14", "type": "Preventive", "risks": ["R19", "R22"],                          "desc": "Business Plan verification and financial coherence check against Group Industrial Plan assumptions."},
    {"id": "C15", "type": "Preventive", "risks": ["R14", "R17", "R24"],                   "desc": "Integrity Due Diligence (IDiD) conducted by funzione compliance as mandatory Working Group activity."},
    {"id": "C16", "type": "Preventive", "risks": ["R11", "R12"],                          "desc": "Antitrust and regulatory assessment by funzione affari regolatori e antitrust as mandatory WG member."},
    {"id": "C17", "type": "Preventive", "risks": ["R13"],                                 "desc": "State aid compatibility assessment by funzione affari legislativi fondi pubblici e aiuti di stato."},
    {"id": "C18", "type": "Preventive", "risks": ["R19"],                                 "desc": "Tax due diligence and fiscal risk analysis by funzione fiscale di Holding."},
    {"id": "C19", "type": "Preventive", "risks": ["R17"],                                 "desc": "Enterprise security risk analysis and country-risk monitoring for international transactions."},
    {"id": "C20", "type": "Preventive", "risks": ["R27"],                                 "desc": "Cyber security assessment of the target by funzione cyber & information security di Holding."},
    {"id": "C21", "type": "Preventive", "risks": ["R18"],                                 "desc": "Related Party screening before submitting the Gate 2 dossier."},
    {"id": "C22", "type": "Preventive", "risks": ["R05", "R19", "R20"],                   "desc": "Mandatory Gate 2 nulla osta from Comitato Capital Allocation for the Binding Offer."},
    {"id": "C23", "type": "Preventive", "risks": ["R20"],                                 "desc": "Post-Gate-2 negotiation strictly compliant with Comitato indications, coordinated by funzione M&A."},
    {"id": "C24", "type": "Preventive", "risks": ["R20"],                                 "desc": "Board of Directors approval: presenting transaction for CdA approval by proposing Group company."},
    {"id": "C25", "type": "Detective",  "risks": ["R27"],                                 "desc": "Cyber monitoring between signing and closing by funzione Cyber di Holding."},
    {"id": "C26", "type": "Preventive", "risks": ["R10"],                                 "desc": "Quarterly M&A pipeline reporting by funzione global strategy & international di Holding."},
    {"id": "C27", "type": "Detective",  "risks": ["R09", "R22"],                          "desc": "Post-closing monitoring of conditions subsequent, price adjustments, earn-out and option exercise."},
    {"id": "C28", "type": "Detective",  "risks": ["R22"],                                 "desc": "Post-execution performance analysis and variance reporting to the Comitato."},
    {"id": "C29", "type": "Preventive", "risks": ["R05", "R14", "R15", "R25"],            "desc": "Traceability and document retention: all actors must ensure decision-making traceability."},
    {"id": "C30", "type": "Preventive", "risks": ["R14", "R26"],                          "desc": "Segregation of responsibilities: operational activity owner always distinct from control/monitoring actor."},
    {"id": "C31", "type": "Preventive", "risks": ["R26"],                                 "desc": "Conflicts of interest avoidance principle for all personnel."},
    {"id": "C32", "type": "Preventive", "risks": ["R15", "R25"],                          "desc": "Confidentiality obligation for all personnel accessing information in the process."},
    {"id": "C33", "type": "Preventive", "risks": ["R05"],                                 "desc": "Interpretation doubts on procedure applicability referred to Segreteria Tecnica del Comitato."},
]

GAPS = [
    {"id": "G01", "risk_ids": ["R16"], "title": "No GDPR / Data Protection in Working Group",             "desc": "No DP function listed as mandatory WG member for DD phases involving personal data transfer.", "rec": "Add funzione/responsabile Data Protection as mandatory WG member for all DD phases involving personal data."},
    {"id": "G02", "risk_ids": ["R15"], "title": "No Market Abuse concrete controls for listed targets",    "desc": "Document references MAR regulation but describes no concrete control (inside information register, compliance officer notification).", "rec": "Mandate funzione compliance to activate inside information register and MAR controls when a listed-company target is identified."},
    {"id": "G03", "risk_ids": ["R21"], "title": "No pre-closing funding confirmation step",               "desc": "funzione finanza addresses funding risks during DD but no confirmed funding commitment is mandated before signing.", "rec": "Include mandatory funding confirmation sign-off by funzione finanza as prerequisite for Gate 2 nulla osta or as condition precedent to signing."},
    {"id": "G04", "risk_ids": ["R08"], "title": "Integration/separation plan is entirely discretionary",  "desc": "For acquisitions above a materiality threshold, absence of a day-one readiness plan is a material operational risk.", "rec": "Make integration/separation working group mandatory for acquisitions above a defined value threshold, with day-one readiness plan as closing condition."},
    {"id": "G05", "risk_ids": ["R26"], "title": "No mandatory conflict-of-interest declaration",          "desc": "CoI avoidance stated as general principle but no procedural control (mandatory declaration, independent review) described.", "rec": "Introduce mandatory CoI declaration for all Clean Team and WG members, reviewed by funzione compliance before Gate 1."},
    {"id": "G06", "risk_ids": ["R22"], "title": "Post-execution monitoring lacks KPIs and thresholds",    "desc": "Section 6.2 does not define monitoring frequency, KPIs, materiality thresholds or corrective action protocol.", "rec": "Define minimum KPIs, reporting frequency (at least annually for 3 years post-closing), and escalation thresholds."},
    {"id": "G07", "risk_ids": ["R18"], "title": "Related Parties screening only at Gate 2 (too late)",    "desc": "A conflict discovered late may be difficult to unwind without reputational or financial damage.", "rec": "Introduce preliminary Related Parties screening at Origination or Gate 1."},
    {"id": "G08", "risk_ids": ["R12"], "title": "No mandatory antitrust clearance before Binding Offer",  "desc": "Antitrust assessment feeds Gate 2 dossier but no confirmed antitrust filing strategy required before Binding Offer.", "rec": "Add mandatory step requiring funzione affari regolatori to confirm antitrust filing strategy as condition precedent to Binding Offer."},
]

REGULATORY = [
    {
        "group": "EU Regulations",
        "items": [
            {"ref": "TFEU Art. 101 / L. 287/1990",   "scope": "Antitrust — anticompetitive agreements (EU & Italian law)",              "risks": ["R11"]},
            {"ref": "EU Merger Regulation 139/2004",  "scope": "EU merger control notification thresholds and clearance procedure",       "risks": ["R12"]},
            {"ref": "Reg. UE 596/2014 (MAR)",         "scope": "Market Abuse — inside information and market manipulation",              "risks": ["R15", "R25"]},
            {"ref": "Reg. UE 2016/679 (GDPR)",        "scope": "Data processing, processors, international transfers",                   "risks": ["R16"]},
            {"ref": "TFEU Art. 107-109",               "scope": "EU State Aid rules — compatibility assessment and notification",         "risks": ["R13"]},
            {"ref": "Reg. UE 2022/2560",               "scope": "Foreign Subsidies Regulation — distortive foreign subsidies in M&A",    "risks": ["R12"]},
            {"ref": "Reg. UE 2022/2554 (DORA)",       "scope": "Digital operational resilience — financial sector",                     "risks": ["R27"]},
        ],
    },
    {
        "group": "Italian Laws",
        "items": [
            {"ref": "D.Lgs. 231/2001",                "scope": "Corporate criminal liability — predicate offences (corruption, fraud)",  "risks": ["R14", "R24", "R26"]},
            {"ref": "D.Lgs. 58/1998 (TUF)",           "scope": "Italian Consolidated Finance Act — market abuse for listed companies",   "risks": ["R15"]},
            {"ref": "D.Lgs. 36/2023",                 "scope": "Italian Public Procurement Code — advisor selection rules",              "risks": ["R23"]},
            {"ref": "D.Lgs. 231/2007 (AML)",          "scope": "Anti-money laundering — if applicable",                                 "risks": ["R24"]},
            {"ref": "Codice Civile Art. 2391",         "scope": "Conflicts of interest in corporate governance",                         "risks": ["R18", "R26"]},
        ],
    },
    {
        "group": "FS Group Internal Policies",
        "items": [
            {"ref": "Codice Etico Gruppo FS",          "scope": "Group Code of Ethics — behavioural principles for all personnel",       "risks": ["R11", "R14", "R15", "R25", "R26"]},
            {"ref": "Policy Anti-Corruption FS",       "scope": "Group Anti-Corruption Policy and Management Model",                     "risks": ["R14", "R24", "R26"]},
            {"ref": "Policy Parti Correlate FS",       "scope": "Related Party Transactions Policy",                                     "risks": ["R18", "R26"]},
            {"ref": "Framework Data Protection FS",    "scope": "Group Data Protection Framework implementing GDPR",                     "risks": ["R16", "R27"]},
            {"ref": "Framework Classificaz. Info FS",  "scope": "Group Information Classification & Protection Framework",               "risks": ["R25"]},
            {"ref": "Sanction Policy FS",              "scope": "Group Sanction Policy — EU/UN/OFAC sanctions screening",               "risks": ["R17"]},
            {"ref": "Modello di Governance FS",        "scope": "Decision-making authority and approval levels",                         "risks": ["R18", "R20"]},
        ],
    },
]

# ── Lookup helpers ──────────────────────────────────────────────────────────
RISK_BY_ID    = {r["id"]: r for r in RISKS}
GAP_RISKS     = {rid for g in GAPS for rid in g["risk_ids"]}

CAT_COLOR = {
    "Operational":  "#3B82F6",
    "Regulatory":   "#EF4444",
    "Financial":    "#F59E0B",
    "Reputational": "#8B5CF6",
}
CAT_BG = {
    "Operational":  "#EFF6FF",
    "Regulatory":   "#FEF2F2",
    "Financial":    "#FFFBEB",
    "Reputational": "#F5F3FF",
}
TYPE_COLOR = {
    "Preventive": "#059669",
    "Detective":  "#D97706",
    "Corrective": "#DC2626",
}