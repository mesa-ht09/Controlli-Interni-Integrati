# PROCOMP GRC — Internal Controls Module
## Technical Specification v1.0

---

## 1. Project Overview

**Application Name:** PROCOMP — Internal Controls Management Module  
**Client:** Banca Mediolanum SPA  
**Vendor:** MESA S.r.l.  
**Document Version:** 1.0  
**Date:** October 2025  

### 1.1 Purpose

Develop a web-based GRC (Governance, Risk & Compliance) platform for managing internal controls aligned with regulatory frameworks: L.262, L.272, CSRD, and EU Taxonomy. The system supports the full lifecycle of internal control activities — from setup through campaign execution, validation, gap management, and reporting.

### 1.2 Scope

- Internal Controls module (primary scope)
- Risk & Control Matrix (RCA) management
- Campaign management (quarterly/periodic)
- Control reporting and validation workflow
- Gap and remediation plan management
- Alert and notification system
- PowerBI-embedded reporting
- REST API for data export

---

## 2. Technology Stack

### 2.1 Backend

| Component | Technology |
|-----------|-----------|
| Runtime | .NET 8 (C#) |
| Architecture | Three-Tier (Presentation / Business Logic / Data Access) |
| API Style | REST (Controller + DTO pattern) |
| ORM | Entity Framework 6 (EF6) |
| Database | Microsoft SQL Server 2019+ |
| Background jobs | Windows Service / .NET Worker Service |
| Cloud | Microsoft Azure |
| Auth | Azure Active Directory (AAD/SSO) + Application login |
| Storage | Azure Blob Storage |
| Search | Azure AI Search |
| AI | Azure OpenAI |
| Reporting | Power BI Embedded |

### 2.2 Frontend

| Component | Technology |
|-----------|-----------|
| Framework | Angular 17+ |
| Language | TypeScript |
| Styling | CSS / SCSS |
| UI Components | Angular Material or custom |
| Charts | Power BI Embedded SDK |

### 2.3 Infrastructure

- SaaS deployment on Microsoft Azure (EU region, GDPR compliant)
- Multi-tenant, multi-company architecture
- 98.8% annual uptime SLA
- Azure AD for authentication (SSO)

---

## 3. Domain Model

### 3.1 Core Entities

```
LegalEntity (Company/Business Unit)
  └── Process
        └── SubProcess
              └── Activity
                    └── Objective
                          ├── Risk (with inherent risk score)
                          │     └── Control
                          └── Control (direct)

Control
  ├── ControlOccurrence (per frequency period)
  ├── ControlValidation (TOD / TOE)
  ├── Gap/Deficiency
  │     └── RemediationAction
  └── ControlOwner (User)

RCA Matrix (Risk Control Association)
  ├── Regulatory Scope: [L262 | L272 | CSRD | Taxonomy]
  ├── RiskElement (Rischio, ElementoAnag, Ambito)
  └── Control

Campaign
  ├── CampaignPeriod (quarterly/semester/annual)
  ├── CampaignTree (auto-generated from RCA)
  ├── ControlInstance[]
  └── ValidationStatus

User Roles
  ├── UACEF (compliance admin)
  ├── ControlOwner
  └── ControlAnnex (annex owner)
```

### 3.2 Regulatory Scope Structure

Each regulatory framework has its own hierarchy:

**L.262:**
```
LegalEntity → Process → Procedure (Rischio, ElementoAnag, Ambito) → Control
```

**L.272:**
```
LegalEntity → Process → Procedure (Rischio, ElementoAnag, Ambito) → Control
```

**CSRD:**
```
LegalEntity → Process → Procedure (Rischio, ElementoAnag, Ambito) → Control
(CSRD: uses DP - Disclosure Points)
```

**EU Taxonomy:**
```
LegalEntity → Process → Procedure (Rischio, ElementoAnag, Ambito) → Control
```

### 3.3 Control Frequencies

- Daily (Giornaliero)
- Weekly (Settimanale)
- Decade (Decadale)
- Monthly (Mensile)
- Quarterly (Trimestrale)
- Semi-annual (Semestrale)
- Annual (Annuale)

### 3.4 Control Evaluation Values

**Efficacy assessment (Valutazione di Efficacia):**
- Efficace (Effective)
- Parzialmente efficace (Partially effective)
- Parzialmente inefficace (Partially ineffective)
- Non efficace (Ineffective)
- In corso (In progress)
- Non applicabile (Not applicable)

**Final assessment (Valutazione Finale):** Free text

---

## 4. Functional Requirements

### 4.1 Setup Module

#### 4.1.1 Registry Management (Anagrafiche)

**Master Data Entities to manage:**
- LegalEntity (Legal companies in the group)
- Process
- SubProcess
- Activity
- Objective
- Risk (with weight and significance score)
- Control (with frequency, type, description)
- Procedure
- Users and Roles

**RCA Matrix Setup:**
- Define associations between entities per regulatory scope (L262, L272, CSRD, Taxonomy)
- Each registry entity must be taggable/associable to one or more regulatory scopes
- The RCA matrix must support the hierarchy: LegalEntity → Process → Procedure → Control

#### 4.1.2 Campaign Creation (Creazione Campagna)

When a campaign is created:
1. System validates enabled controls in the RCA matrix for the campaign's start quarter
2. System traverses the hierarchy as defined in the RCA matrix
3. For each control found (traversing: Control → Procedure → Process → LegalEntity), the campaign tree is automatically built for the competency quarter

**Campaign form fields:**
- Nome Campagna (Campaign Name)
- Selezione Matrice (Matrix selection: L262/L272/CSRD/Taxonomy)
- Società (Company/LegalEntity)
- Data Inizio (Start Date)
- Data Fine (End Date)
- Data Competenza (Competency Date)

### 4.2 Control Reporting (Rendicontazione Controlli)

For each control occurrence (based on the collection frequency defined in the registry):

**Control Owner responsibilities per occurrence:**
- Esito (Outcome): OK / KO
- Data Competenza (Competency date)
- Evidenza del controllo (Control evidence — file attachment)
- Note (Notes)

**UI Pattern:**
- Task per control with task grid showing all occurrences
- Checkbox-based bulk actions on multiple occurrences
- Individual occurrence form/mask with full details

**Control Mask fields:**
- Codice progressivo controllo (Control sequential code)
- Codice Controllo (Control code)
- Nome Controllo (Control name)
- Modalità di funzionamento e utilizzo (Operating mode description)
- Descrizione Controllo (Control description — editable by admin)
- [+ Fields from Mediolanum Word template model]
- Esito controllo: OK / KO (radio button)
- Data competenza (calendar picker)
- Evidenza del controllo (file upload — drag & drop / browse)
- Note utente (free text)
- Evidenza del controllo nota da Amministrazione (admin note)

### 4.3 Control Validation (Validazione Controlli)

**UACEF User can:**
1. Take charge (Prendere in carico) of a control at any time regardless of reporting state
2. On take-charge: fill a note/html field with the annotation
3. Taking charge does NOT block Control Owner from continuing reporting
4. Validate individual occurrences by:
   - Selecting "flag valida" on the occurrence
   - Adding validation notes from the occurrence grid (bulk or individual)
5. Once all occurrences are validated → control unlocks "gestione validation" state change:
   - Two additional fields appear:
     - Valutazione di efficacia (dropdown: Efficace / Parzialmente efficace / Parz. inefficace / Non efficace / In corso / Non applicabile)
     - Valutazione Finale (free text)
6. Completing these fields enables final validation → control is CLOSED

**State flow:**
```
OPEN → IN PROGRESS (take charge) → VALIDATING (occurrences validated) → CLOSED (final validation)
```

**Occurrence Grid (UACEF view):**
| Occorrenza | Stato | Allegati forniti | Alert Deadline |
|------------|-------|-----------------|----------------|
| 2025-01 | Esito fornito | Sì | No |
| 2025-02 | Esito fornito | No | No |
| 2025-03 | Esito non fornito | No | Sì |

Actions per row: "Richiedi allegato" | "Valida"

**Validation focus (Processo standard - focus validazione):**
- State change from "Prendere in carico" is non-blocking (useful for dashboard navigation "Navigazione controlli per sessioni aperte")
- When "Riapri" is selected: only UACEF fields are editable
- Per each validated occurrence: section rows pass to read-only and cannot be modified by Control Owner
- Once the last occurrence is validated: state change triggers UACEF to complete remaining two fields and close the control

### 4.4 Gap / Deficiency Management (Gestione Carenze)

**Trigger:** After UACEF validates a control, they can open a gap on that control

**Gap lifecycle:**
```
Controllo Validato 
→ Apertura Carenza (if TOE field = "In corso" → gap is opened)
→ Creazione Azioni di Mitigazione (assigned to mitigant owners)
→ Completamento Attività (by mitigant owner + Control Owner)
→ Chiusura Carenza
```

**Gap creation:**
- Once configured, feeds the existing gaps list in the Setup area
- One or more mitigation actions (azioni on-troll) can be created per gap
- Each action is associated to a "referente mitigant"
- The referente receives an email notification for activity assignment
- They fill in the requested information
- When all mitigation actions are completed → gap is considered resolved
- UACEF receives notification when gap is resolved

### 4.5 Alert System

**Alert rules:**
- For daily / weekly / decade / monthly controls: alert sent by day 10 of the following month
- For quarterly / semi-annual / annual controls: alert sent by day 10 of the month following end of period

**Alert recipients:**
- Control Owner
- Annex Owner

**Alert table:**
- A dedicated table is populated at campaign creation per session
- Used as verification source for the alert system

**Reporting alerts also:**
- Manual alert (on-demand by UACEF)
- Scheduled alerts (automatic per frequency rules above)

### 4.6 Reporting Module

#### 4.6.1 Report Types

1. **Storico per verifica controlli e validazioni (Historical validation report)**
   - Navigate closed sessions to review controls that were evaluated
   - Shows: control characteristics, existing reports, check evidence (downloadable)
   - For the "originating" catalog control: if description changed, the historical navigation shows the description in force during the session validity period

2. **Navigazione controlli per sessioni aperte (Open session controls navigation)**

3. **Dashboard per Export controlli con selezione sezioni (Control export dashboard)**
   - Select sections to export

#### 4.6.2 Technical Architecture for Reporting

- Static/materialized "fact table" that feeds all three reports
- Power BI Embedded integration for interactive dashboards
- API layer exposed for third-party system interrogation (data traceability)
- API specs to be detailed in final design phase

### 4.7 Campaign Monitoring Dashboard

**Campaign Tree view (Albero Campagna):**
- Hierarchical tree structure: LegalEntity → BU → Function → Control
- Report Campaign Monitoring panel showing:
  - Control Area filter
  - Control Reference filter
  - Control Owner filter
  - Control Status by Area (chart)
  - Control Status Progress (donut chart with count)
  - Detail table: Control Code | Control Name | Control Level | File Name | Control Status | Control Owner | Control Referent

**Dashboard adaptations for Mediolanum:**
- Adapt level structure to current (existing) hierarchy
- Reports adapted to required field selections
- Where alerts exist: send notification to Control Owner managing monitoring reports (manual + scheduled)

---

## 5. Non-Functional Requirements

### 5.1 Security

| Requirement | Value |
|-------------|-------|
| Authentication | SSO via Azure AD + Application login fallback |
| Password policy | Min 8 chars, uppercase, lowercase, digit, special char |
| Password history | Last 6 passwords cannot be reused |
| Max failed attempts | 5 consecutive → auto-lock |
| Lock duration | Min 30 minutes or until admin unlock |
| Session timeout | 12 hours absolute; 15 min inactivity |
| Session recovery | No recovery on re-login after timeout |
| Transport security | HTTPS only; Web Application Firewall |
| WAF protection | SQL injection, XSS, Directory Traversal, File Inclusion |
| File upload | Extension whitelist; max file size configurable |
| Audit trail | All logins, logouts, failed attempts, config changes, password changes |
| Audit fields | Timestamp, event, userid, source IP, outcome, details |

### 5.2 Performance & Availability

| Requirement | Value |
|-------------|-------|
| Availability SLA | 98.8% annual |
| Planned downtime | Max 80h/year |
| Support hours | Weekdays 09:00–18:00 CET |
| Critical SLA (blocking) | Response within 1 working hour |
| Medium SLA | Response within 4 working hours |
| Low SLA | Response within 12 working hours |
| Very low SLA | Response within 40 working hours |

### 5.3 Scalability

- Multi-tenant SaaS architecture
- Up to 170 named users (Mediolanum instance)
- Multi-company (multisocietaria) organizational structure
- Horizontal scaling via Azure App Service

### 5.4 Compliance

- GDPR 2016/679 (EU cloud, data residency)
- Regulatory alignment: L.262, L.272, CSRD, EU Taxonomy
- All user actions fully traceable
- Access to audit logs restricted to admin users

---

## 6. Data Architecture

### 6.1 Database Schema (Conceptual)

```sql
-- Master Data
LegalEntities (Id, Name, Code, IsActive, CreatedAt, UpdatedAt)
Processes (Id, LegalEntityId, Name, Code, Description, IsActive)
SubProcesses (Id, ProcessId, Name, Code, IsActive)
Activities (Id, SubProcessId, Name, Code, IsActive)
Objectives (Id, ActivityId, Name, Code, IsActive)
Risks (Id, Name, Code, Weight, Significance, InherentRisk, IsActive)
Controls (Id, Name, Code, Description, Frequency, Type, IsActive, CreatedAt)
Users (Id, Username, Email, Role, IsActive, LegalEntityId)

-- RCA Matrix
RcaMatrix (Id, Scope[L262|L272|CSRD|Taxonomy], LegalEntityId, ProcessId, ProcedureId, RiskId, ControlId, IsEnabled)

-- Campaign Management
Campaigns (Id, Name, MatrixScope, CompanyId, StartDate, EndDate, CompetencyDate, Status, CreatedBy)
CampaignControls (Id, CampaignId, ControlId, ControlOwnerId, AnnexOwnerId, Status)
ControlOccurrences (Id, CampaignControlId, PeriodLabel, Outcome[OK|KO|NULL], CompetencyDate, EvidenceFileId, Notes, SubmittedAt)
EvidenceFiles (Id, FileName, BlobPath, ContentType, SizeBytes, UploadedBy, UploadedAt)

-- Validation
ControlValidations (Id, CampaignControlId, TakenChargeAt, TakenChargeBy, TakenChargeNote, FinalValidatedAt, FinalValidatedBy, EfficacyRating, FinalRating)
OccurrenceValidations (Id, OccurrenceId, ValidatedAt, ValidatedBy, ValidationNote, IsValid)

-- Gaps
Gaps (Id, CampaignControlId, OpenedAt, OpenedBy, Description, Status[Open|InProgress|Closed])
MitigationActions (Id, GapId, Title, Description, AssignedTo, DueDate, CompletedAt, Status)

-- Alerts
AlertConfigs (Id, CampaignId, ControlId, Frequency, AlertThresholdDay, IsActive)
AlertLog (Id, AlertConfigId, SentAt, Recipients, Type[Manual|Scheduled])

-- Audit
AuditLog (Id, Timestamp, UserId, EventType, SourceIp, Outcome, Details)
```

### 6.2 Blob Storage Structure

```
/campaigns/{campaignId}/controls/{controlId}/occurrences/{occurrenceId}/evidence/{filename}
/campaigns/{campaignId}/gaps/{gapId}/attachments/{filename}
```

---

## 7. API Design

### 7.1 REST API Endpoints

```
# Authentication
POST   /api/auth/login
POST   /api/auth/logout
GET    /api/auth/me

# Setup - Master Data
GET    /api/legal-entities
POST   /api/legal-entities
PUT    /api/legal-entities/{id}

GET    /api/processes
POST   /api/processes
PUT    /api/processes/{id}

GET    /api/controls
POST   /api/controls
PUT    /api/controls/{id}

GET    /api/rca-matrix
POST   /api/rca-matrix/associations
DELETE /api/rca-matrix/associations/{id}

# Campaigns
GET    /api/campaigns
POST   /api/campaigns
GET    /api/campaigns/{id}
GET    /api/campaigns/{id}/tree          # Campaign tree structure
GET    /api/campaigns/{id}/monitoring    # Dashboard data

# Campaign Controls
GET    /api/campaigns/{id}/controls
GET    /api/campaigns/{id}/controls/{controlId}
PUT    /api/campaigns/{id}/controls/{controlId}/take-charge
POST   /api/campaigns/{id}/controls/{controlId}/validate-final

# Occurrences
GET    /api/campaigns/{id}/controls/{controlId}/occurrences
PUT    /api/campaigns/{id}/controls/{controlId}/occurrences/{occId}
POST   /api/campaigns/{id}/controls/{controlId}/occurrences/{occId}/validate
POST   /api/campaigns/{id}/controls/{controlId}/occurrences/{occId}/request-evidence

# Evidence Upload
POST   /api/evidence/upload              # multipart/form-data
GET    /api/evidence/{id}/download

# Gaps
GET    /api/campaigns/{id}/controls/{controlId}/gaps
POST   /api/campaigns/{id}/controls/{controlId}/gaps
GET    /api/gaps/{id}
POST   /api/gaps/{id}/mitigation-actions
PUT    /api/gaps/{id}/mitigation-actions/{actionId}
POST   /api/gaps/{id}/mitigation-actions/{actionId}/complete

# Alerts
GET    /api/alerts/pending
POST   /api/alerts/{id}/send-manual

# Reporting
GET    /api/reports/campaigns/{id}/export          # Control export
GET    /api/reports/campaigns/{id}/history         # Historical validation
GET    /api/reports/fact-table                     # Raw fact table for BI

# Admin
GET    /api/admin/users
POST   /api/admin/users
PUT    /api/admin/users/{id}
GET    /api/admin/audit-log
```

### 7.2 External Export API

A dedicated API layer is exposed for third-party interrogation of the data traceability audit trail. Authentication via API Key. Spec to be defined in final design phase.

---

## 8. User Interface Requirements

### 8.1 Navigation Structure (Sidebar)

```
Home
├── Monitoraggio Campagne
│   ├── Report Campagne aperte
│   ├── Report Campagne chiuse
│   ├── Report Carenze
│   └── Report Unità Organizzative
├── Archivio
├── Gestione Campagna
│   └── [Campaign management]
├── RCA
├── Legal Entity
├── Processo
├── Procedura
├── Rischio
├── Controllo
└── Oggetti di Controllo
    ├── Oggetti di controllo 262
    ├── Oggetti di controllo 272
    ├── Oggetti di controllo CSRD
    └── Oggetti di controllo Tassonomia
```

### 8.2 Dashboard - Campaign Monitoring

**Top section:**
- Control Area (filter dropdown)
- Control Reference (filter dropdown)
- Control Owner (filter dropdown)

**Charts:**
- "Control Status by Area" — grouped bar chart
- "Control Status Progress" — donut chart with total count in center

**Detail table columns:**
- Control Code
- Control Name
- Control Level
- File Name
- Control Status (badge: Completo / Validazione Step Controllo / In corso / Incompleto)
- Control Owner (user)
- Control Referent (user)

### 8.3 Key UI Patterns

1. **Campaign Tree:** Collapsible tree with status indicators per node
2. **Control Grid (Taskgrid):** Sortable/filterable table with bulk checkbox actions
3. **Occurrence Grid:** Per-control grid with inline validation and evidence status
4. **Control Mask:** Full-page form for control reporting/validation
5. **Gap Management:** Card-based gap list with timeline for mitigation actions
6. **Notification badges:** Real-time unread counts in navigation

---

## 9. Workflow Definitions

### 9.1 Standard Campaign Workflow

```
[UACEF]
1. Setup → Enable/Disable controls in RCA matrix → Save
2. Campaign Setup → Create campaign (selects matrix, company, dates) → Save
   → System auto-builds campaign tree from enabled RCA entries
3. Campaign Launch → System sends notification to Control Owners and Annex Owners

[Control Owner]
4. Per each occurrence (based on control frequency):
   - Open occurrence form
   - Enter: Esito (OK/KO), Data Competenza, Evidence file, Notes
   - Save

[UACEF]
5. Take charge of control (optional, non-blocking)
6. Review occurrences → validate each occurrence (flag + note)
7. Once all occurrences validated → proceed to final control validation
8. Enter: Valutazione di Efficacia + Valutazione Finale → Validate → Control CLOSED

[UACEF — if issues found]
9. Open gap on validated control (if TOE = "In corso")
10. Create mitigation actions → assign to mitigant referents

[Mitigant Referent + Control Owner]
11. Receive email notification
12. Complete assigned mitigation actions

[UACEF]
13. Receive notification → close gap
```

### 9.2 Gap Management Workflow

```
Validated Control
  → UACEF opens gap
  → Creates 1..N mitigation actions (each: title, description, assignee, due date)
  → System sends email to each assigned referent
  → Referents complete actions → mark complete
  → Control Owner confirms completions
  → All actions complete → UACEF closes gap → email to UACEF
```

### 9.3 Alert Workflow

```
Campaign created
  → Alert config table populated per control/frequency
  
Background job (daily):
  → Check: Is today the alert threshold day?
  → For each pending occurrence that missed deadline:
    → Send email to ControlOwner + AnnexOwner
    → Log in AlertLog
    
Manual alert (UACEF):
  → Select control → Send alert now → Log in AlertLog
```

---

## 10. Project Implementation Phases

### Phase 1: Kick-off, Setup & Analysis (5 weeks)
- Platform installation and base PROCOMP configuration
- Process definition and Segregation of Duty structure
- Organizational structure and navigation logic definition
- **Deliverable:** Standard PROCOMP module installed + Configuration specification document

### Phase 2: Configuration & Validation (4 weeks)
- Organizational structure configuration
- Segregation of Duty parameterization
- Key user training
- Application validation support
- **Deliverable:** Validated release

### Phase 3: Fine Tuning & GO-LIVE (3 weeks)
- Fine tuning
- UAT support
- Production deployment (GO-LIVE)
- **Deliverable:** Live platform + Reporting

---

## 11. Integration Requirements

### 11.1 Azure Active Directory (SSO)
- Integration with Mediolanum's AAD tenant
- User provisioning via AAD sync
- Username-only registration in PROCOMP (password managed by AAD)
- SSO redirect to AAD login page

### 11.2 Email Notifications
- SMTP / Azure SendGrid integration
- Notification types:
  - Campaign launch (to Control Owners and Annex Owners)
  - Alert for missing occurrences
  - Gap mitigation action assignment
  - Gap closure notification

### 11.3 Power BI Embedded
- Dashboard embedding for campaign monitoring
- Interactive filtering
- Export to Excel/PDF

### 11.4 Export API
- REST API for third-party system integration
- Expose audit trail / fact table data
- Secured via API Key
- Rate-limited

---

## 12. Assumptions & Exclusions

### Assumptions
- SaaS delivery via Azure Cloud (no on-premises installation)
- SSO authentication via AAD synchronization
- Multi-company organizational structure
- Platform in Italian language
- Standard notifications (email)
- Gap & Remediation Plan transversal process activated

### Exclusions
- Interventions on feeding systems or other systems
- Server/client local configuration and management
- Infrastructure/firewall configuration for network publication
- Assistance for third-party software modifications
- Environmental problem support
- System translations beyond Italian and English
- Controls on data collection masks (form controls)
- Azure Active Directory interfacing (client responsibility)
