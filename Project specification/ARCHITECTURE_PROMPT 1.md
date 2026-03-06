# Prompt Architetturale per la Creazione di una Nuova Applicazione

> **Istruzioni**: Usa questo prompt insieme al documento di specifiche della nuova applicazione. Questo definisce lo stack tecnologico, i pattern architetturali e le funzionalità infrastrutturali che devono essere replicati identicamente. Le specifiche allegate definiscono entità, regole di business e logica di dominio.

---

## OBIETTIVO

Crea un'applicazione web enterprise completa che replichi **esattamente** l'architettura tecnologica descritta di seguito. L'applicazione deve gestire login, permessi RBAC, entità CRUD, report/dashboard configurabili, workflow visuali drag-and-drop, notifiche, import/export CSV — con le entità di dominio specificate nel documento allegato.

---

## 1. STACK TECNOLOGICO E STRUTTURA MONOREPO

### Monorepo con Turborepo

```
<app-name>/
├── turbo.json
├── tsconfig.base.json
├── package.json              # workspaces: ["packages/*", "apps/*"]
├── .env / .env.example
├── apps/
│   ├── backend/              # Express + TypeScript (ESM)
│   └── frontend/             # React + Vite + Ant Design
└── packages/
    ├── database/             # SQLite (sql.js) + migrator + seeds
    └── shared/               # Types + validators + constants (condivisi)
```

### Configurazione Root

**turbo.json**: Tasks `build`, `dev` (no-cache, persistent), `clean`, `db:migrate`, `db:seed`, `db:reset`, `test`.

**tsconfig.base.json**:
```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "lib": ["ES2022"],
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "declaration": true,
    "declarationMap": true,
    "sourceMap": true
  }
}
```

**package.json root**:
```json
{
  "name": "<app-name>",
  "private": true,
  "workspaces": ["packages/*", "apps/*"],
  "scripts": {
    "dev": "turbo run dev",
    "dev:backend": "turbo run dev --filter=@<app-name>/backend",
    "dev:frontend": "turbo run dev --filter=@<app-name>/frontend",
    "build": "turbo run build",
    "clean": "turbo run clean",
    "db:migrate": "turbo run db:migrate --filter=@<app-name>/database",
    "db:seed": "turbo run db:seed --filter=@<app-name>/database",
    "db:reset": "turbo run db:reset --filter=@<app-name>/database",
    "test": "turbo run test"
  },
  "devDependencies": {
    "turbo": "^2.3.0",
    "typescript": "^5.7.0"
  },
  "packageManager": "npm@10.0.0"
}
```

**.env.example**:
```
NODE_ENV=development
PORT=3001
JWT_SECRET=change-this-to-a-random-secret-in-production
JWT_REFRESH_SECRET=change-this-to-another-random-secret
OPENAI_API_KEY=
```

---

## 2. PACKAGES/DATABASE — SQLite con sql.js

### Dipendenze
```json
{ "sql.js": "^1.12.0", "uuid": "^11.0.0" }
```

### index.ts — Database Module
- Esporta singleton `db` (sql.js Database) con salvataggio periodico su file
- Funzioni helper: `generateId()` (UUID v4), `nowISO()` (datetime UTC), `toJSON()` (serializzazione)
- Il database è un singolo file SQLite (`data/database.sqlite`)
- Auto-creazione directory `data/` se non esiste

### migrator.ts — Sistema di Migrazioni
```typescript
interface Migration { name: string; up(): void; }
interface Seed { name: string; run(): void; }
```
- Tabella `_migrations` per tracking migrazioni eseguite
- Tabella `_seeds` per tracking seed eseguiti
- `runMigrations(migrations[])`: esegue solo quelle nuove (idempotente)
- `runSeeds(seeds[])`: esegue solo quelli nuovi (idempotente)
- CLI: `node cli.js migrate`, `node cli.js seed`, `node cli.js reset` (cancella DB e riesegue tutto)

### Pattern Migrazioni
Ogni migrazione è un file `.ts` che esporta `Migration`:
```typescript
import type { Migration } from '../migrator.js';
import { db } from '../index.js';

const migration: Migration = {
  name: '001_tenants_and_users',
  up() {
    db.exec(`CREATE TABLE IF NOT EXISTS tenants (...)`);
    db.exec(`CREATE TABLE IF NOT EXISTS users (...)`);
  },
};
export default migration;
```

Registrate in `migrations/index.ts`:
```typescript
import m001 from './001_tenants_and_users.js';
import m002 from './002_rbac_tables.js';
export const migrations = [m001, m002, ...];
```

### Pattern Seeds
Stessa struttura delle migrazioni, registrate in `seeds/index.ts`. I seed sono idempotenti (controllano se i dati esistono già prima di inserire).

---

## 3. SCHEMA DATABASE CORE (da replicare identico)

### Migration 001: Tenants & Users
```sql
CREATE TABLE tenants (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  code TEXT NOT NULL UNIQUE,
  config TEXT DEFAULT '{}',    -- JSON config
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE users (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  username TEXT NOT NULL,
  email TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  first_name TEXT,
  last_name TEXT,
  status TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Inactive','Locked')),
  failed_login_attempts INTEGER DEFAULT 0,
  last_login_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  created_by TEXT,
  updated_by TEXT,
  version INTEGER NOT NULL DEFAULT 1,
  is_deleted INTEGER NOT NULL DEFAULT 0,
  UNIQUE(tenant_id, username)
);
```

### Migration 002: RBAC Tables
```sql
CREATE TABLE roles (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  name TEXT NOT NULL,
  description TEXT,
  is_system INTEGER NOT NULL DEFAULT 0,
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(tenant_id, name)
);

CREATE TABLE permissions (
  id TEXT PRIMARY KEY,
  module TEXT NOT NULL,
  action TEXT NOT NULL,
  scope TEXT NOT NULL DEFAULT 'all',
  description TEXT,
  UNIQUE(module, action, scope)
);

CREATE TABLE role_permissions (
  id TEXT PRIMARY KEY,
  role_id TEXT NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  permission_id TEXT NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
  UNIQUE(role_id, permission_id)
);

CREATE TABLE user_roles (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role_id TEXT NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  granted_at TEXT NOT NULL DEFAULT (datetime('now')),
  granted_by TEXT,
  UNIQUE(user_id, role_id)
);
```

### Migration: Workflow Tables
```sql
CREATE TABLE workflow_definitions (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  name TEXT NOT NULL,
  description TEXT,
  entity_type TEXT,           -- tipo entità a cui si applica
  definition_json TEXT NOT NULL DEFAULT '{"nodes":[],"edges":[]}',
  status TEXT NOT NULL DEFAULT 'Draft' CHECK(status IN ('Draft','Active','Deprecated')),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  created_by TEXT
);

CREATE TABLE workflow_instances (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  definition_id TEXT NOT NULL REFERENCES workflow_definitions(id),
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'running' CHECK(status IN ('running','completed','cancelled','error')),
  current_node_ids TEXT NOT NULL DEFAULT '[]',    -- JSON array
  context_data TEXT NOT NULL DEFAULT '{}',        -- JSON object
  started_at TEXT NOT NULL DEFAULT (datetime('now')),
  completed_at TEXT
);

CREATE TABLE workflow_history (
  id TEXT PRIMARY KEY,
  instance_id TEXT NOT NULL REFERENCES workflow_instances(id),
  from_node_id TEXT,
  to_node_id TEXT NOT NULL,
  action TEXT NOT NULL,
  performed_by TEXT NOT NULL,
  data TEXT DEFAULT '{}',
  timestamp TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Configurazione default workflow per entity type
CREATE TABLE workflow_configs (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  entity_type TEXT NOT NULL,
  definition_id TEXT NOT NULL REFERENCES workflow_definitions(id),
  UNIQUE(tenant_id, entity_type)
);
```

### Migration: Entity Registry
```sql
CREATE TABLE entity_types (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  code TEXT NOT NULL,
  display_name TEXT NOT NULL,
  table_name TEXT NOT NULL,
  name_field TEXT NOT NULL DEFAULT 'name',
  status_field TEXT DEFAULT 'status',
  detail_route TEXT,
  icon TEXT,
  is_workflow_enabled INTEGER NOT NULL DEFAULT 0,
  UNIQUE(tenant_id, code)
);
```

### Migration: Notifiche, Audit, Report, Dashboard
```sql
CREATE TABLE notifications (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  user_id TEXT NOT NULL REFERENCES users(id),
  title TEXT NOT NULL,
  message TEXT,
  type TEXT NOT NULL DEFAULT 'in_app',
  is_read INTEGER NOT NULL DEFAULT 0,
  entity_type TEXT,
  entity_id TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE audit_logs (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  user_id TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT,
  action TEXT NOT NULL,
  old_data TEXT,
  new_data TEXT,
  ip_address TEXT,
  timestamp TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE reports (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  name TEXT NOT NULL,
  description TEXT,
  report_type TEXT NOT NULL DEFAULT 'table',
  query TEXT NOT NULL,
  config TEXT DEFAULT '{}',      -- chart type, colors, labels
  is_system INTEGER NOT NULL DEFAULT 0,
  created_by TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE dashboards (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  name TEXT NOT NULL,
  is_default INTEGER NOT NULL DEFAULT 0,
  layout_json TEXT NOT NULL DEFAULT '[]',  -- array di widget
  created_by TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
```

### Pattern Comune per Tabelle Entità
OGNI tabella entità di dominio DEVE avere:
```sql
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL REFERENCES tenants(id),
  -- campi specifici dell'entità
  created_by TEXT,
  updated_by TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  version INTEGER NOT NULL DEFAULT 1,
  is_deleted INTEGER NOT NULL DEFAULT 0
```

---

## 4. PACKAGES/SHARED — Tipi e Validatori

### Struttura
```
shared/src/
├── types/
│   ├── api.types.ts          # ApiResponse<T>, PaginatedResponse
│   ├── auth.types.ts         # LoginRequest, LoginResponse, AuthUser
│   ├── user.types.ts         # User, UserCreate, UserUpdate
│   ├── role.types.ts         # Role, Permission, PermissionModule union
│   ├── workflow.types.ts     # WorkflowNode, Edge, Definition, Instance, Action
│   ├── entity-registry.types.ts
│   ├── <entity>.types.ts     # Un file per ogni entità di dominio
│   └── index.ts              # barrel export
├── validators/
│   ├── common.validators.ts  # uuidParamSchema, paginationSchema
│   ├── auth.validators.ts
│   ├── <entity>.validators.ts  # Zod schemas per create/update
│   └── index.ts              # barrel export
├── constants/
│   ├── permissions.ts        # DEFAULT_PERMISSIONS[], PERMISSION_MODULES[]
│   └── roles.ts              # SYSTEM_ROLES[] con permissionPatterns
└── index.ts                  # re-export tutto
```

### Tipo ApiResponse
```typescript
interface ApiResponse<T = unknown> {
  success: boolean;
  data?: T;
  pagination?: { page: number; pageSize: number; total: number; totalPages: number };
  error?: { code: string; message: string; details?: Record<string, unknown> };
}
```

### Tipo AuthUser
```typescript
interface AuthUser {
  id: string;
  tenantId: string;
  username: string;
  email: string;
  firstName: string | null;
  lastName: string | null;
  roles: { id: string; name: string }[];
  permissions: { module: string; action: string; scope: string }[];
}
```

### PermissionModule (union type)
```typescript
type PermissionModule = 'user_mgmt' | 'role_mgmt' | '<entity1>' | '<entity2>' | ...;
```
Deve includere un modulo per ogni entità di dominio + user_mgmt + role_mgmt.

### DEFAULT_PERMISSIONS
```typescript
const DEFAULT_PERMISSIONS = [
  { module: '<entity>', action: 'create', scope: 'all', description: '...' },
  { module: '<entity>', action: 'read',   scope: 'all', description: '...' },
  { module: '<entity>', action: 'update', scope: 'all', description: '...' },
  { module: '<entity>', action: 'delete', scope: 'all', description: '...' },
  // Per ogni entità: 4 permessi CRUD base
  // Per workflow, report, dashboard, notification: stessi 4 permessi
];
```

### SYSTEM_ROLES
```typescript
interface SystemRoleDef {
  name: string;           // e.g. 'ADMIN', 'MANAGER'
  description: string;
  permissionPatterns: {   // pattern matching su permissions
    module: string;       // '*' per tutti, oppure nome specifico
    action: string;       // '*' per tutte, oppure 'read'
    scope?: string;       // opzionale, default 'all'
  }[];
}
```
Definire un ruolo Admin con `{ module: '*', action: '*' }` e ruoli specifici in base alle specifiche allegate.

### Validators (Zod)
```typescript
import { z } from 'zod';

export const create<Entity>Schema = z.object({
  code: z.string().min(1).max(50),
  name: z.string().min(1).max(200),
  // campi specifici...
});

export const update<Entity>Schema = z.object({
  name: z.string().min(1).max(200).optional(),
  // tutti opzionali per partial update
});
```

---

## 5. APPS/BACKEND — Express + TypeScript

### Dipendenze
```json
{
  "@<app-name>/database": "*",
  "@<app-name>/shared": "*",
  "bcryptjs": "^2.4.3",
  "compression": "^1.7.5",
  "cors": "^2.8.5",
  "dotenv": "^16.4.0",
  "express": "^4.21.0",
  "helmet": "^8.0.0",
  "jsonwebtoken": "^9.0.2",
  "morgan": "^1.10.0",
  "multer": "^1.4.5-lts.1",
  "sql.js": "^1.12.0",
  "uuid": "^11.0.0"
}
```
Dev: `tsx` (dev), `vitest` (test), `supertest`, `rimraf`, `typescript`.

### Struttura Backend
```
backend/src/
├── config/index.ts           # dotenv → config object
├── index.ts                  # Server entry (Express setup)
├── middleware/
│   ├── auth.middleware.ts     # JWT verify → req.user, req.tenantId
│   ├── permission.middleware.ts  # requirePermission(module, action)
│   ├── validation.middleware.ts  # validate({ body?, params?, query? }) con Zod
│   ├── error.middleware.ts    # errorHandler + errors factory
│   └── audit.middleware.ts    # auditLog(entityType, action) post-handler
├── controllers/
│   ├── auth.controller.ts
│   └── <entity>.controller.ts  # Thin: delega a service
├── services/
│   ├── auth.service.ts        # login, register, verifyToken, loadUser
│   ├── workflow-engine.service.ts
│   ├── workflow-action-executor.service.ts
│   ├── entity-registry.service.ts
│   ├── notification.service.ts
│   ├── report.service.ts
│   └── <entity>.service.ts    # Business logic + DB queries
└── routes/
    ├── index.ts               # Registra tutte le routes
    └── <entity>.routes.ts     # Router Express per entità
```

### Entry Point (index.ts)
```typescript
import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import compression from 'compression';
import morgan from 'morgan';
import { config } from './config/index.js';
import { initDatabase } from '@<app-name>/database';
import { apiRoutes } from './routes/index.js';
import { authMiddleware } from './middleware/auth.middleware.js';
import { errorHandler } from './middleware/error.middleware.js';

const app = express();
app.use(cors({ origin: config.corsOrigin }));
app.use(helmet());
app.use(compression());
app.use(morgan('short'));
app.use(express.json({ limit: '5mb' }));

// Public routes (login)
app.use('/api/v1/auth', authRoutes);
// Protected routes
app.use('/api/v1', authMiddleware, apiRoutes);
// Error handler (must be last)
app.use(errorHandler);

initDatabase(); // runs migrations + seeds
app.listen(config.port, () => console.log(`Server running on port ${config.port}`));
```

### Config
```typescript
export const config = {
  port: parseInt(process.env.PORT || '3001', 10),
  nodeEnv: process.env.NODE_ENV || 'development',
  jwtSecret: process.env.JWT_SECRET || 'dev-secret-change-me',
  jwtRefreshSecret: process.env.JWT_REFRESH_SECRET || 'dev-refresh-secret-change-me',
  jwtExpiresIn: '8h',
  jwtRefreshExpiresIn: '7d',
  bcryptRounds: 12,
  maxFailedLogins: 5,
  corsOrigin: process.env.CORS_ORIGIN || 'http://localhost:5003',
  dataDir: process.env.DB_PATH || path.resolve(..., '../../data'),
  openaiApiKey: process.env.OPENAI_API_KEY || '',
};
```

### Auth Middleware
- Verifica header `Authorization: Bearer <token>`
- Decodifica JWT → `req.user` (AuthUser con permissions flattened)
- Setta `req.tenantId` dal token
- 401 se token mancante/invalido/scaduto

### Permission Middleware
```typescript
function requirePermission(module: string, action: string) {
  return (req, res, next) => {
    if (!req.user) return res.status(401)...;
    const has = req.user.permissions.some(p => p.module === module && p.action === action);
    if (!has) return res.status(403)...;
    next();
  };
}
```

### Error Middleware
```typescript
const errors = {
  notFound: (msg) => Object.assign(new Error(msg), { status: 404, code: 'NOT_FOUND' }),
  badRequest: (msg) => ...,
  conflict: (msg) => ...,
  forbidden: (msg) => ...,
  unauthorized: (msg) => ...,
};

function errorHandler(err, req, res, next) {
  const status = err.status || 500;
  res.status(status).json({
    success: false,
    error: { code: err.code || 'INTERNAL_ERROR', message: err.message }
  });
}
```

### Validation Middleware
```typescript
function validate(schemas: { body?: ZodSchema; params?: ZodSchema; query?: ZodSchema }) {
  return (req, res, next) => {
    if (schemas.body) req.body = schemas.body.parse(req.body);
    if (schemas.params) req.params = schemas.params.parse(req.params);
    if (schemas.query) req.query = schemas.query.parse(req.query);
    next();
  };
}
```

### Audit Middleware
```typescript
function auditLog(entityType: string, action: string) {
  return (req, res, next) => {
    // Cattura old data per update/delete, poi al termine della response
    // inserisce record in audit_logs con user_id, entity_type, entity_id, old_data, new_data
    next();
  };
}
```

### Pattern Service (per ogni entità)
```typescript
import { db, generateId, nowISO } from '@<app-name>/database';
import { errors } from '../middleware/error.middleware.js';

function mapRow(r: Record<string, unknown>): EntityType {
  return {
    id: r.id as string,
    tenantId: r.tenant_id as string,
    // ... map snake_case → camelCase
  };
}

export const entityService = {
  list(tenantId: string, options: { page?: number; pageSize?: number; search?: string } = {}) {
    const { page = 1, pageSize = 20, search } = options;
    const offset = (page - 1) * pageSize;
    let where = 'WHERE tenant_id = ? AND is_deleted = 0';
    const params: unknown[] = [tenantId];
    if (search) { where += ' AND (code LIKE ? OR name LIKE ?)'; params.push(`%${search}%`, `%${search}%`); }

    const total = (db.prepare(`SELECT COUNT(*) as total FROM <table> ${where}`).get(...params) as any)?.total || 0;
    const rows = db.prepare(`SELECT * FROM <table> ${where} ORDER BY ... LIMIT ? OFFSET ?`).all(...params, pageSize, offset);

    return {
      data: rows.map(r => mapRow(r as Record<string, unknown>)),
      pagination: { page, pageSize, total, totalPages: Math.ceil(total / pageSize) },
    };
  },

  getById(tenantId: string, id: string): EntityType {
    const row = db.prepare('SELECT * FROM <table> WHERE id = ? AND tenant_id = ? AND is_deleted = 0').get(id, tenantId);
    if (!row) throw errors.notFound('<Entity> not found');
    return mapRow(row as Record<string, unknown>);
  },

  create(tenantId: string, data: EntityCreate, userId: string): EntityType {
    // Check code uniqueness
    const id = generateId();
    const now = nowISO();
    db.prepare('INSERT INTO ... VALUES (?, ?, ...)').run(id, tenantId, ...);
    return this.getById(tenantId, id);
  },

  update(tenantId: string, id: string, data: EntityUpdate, userId: string): EntityType {
    this.getById(tenantId, id); // verify exists
    const sets: string[] = [];
    const params: unknown[] = [];
    // Dynamic SET clause per field opzionale
    if (data.name !== undefined) { sets.push('name = ?'); params.push(data.name); }
    // ...
    if (sets.length > 0) {
      sets.push('updated_by = ?', 'updated_at = ?');
      params.push(userId, nowISO());
      db.prepare(`UPDATE <table> SET ${sets.join(', ')} WHERE id = ? AND tenant_id = ?`).run(...params, id, tenantId);
    }
    return this.getById(tenantId, id);
  },

  delete(tenantId: string, id: string, userId: string): void {
    const result = db.prepare('UPDATE <table> SET is_deleted = 1, updated_by = ?, updated_at = ? WHERE id = ? AND tenant_id = ? AND is_deleted = 0')
      .run(userId, nowISO(), id, tenantId);
    if (result.changes === 0) throw errors.notFound('<Entity> not found');
  },
};
```

### Pattern Controller
```typescript
export const entityController = {
  async list(req, res, next) {
    try {
      const { page, pageSize, search } = req.query;
      const result = entityService.list(req.tenantId!, { page: Number(page) || 1, pageSize: Number(pageSize) || 20, search });
      res.json({ success: true, data: result.data, pagination: result.pagination });
    } catch (err) { next(err); }
  },
  async getById(req, res, next) { ... },
  async create(req, res, next) {
    try {
      const entity = entityService.create(req.tenantId!, req.body, req.user!.id);
      res.status(201).json({ success: true, data: entity });
    } catch (err) { next(err); }
  },
  async update(req, res, next) { ... },
  async remove(req, res, next) { ... },
};
```

### Pattern Routes
```typescript
import { Router } from 'express';
import { entityController } from '../controllers/entity.controller.js';
import { requirePermission } from '../middleware/permission.middleware.js';
import { validate } from '../middleware/validation.middleware.js';
import { auditLog } from '../middleware/audit.middleware.js';
import { uuidParamSchema } from '@<app-name>/shared';

export const entityRoutes = Router();
entityRoutes.get('/',      requirePermission('entity', 'read'),   entityController.list);
entityRoutes.post('/',     requirePermission('entity', 'create'), auditLog('entity', 'create'),  entityController.create);
entityRoutes.get('/:id',   requirePermission('entity', 'read'),   validate({ params: uuidParamSchema }), entityController.getById);
entityRoutes.put('/:id',   requirePermission('entity', 'update'), validate({ params: uuidParamSchema }), auditLog('entity', 'update'), entityController.update);
entityRoutes.delete('/:id',requirePermission('entity', 'delete'), validate({ params: uuidParamSchema }), auditLog('entity', 'delete'), entityController.remove);
```

---

## 6. WORKFLOW ENGINE (da replicare identico)

### Nodi Supportati
- **start**: entry point (1 per workflow)
- **task**: attività manuale assegnata a ruolo (con `requiredAction` opzionale)
- **approval**: attività di approvazione con routing "approve"/"reject"
- **condition**: gateway automatico che valuta espressioni sugli edge
- **action**: nodo automatico che esegue azioni programmatiche
- **end**: nodo terminale

### Configurazione Nodo
```typescript
interface WorkflowNodeConfig {
  description?: string;
  assigneeRole?: string;
  assigneeExpression?: string;    // e.g. 'entity.ownerId'
  requiredAction?: string;        // e.g. 'assessment', 'review'
  onEnter?: { field: string; value: string }[];   // field updates all'ingresso
  onExit?: { field: string; value: string }[];    // field updates all'uscita
  actions?: WorkflowActionDef[];  // per nodi 'action'
}
```

### Azioni Automatiche (nodi `action`)
Tipi supportati:
1. `update_field` — aggiorna un campo dell'entità
2. `create_notification` — crea notifica in-app
3. `send_email` — invia email asincrona
4. `calculate` — calcola valore derivato
5. **Azioni custom specifiche del dominio** (definire nelle specifiche)

### Flusso di Esecuzione
1. Start → trova primo nodo target → auto-advance
2. Task/Approval → attende azione utente → transition
3. Condition → valuta espressioni edge → routing automatico
4. Action → esegue azioni configurate → auto-advance
5. End → completa istanza

### Template Expressions
Valori dinamici nei field update: `{{performer}}`, `{{now}}`, `{{entity.fieldName}}`, `{{context.key}}`.

### Auto-Start
Quando un'entità cambia stato, il sistema controlla se esiste un workflow configurato per quell'entity_type e lo avvia automaticamente.

---

## 7. APPS/FRONTEND — React + Vite + Ant Design

### Dipendenze
```json
{
  "@ant-design/icons": "^5.5.0",
  "@<app-name>/shared": "*",
  "@tanstack/react-query": "^5.62.0",
  "@xyflow/react": "^12.10.0",
  "antd": "^5.22.0",
  "dayjs": "^1.11.13",
  "react": "^18.3.0",
  "react-dom": "^18.3.0",
  "react-router-dom": "^6.28.0",
  "recharts": "^3.7.0",
  "zustand": "^5.0.0"
}
```

### Vite Config
```typescript
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': path.resolve(__dirname, './src') } },
  server: {
    port: 5003,
    host: true,
    proxy: { '/api': { target: 'http://localhost:5001', changeOrigin: true } },
  },
});
```

### Struttura Frontend
```
frontend/src/
├── main.tsx                    # ReactDOM.createRoot
├── App.tsx                     # Router + ConfigProvider + QueryClient
├── lib/api.ts                  # fetch wrapper con JWT + auto-logout
├── stores/auth.store.ts        # Zustand: user, login, logout, initialize
├── hooks/useAuth.ts            # useAuth(), usePermission(module, action)
├── components/
│   ├── layout/MainLayout.tsx   # Sider + Header + Content con menu dinamico
│   ├── workflow/               # Canvas, CustomNodes, NodePalette, PropertiesPanel
│   └── charts/ChartRenderer.tsx
├── pages/
│   ├── Login.tsx
│   ├── Dashboard.tsx           # Widget-based dashboard
│   ├── admin/                  # Users, Roles, Settings, Workflows, ...
│   └── <domain>/              # Pagine specifiche del dominio
```

### API Client (lib/api.ts)
```typescript
const API_BASE = '/api/v1';

async function fetchAPI<T>(endpoint: string, options: RequestInit = {}): Promise<ApiResponse<T>> {
  const token = localStorage.getItem('<app-name>-token');
  const headers = { 'Content-Type': 'application/json', ...(token && { Authorization: `Bearer ${token}` }) };
  const res = await fetch(`${API_BASE}${endpoint}`, { ...options, headers });
  if (res.status === 401) { localStorage.clear(); window.location.href = '/login'; throw new Error('Unauthorized'); }
  const data = await res.json();
  if (!res.ok) throw new ApiError(data.error?.message, data.error?.code, res.status);
  return data;
}

export const api = {
  get: <T>(endpoint: string) => fetchAPI<T>(endpoint),
  post: <T>(endpoint: string, body: unknown) => fetchAPI<T>(endpoint, { method: 'POST', body: JSON.stringify(body) }),
  put: <T>(endpoint: string, body: unknown) => fetchAPI<T>(endpoint, { method: 'PUT', body: JSON.stringify(body) }),
  delete: <T>(endpoint: string) => fetchAPI<T>(endpoint, { method: 'DELETE' }),
};
```

### Auth Store (Zustand)
```typescript
interface AuthState {
  user: AuthUser | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  login(credentials: LoginRequest): Promise<void>;   // POST /auth/login → save token
  logout(): void;                                      // clear localStorage
  initialize(): Promise<void>;                        // GET /auth/me on mount
}
```
Token salvato in `localStorage` con chiave `<app-name>-token`.

### Hook Permessi
```typescript
function usePermission(module: string, action: string): boolean {
  const user = useAuthStore(s => s.user);
  return user?.permissions.some(p => p.module === module && p.action === action) ?? false;
}
```

### App.tsx — Router
```typescript
<ConfigProvider theme={{ token: { colorPrimary: '#7BAF2E', borderRadius: 6 } }}>
  <App>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<ProtectedRoute />}>         {/* Redirect to /login se non autenticato */}
            <Route element={<MainLayout />}>
              <Route path="/" element={<Dashboard />} />
              <Route path="/admin/users" element={<UsersPage />} />
              <Route path="/admin/roles" element={<RolesPage />} />
              <Route path="/admin/workflows" element={<WorkflowsPage />} />
              <Route path="/admin/workflows/:id/edit" element={<WorkflowEditorPage />} />
              <Route path="/admin/workflows/new" element={<WorkflowEditorPage />} />
              {/* Routes per ogni entità di dominio */}
            </Route>
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </App>
</ConfigProvider>
```

### MainLayout — Menu Dinamico
```
┌─────────────────────────────────────────────────┐
│  [Logo] <App Name>           [Notifiche] [User] │
├────────────┬────────────────────────────────────┤
│            │                                    │
│ Menu Items │      <Outlet />                    │
│ (Sider)    │      (Content area)                │
│            │                                    │
│ Dashboard  │                                    │
│ Admin ▸    │                                    │
│   Users    │                                    │
│   Roles    │                                    │
│   Workflows│                                    │
│ Entity1    │                                    │
│ Entity2 ▸  │                                    │
│   Sub1     │                                    │
│   Sub2     │                                    │
│            │                                    │
└────────────┴────────────────────────────────────┘
```

**Ogni voce di menu è condizionata da permessi**:
```typescript
const canReadEntity = usePermission('entity', 'read');
// Nel menu items:
...(canReadEntity ? [{ key: '/entities', icon: <Icon />, label: 'Entities' }] : []),
```

### Pattern Pagina Lista (CRUD)
- Ant Design `Table` con colonne, paginazione server-side, search
- Bottone "New" → navigazione a pagina detail o apertura Modal
- Azioni inline: Edit, Delete (con Popconfirm)
- Caricamento con `api.get<T[]>('/entities?page=...')` in `useEffect`

### Pattern Pagina Dettaglio
- Ant Design `Form` con layout vertical
- Caricamento dati con `api.get<T>('/entities/:id')` in `useEffect`
- Submit: `api.post` (new) o `api.put` (edit)
- Back button con `useNavigate()`
- Tabs per sotto-entità (come workflow status, allegati, ecc.)

### Dashboard
- Carica configurazione da `/dashboards/default`
- Widget types: `metric`, `report` (con chart), `static_text`
- Fallback: statistiche hardcoded se nessun dashboard configurato
- ChartRenderer supporta: `bar_chart`, `pie_chart`, `line_chart`, `heat_map`, `metric`, `table`

### Workflow Editor (3 pannelli)
- **Sinistra**: NodePalette (nodi draggabili)
- **Centro**: ReactFlow Canvas (drag-drop, connect, delete)
- **Destra**: PropertiesPanel (proprietà nodo/edge selezionato)
- Salvataggio su backend come JSON (`definitionJson`)
- Conversione bidirezionale ReactFlow ↔ WorkflowDefinitionJson

---

## 8. IMPORT/EXPORT CSV

### Export
- Query SQL con JOINs → array di righe → CSV con escape (virgole, apici, newline)
- Download diretto come file `.csv`

### Import
- Upload file CSV → parse header → loop righe → validazione + insert
- Errori per riga (non blocca l'import, riporta errori nel risultato)
- Lookup codici per foreign keys (e.g. processCode → processId)

---

## 9. TESTING

### Framework: Vitest
- Unit test per services (`vitest run`)
- Integration test con `supertest` per API endpoints
- Ogni test file accanto al file testato o in `__tests__/`

---

## 10. SEEDS — Dati Demo

Creare seed per:
1. Default tenant
2. Permissions (generate da DEFAULT_PERMISSIONS)
3. System roles (da SYSTEM_ROLES con pattern matching)
4. Admin user (username: `admin`, password: `admin`)
5. Configurazioni default
6. Demo data per ogni entità (dati realistici in italiano per il dominio)
7. Workflow definitions con nodi e transizioni per le entità principali
8. Workflow defaults (quale workflow è default per quale entity type)
9. Entity registry (registra tutte le entità con code, tableName, detailRoute)
10. Report e dashboard predefiniti

---

## ISTRUZIONI FINALI

1. **Leggi le specifiche allegate** per determinare:
   - Quali entità di dominio creare (migrazioni, types, services, controllers, routes, pagine)
   - Quali ruoli e permessi definire
   - Quali workflow creare come template
   - Quali report predefiniti generare

2. **Per ogni entità di dominio** crea:
   - Migrazione SQL (con lo schema comune: tenant_id, timestamps, soft delete, version)
   - Type in `shared/types/<entity>.types.ts` (Entity, EntityCreate, EntityUpdate)
   - Validator in `shared/validators/<entity>.validators.ts` (Zod create/update schemas)
   - Service in `backend/services/<entity>.service.ts` (list, getById, create, update, delete)
   - Controller in `backend/controllers/<entity>.controller.ts`
   - Route in `backend/routes/<entity>.routes.ts`
   - Registrazione route in `routes/index.ts`
   - Permessi in `shared/constants/permissions.ts`
   - Pagina lista in `frontend/pages/`
   - Pagina dettaglio (se necessaria) in `frontend/pages/`
   - Voce menu in `MainLayout.tsx` condizionata da permessi
   - Route in `App.tsx`
   - Registrazione in Entity Registry (seed)

3. **Non modificare** i pattern infrastrutturali (auth, RBAC, workflow engine, dashboard, audit, notifiche). Replicali identicamente.

4. **Crea seed realistici** in lingua italiana con dati coerenti per il dominio.

5. **Genera report** pertinenti al dominio con le query SQL appropriate.
