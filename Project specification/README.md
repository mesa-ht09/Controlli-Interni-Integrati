# PROCOMP — Internal Controls Management
## Banca Mediolanum SPA | MESA S.r.l. | OP253042

---

## Repository Contents

| File | Description |
|------|-------------|
| `TECHNICAL_SPEC.md` | Full technical specification — domain model, API design, data architecture, functional requirements, security requirements |
| `CLAUDE_CODE_PROMPT.md` | Step-by-step development prompt for Claude Code — scaffolding through testing |

## Quick Start for Claude Code

```bash
# Feed the prompt to Claude Code:
claude < CLAUDE_CODE_PROMPT.md

# Or open in Claude Code and paste CLAUDE_CODE_PROMPT.md as the initial prompt
```

## Project Summary

- **Stack:** .NET 8 (C#) + Angular 17 + SQL Server + Azure
- **Deployment:** Microsoft Azure SaaS (EU region)
- **Users:** Up to 170 (Mediolanum instance)
- **Frameworks covered:** L.262, L.272, CSRD, EU Taxonomy
- **Timeline:** ~15 weeks to GO-LIVE
- **Roles:** UACEF (compliance admin), Control Owner, Control Annex, Admin

## Architecture

```
Frontend (Angular 17)
    ↕ REST API
Backend (.NET 8 — Three-Tier: Presentation / BLL / DAL)
    ↕ Entity Framework 6
SQL Server + Azure Blob + Azure AD + Power BI Embedded
```
