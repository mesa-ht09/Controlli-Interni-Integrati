# CLAUDE CODE — DEVELOPMENT PROMPT
## PROCOMP GRC: Internal Controls Management Module
### Banca Mediolanum SPA

---

## MISSION

You are building **PROCOMP**, a web-based B2B SaaS application for **Governance, Risk & Compliance (GRC)** internal controls management. The client is **Banca Mediolanum SPA**. The full technical specification is in `TECHNICAL_SPEC.md`. Read it in full before writing any code.

This is an enterprise-grade, multi-tenant application deployed on **Microsoft Azure** as SaaS, used by compliance officers, control owners, and auditors to manage internal control campaigns aligned with **L.262, L.272, CSRD, and EU Taxonomy** regulatory frameworks.

---

## ARCHITECTURE OVERVIEW

Build a three-tier web application:

```
Frontend (Angular 17+, TypeScript)
    ↕ REST API (JSON)
Backend (.NET 8, C#, REST Controllers + Service Layer)
    ↕ Entity Framework 6
Database (SQL Server)
    + Azure Blob Storage (file evidence)
    + Azure Service Bus / Background Worker (alerts)
    + Power BI Embedded (dashboards)
```

---

## STEP-BY-STEP IMPLEMENTATION PLAN

Follow these steps **in order**. Do not skip phases. Commit working code at the end of each step.

---

### STEP 1 — Project Scaffolding

**Backend:**
```bash
dotnet new webapi -n Procomp.Api --framework net8.0
dotnet new classlib -n Procomp.Core
dotnet new classlib -n Procomp.Infrastructure
dotnet new classlib -n Procomp.Application
dotnet new sln -n Procomp
dotnet sln add Procomp.Api Procomp.Core Procomp.Infrastructure Procomp.Application
```

**Frontend:**
```bash
ng new procomp-frontend --routing --style=scss --strict
```

**Solution structure:**
```
/src
  /Procomp.Core          ← Domain entities, interfaces, enums
  /Procomp.Application   ← DTOs, services, use cases, validators
  /Procomp.Infrastructure ← EF DbContext, repositories, Azure integrations
  /Procomp.Api           ← Controllers, middleware, auth, startup
/frontend
  /procomp-frontend      ← Angular app
/database
  /migrations            ← SQL migration scripts
  /seed                  ← Seed data scripts
```

**NuGet packages to add:**
```xml
<!-- Procomp.Infrastructure -->
<PackageReference Include="Microsoft.EntityFrameworkCore.SqlServer" Version="8.*" />
<PackageReference Include="Microsoft.EntityFrameworkCore.Tools" Version="8.*" />
<PackageReference Include="Azure.Storage.Blobs" Version="12.*" />
<PackageReference Include="Azure.Identity" Version="1.*" />
<PackageReference Include="Microsoft.Identity.Web" Version="3.*" />

<!-- Procomp.Api -->
<PackageReference Include="Microsoft.AspNetCore.Authentication.JwtBearer" Version="8.*" />
<PackageReference Include="Swashbuckle.AspNetCore" Version="6.*" />
<PackageReference Include="Serilog.AspNetCore" Version="8.*" />
<PackageReference Include="FluentValidation.AspNetCore" Version="11.*" />
<PackageReference Include="AutoMapper.Extensions.Microsoft.DependencyInjection" Version="12.*" />
```

**NPM packages to add (frontend):**
```bash
ng add @angular/material
npm install @microsoft/mgt-angular @azure/msal-angular @azure/msal-browser
npm install powerbi-client powerbi-client-angular
npm install @ngrx/store @ngrx/effects @ngrx/entity
```

---

### STEP 2 — Domain Layer (Procomp.Core)

Create all domain entities with proper relationships. Use clean domain model principles.

**Key entities to implement:**

```csharp
// Enums
public enum RegulatoryScope { L262, L272, CSRD, Taxonomy }
public enum ControlFrequency { Daily, Weekly, Decade, Monthly, Quarterly, SemiAnnual, Annual }
public enum ControlStatus { Open, InProgress, Validating, Closed }
public enum OccurrenceOutcome { OK, KO, NotProvided }
public enum EfficacyRating { Effective, PartiallyEffective, PartiallyIneffective, Ineffective, InProgress, NotApplicable }
public enum GapStatus { Open, InProgress, Closed }
public enum UserRole { UACEF, ControlOwner, ControlAnnex, Admin }
public enum CampaignStatus { Draft, Active, Closed }

// Core entities
LegalEntity, Process, SubProcess, Activity, Objective
Risk, Control, User
RcaMatrixEntry (association entity for the RCA matrix)
Campaign, CampaignControl, ControlOccurrence
EvidenceFile
ControlValidation, OccurrenceValidation
Gap, MitigationAction
AlertConfig, AlertLog
AuditLog
```

**Key business rules to encode in the domain:**
- A `CampaignControl` can only move to `Validating` when all its `ControlOccurrence` records have `OccurrenceValidation` entries
- A `Gap` can only be opened on a `CampaignControl` with status `Validating` or `Closed`
- Alert threshold day: for daily/weekly/decade/monthly → day 10 of next month; for quarterly/semi-annual/annual → day 10 of month after period end

---

### STEP 3 — Database Layer (Procomp.Infrastructure)

**DbContext:** `ProcompDbContext : DbContext`

Configure all entity mappings using Fluent API (not data annotations). Use EF6 conventions where possible.

**Key configurations:**
- All foreign keys with proper cascade/restrict behavior
- Soft delete pattern (`IsDeleted`, `DeletedAt`) on master data entities
- Row versioning (`RowVersion`) on Campaign and CampaignControl for optimistic concurrency
- Composite unique indexes on RcaMatrixEntry (Scope + LegalEntityId + ControlId)
- Audit fields on all entities: `CreatedAt`, `CreatedBy`, `UpdatedAt`, `UpdatedBy`

**Repository pattern:**
```csharp
public interface IRepository<T> where T : BaseEntity
{
    Task<T?> GetByIdAsync(int id, CancellationToken ct = default);
    Task<IEnumerable<T>> GetAllAsync(CancellationToken ct = default);
    Task AddAsync(T entity, CancellationToken ct = default);
    void Update(T entity);
    void Delete(T entity);
    Task<int> SaveChangesAsync(CancellationToken ct = default);
}
```

Create concrete repositories for each aggregate root.

**Migrations:**
Generate and apply migrations:
```bash
dotnet ef migrations add InitialCreate --project Procomp.Infrastructure --startup-project Procomp.Api
dotnet ef database update --project Procomp.Infrastructure --startup-project Procomp.Api
```

**Seed data:**
Create a `DataSeeder` class that populates:
- 3 sample LegalEntities (for Mediolanum group)
- Sample processes per regulatory scope
- Sample controls with different frequencies
- 3 default users (UACEF role, ControlOwner role, Admin role)
- One sample campaign in Active status

---

### STEP 4 — Application Layer (Procomp.Application)

Implement the business logic using the CQRS pattern with MediatR (or simple service classes).

**Services to implement:**

```csharp
ICampaignService
  - CreateCampaignAsync(CreateCampaignDto dto) // builds campaign tree from RCA matrix
  - GetCampaignTreeAsync(int campaignId)
  - GetCampaignMonitoringAsync(int campaignId, MonitoringFilterDto filters)

IControlReportingService
  - GetCampaignControlsAsync(int campaignId, int userId, UserRole role)
  - GetOccurrencesAsync(int campaignControlId)
  - SubmitOccurrenceAsync(int occurrenceId, SubmitOccurrenceDto dto)
  - UploadEvidenceAsync(int occurrenceId, Stream file, string fileName, string contentType)

IValidationService
  - TakeChargeAsync(int campaignControlId, int userId, string note)
  - ValidateOccurrenceAsync(int occurrenceId, int userId, ValidateOccurrenceDto dto)
  - RequestEvidenceAsync(int occurrenceId, int requestedBy)
  - FinalizeControlValidationAsync(int campaignControlId, FinalValidationDto dto)

IGapService
  - OpenGapAsync(int campaignControlId, OpenGapDto dto)
  - AddMitigationActionAsync(int gapId, MitigationActionDto dto)
  - CompleteMitigationActionAsync(int actionId, int completedBy)
  - CloseGapAsync(int gapId, int closedBy)

IAlertService
  - ProcessScheduledAlertsAsync() // called by background worker
  - SendManualAlertAsync(int campaignControlId, int sentBy)
  - GetPendingAlertsAsync()

IReportingService
  - GetHistoricalReportAsync(int campaignId, ReportFilterDto filters)
  - GetOpenSessionReportAsync(int campaignId)
  - GetExportDataAsync(int campaignId, string[] sections)
  - GetFactTableAsync(FactTableQueryDto query)

ISetupService
  - GetRcaMatrixAsync(RegulatoryScope scope)
  - SaveRcaMatrixEntryAsync(RcaMatrixEntryDto dto)
  - EnableDisableControlAsync(int rcaEntryId, bool isEnabled)
```

**Key business logic — Campaign tree generation:**
```
When CreateCampaignAsync is called:
1. Query all RcaMatrixEntry where Scope=selectedScope, IsEnabled=true
2. For each enabled control, traverse: Control → Procedure → Process → LegalEntity
3. Build CampaignControl records for each control in scope
4. Calculate expected occurrences based on ControlFrequency and campaign date range
5. Create ControlOccurrence records for each expected period
6. Create AlertConfig records per control based on frequency rules
7. Trigger campaign launch notification emails
```

---

### STEP 5 — API Layer (Procomp.Api)

**Startup configuration:**

```csharp
// Program.cs
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddMicrosoftIdentityWebApi(builder.Configuration.GetSection("AzureAd"));

builder.Services.AddAuthorization(options => {
    options.AddPolicy("UACEF", p => p.RequireRole("UACEF"));
    options.AddPolicy("ControlOwner", p => p.RequireRole("ControlOwner", "UACEF"));
});

builder.Services.AddCors(options => {
    options.AddPolicy("FrontendPolicy", policy =>
        policy.WithOrigins(builder.Configuration["AllowedOrigins"]!)
              .AllowAnyMethod().AllowAnyHeader().AllowCredentials());
});
```

**Controllers to implement (one per domain area):**

```csharp
[ApiController] [Route("api/[controller]")]
AuthController         // POST /login, POST /logout, GET /me
LegalEntitiesController
ProcessesController
ControlsController
RcaMatrixController
CampaignsController    // includes /tree and /monitoring endpoints
CampaignControlsController
OccurrencesController
EvidenceController
GapsController
MitigationActionsController
AlertsController
ReportsController
UsersController (Admin)
AuditLogController (Admin)
```

**Middleware:**
- `AuditLoggingMiddleware` — intercepts all write operations and logs to AuditLog table
- `ExceptionHandlingMiddleware` — returns standardized `ProblemDetails` responses
- `RequestLoggingMiddleware` — Serilog request logging

**Response pattern:**
```csharp
public class ApiResponse<T>
{
    public bool Success { get; set; }
    public T? Data { get; set; }
    public string? Message { get; set; }
    public IEnumerable<string>? Errors { get; set; }
}
```

---

### STEP 6 — Background Services

**AlertBackgroundService** (IHostedService / BackgroundService):
```csharp
// Runs daily at 06:00 UTC
// 1. Query all active CampaignControls
// 2. For each, check if alert should be triggered today (per frequency rules)
// 3. Check if occurrence was not submitted
// 4. Send email to ControlOwner + AnnexOwner
// 5. Log to AlertLog
```

**Email service abstraction:**
```csharp
public interface IEmailService
{
    Task SendAsync(string to, string subject, string htmlBody);
    Task SendBulkAsync(IEnumerable<string> recipients, string subject, string htmlBody);
}

// Implementation: Azure Communication Services or SendGrid
```

**Email templates (HTML):**
- Campaign launch notification
- Missing occurrence alert
- Mitigation action assignment
- Gap closure notification
- Manual alert

---

### STEP 7 — Frontend (Angular)

**Module structure:**
```
/app
  /core
    /auth              ← MSAL authentication, guards, interceptors
    /models            ← TypeScript interfaces matching API DTOs
    /services          ← HTTP services per API area
    /store             ← NgRx state management
  /shared
    /components        ← Reusable UI components
    /pipes             ← Custom pipes
    /directives        ← Custom directives
  /features
    /dashboard         ← Home + Campaign monitoring dashboard
    /setup             ← Anagrafiche + RCA matrix management
    /campaigns         ← Campaign list, creation, tree view
    /controls          ← Control reporting (Control Owner view)
    /validation        ← Control validation (UACEF view)
    /gaps              ← Gap management
    /reports           ← Reporting module
    /admin             ← User management + audit log
```

**Key components to implement:**

```typescript
// Setup
RcaMatrixComponent          // Manage RCA associations per scope
SetupAnagraficheComponent   // Tabbed interface for all master data

// Campaign
CampaignListComponent
CampaignCreateComponent     // Form with matrix selection
CampaignTreeComponent       // Collapsible tree with status badges
CampaignMonitoringComponent // Dashboard with charts + detail table

// Controls (Control Owner)
ControlListComponent        // Taskgrid with occurrences
ControlMaskComponent        // Full-page occurrence form
OccurrenceGridComponent     // Grid with bulk actions

// Validation (UACEF)
ValidationQueueComponent    // List of controls to validate
ValidationDetailComponent   // Take charge + validate occurrences
FinalValidationComponent    // Efficacy rating + final validation

// Gaps
GapListComponent
GapDetailComponent
MitigationActionFormComponent

// Reports
HistoricalReportComponent
OpenSessionReportComponent
ExportDashboardComponent    // Power BI embedded

// Shared
StatusBadgeComponent        // Colored status badges
FileUploadComponent         // Drag & drop with progress
TreeNodeComponent           // Reusable collapsible tree node
DataGridComponent           // Sortable/filterable data table with bulk selection
NotificationBellComponent   // Real-time notification count
AlertBannerComponent        // Inline alert messages
```

**Authentication flow:**
```typescript
// app.module.ts — configure MSAL
MsalModule.forRoot(msalConfig, msalGuardConfig, msalInterceptorConfig)

// app-routing.module.ts — protect routes
{ path: 'dashboard', component: DashboardComponent, canActivate: [MsalGuard] }

// Fallback: Application login form for non-AAD users
```

**NgRx state slices:**
- `auth` — current user, roles, token
- `campaigns` — campaign list, active campaign, campaign tree
- `controls` — controls list, active control, occurrences
- `notifications` — alert count, notification list
- `ui` — loading states, sidebar state

---

### STEP 8 — Configuration Files

**`appsettings.json` (backend):**
```json
{
  "ConnectionStrings": {
    "DefaultConnection": "Server=...;Database=ProcompMediolanum;..."
  },
  "AzureAd": {
    "Instance": "https://login.microsoftonline.com/",
    "TenantId": "__TENANT_ID__",
    "ClientId": "__CLIENT_ID__",
    "Scopes": "api://procomp/.default"
  },
  "AzureStorage": {
    "ConnectionString": "__STORAGE_CONNECTION__",
    "ContainerName": "procomp-evidence"
  },
  "Email": {
    "Provider": "SendGrid",
    "ApiKey": "__SENDGRID_KEY__",
    "FromAddress": "noreply@mesaconsulting.eu",
    "FromName": "PROCOMP Notifications"
  },
  "PowerBI": {
    "WorkspaceId": "__WORKSPACE_ID__",
    "ReportId": "__REPORT_ID__",
    "ClientId": "__PBI_CLIENT_ID__",
    "ClientSecret": "__PBI_SECRET__"
  },
  "Alerts": {
    "ScheduleHourUtc": 6,
    "MonthlyThresholdDay": 10
  },
  "AllowedOrigins": ["https://procomp.mediolanum.local"],
  "Security": {
    "MaxFailedLoginAttempts": 5,
    "LockoutDurationMinutes": 30,
    "SessionTimeoutMinutes": 720,
    "InactivityTimeoutMinutes": 15,
    "PasswordHistoryCount": 6,
    "MaxPasswordChangesPerDay": 1
  }
}
```

**`environment.ts` (frontend):**
```typescript
export const environment = {
  production: false,
  apiUrl: 'https://localhost:7001/api',
  msalConfig: {
    auth: {
      clientId: '__CLIENT_ID__',
      authority: 'https://login.microsoftonline.com/__TENANT_ID__',
      redirectUri: 'http://localhost:4200'
    }
  },
  apiScopes: ['api://procomp/.default']
};
```

---

### STEP 9 — Docker & Deployment

**`docker-compose.yml`:**
```yaml
version: '3.8'
services:
  db:
    image: mcr.microsoft.com/mssql/server:2022-latest
    environment:
      SA_PASSWORD: "ProcompDev2025!"
      ACCEPT_EULA: "Y"
    ports:
      - "1433:1433"
    volumes:
      - sqldata:/var/opt/mssql

  api:
    build: ./src/Procomp.Api
    ports:
      - "7001:80"
    environment:
      - ConnectionStrings__DefaultConnection=Server=db;Database=ProcompMediolanum;User=sa;Password=ProcompDev2025!;TrustServerCertificate=true
    depends_on:
      - db

  frontend:
    build: ./frontend/procomp-frontend
    ports:
      - "4200:80"
    depends_on:
      - api

volumes:
  sqldata:
```

---

### STEP 10 — Testing

**Unit tests (xUnit + Moq):**
```
Procomp.Tests/
  /Unit
    /Domain         ← Entity business rule tests
    /Application    ← Service layer tests with mocked repos
    /Api            ← Controller tests
  /Integration
    /Api            ← Full API integration tests with TestServer
    /Database       ← EF repository tests with in-memory DB
```

**Minimum test coverage required:**
- Campaign tree generation logic (100%)
- Alert threshold calculation (100%)
- Control state machine transitions (100%)
- API security (401/403 responses when unauthorized)

---

## CODING STANDARDS & CONSTRAINTS

### Backend (C#)
- Use `async/await` throughout. No blocking `.Result` or `.Wait()` calls.
- Use `CancellationToken` in all async service and repository methods.
- DTOs must never expose domain entities directly (always map via AutoMapper).
- All validation via FluentValidation — no manual `if (x == null)` validation.
- Structured logging via Serilog with enrichers: UserId, CampaignId, ControlId.
- All SQL queries via EF — no raw SQL except for reporting fact table queries.
- Use `IOptions<T>` for all configuration binding.
- No `DateTime.Now` — always use `DateTime.UtcNow` or inject `IDateTimeProvider`.

### Frontend (TypeScript/Angular)
- Strict TypeScript mode (`"strict": true` in tsconfig).
- Use Angular reactive forms (not template-driven) for all forms.
- All HTTP calls through typed service classes, never directly in components.
- Use OnPush change detection strategy for performance.
- Handle all HTTP errors in services — display user-friendly messages via snackbar/toast.
- All Italian UI text must be in `i18n` translation files (even for Italian-only MVP).
- Lazy load all feature modules.

### Security (MANDATORY)
- Never log sensitive data (passwords, tokens, PII).
- All API endpoints require authentication unless explicitly `[AllowAnonymous]`.
- UACEF-only endpoints decorated with `[Authorize(Policy="UACEF")]`.
- File uploads: validate extension against whitelist `[pdf, xlsx, docx, png, jpg, jpeg]`; validate MIME type; max 20MB.
- All user input sanitized before database write.
- CORS configured to allow only known frontend origin.

---

## PRIORITY DELIVERY ORDER

Build in this priority order to deliver working functionality iteratively:

1. **MVP 1** (Week 1-2): Auth + Setup (master data CRUD) + RCA matrix management
2. **MVP 2** (Week 3-4): Campaign creation + campaign tree + basic control listing
3. **MVP 3** (Week 5-6): Control reporting (occurrence submission + evidence upload)
4. **MVP 4** (Week 7-8): Control validation workflow (take charge + occurrence validate + final validate)
5. **MVP 5** (Week 9-10): Gap management + mitigation actions
6. **MVP 6** (Week 11-12): Alert system (background worker + email)
7. **MVP 7** (Week 13-14): Reporting module + Power BI integration
8. **MVP 8** (Week 15): Campaign monitoring dashboard + fine tuning

---

## REFERENCE DOCUMENT

Full business requirements, regulatory context, workflow diagrams, UI mockup descriptions, pricing structure, and project assumptions are in:

```
./docs/TECHNICAL_SPEC.md
```

Read this document completely before starting any implementation. When in doubt about business logic, refer back to the spec.

---

## GETTING STARTED COMMAND

```bash
# 1. Read the spec
cat ./docs/TECHNICAL_SPEC.md

# 2. Scaffold the solution
dotnet new sln -n Procomp
# ... (follow Step 1)

# 3. Start DB
docker-compose up db -d

# 4. Create migrations and seed
dotnet ef migrations add InitialCreate ...
dotnet ef database update ...

# 5. Run backend
dotnet run --project src/Procomp.Api

# 6. Run frontend
cd frontend/procomp-frontend && ng serve
```

---

*End of prompt — build the PROCOMP GRC platform.*
