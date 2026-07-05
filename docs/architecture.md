# Enterprise Architecture

## Communication Job

By the end, stakeholders should understand that DDMS is a secure, plugin-ready design operations platform because it connects the PPT modules into one auditable, analytics-driven system: dashboard, FHMS, resources, timesheets, design status, issues, knowledge, reports, admin.

## Architecture Overview

```mermaid
flowchart LR
  User[Design roles] --> Web[Static enterprise portal]
  Web --> API[Python HTTP API]
  API --> Auth[JWT-style token and RBAC]
  API --> Analytics[analytics.py: formulas, filters, insights]
  API --> DB[(SQLite local database)]
  API --> Reports[CSV, XLSX, and PDF report service]
  API --> Audit[Audit log]
  API --> Plugins[Plugin connector registry]
  Plugins --> SSO[Azure AD / Okta / LDAP]
  Plugins --> CAD[CATIA / NX / Creo / SolidWorks]
  Plugins --> PLM[Teamcenter / Windchill / ENOVIA / SAP PLM]
  Plugins --> AI[OpenAI / Claude / Gemini / Ollama]
  Plugins --> Workflow[Camunda / Temporal / Airflow]
  Plugins --> BI[Power BI / Tableau / Grafana]
```

## Runtime Layers

- **Presentation**: `static/index.html`, `static/styles.css`, `static/app.js` provide the landing website, app shell, KPI cards, charts (hand-rolled SVG line/donut/bar primitives — no charting library), filters, tables, forms, approvals, exports, and role-filtered navigation. The visual theme (colors, typography, layout, component classes) is unchanged from V1 — the analytics upgrade only adds content built from existing CSS custom properties and component classes.
- **API**: `server.py` exposes JSON, CSV, XLSX, and PDF endpoints. It uses only standard-library HTTP, SQLite, HMAC, CSV, and `zipfile` (for XLSX). PDF export uses the optional `reportlab` package and degrades to a clear `501` if it isn't installed; CSV and XLSX have no external dependency and always work.
- **Analytics**: `analytics.py` is a pure-function module (no I/O) that owns every KPI formula, filter, aging/escalation rule, and rule-based insight generator, composed per-dashboard (`executive_analytics`, `programs_analytics`, etc.). `server.py` fetches raw rows and hands them to `analytics.py`; nothing in `analytics.py` touches the database directly, so every formula is independently spot-checkable. See `docs/formula_documentation.md` for every formula.
- **Seed data**: `seed_data.py` is a standalone module (no dependency on `server.py`, to avoid any import cycle) that generates the customer-demo-ready dataset with a fixed random seed for reproducibility, spread across a trailing ~15 month window so daily/weekly/monthly/quarterly/yearly analytics have real variation to show.
- **Data**: SQLite tables model users, masters, programs, milestones, resources, licenses, hardware, seating, vendors, KPI targets, design status, timesheets, issues, knowledge documents, plugin connectors, and audit logs. See `docs/database_schema.md`.
- **Security**: signed JWT-style tokens, PBKDF2 password hashes, role-based permissions, session expiry, and audit events (including failed logins). Delete is Admin-only (`admin:delete` permission), enforced both server-side (403 for every other role) and client-side (delete controls are not rendered for non-admins).
- **Enterprise expansion**: the plugin connector registry is the control point for SSO, CAD/PLM, AI models, communication, file storage, project management, BI, databases, workflow engines, and product analytics.

## Roles

- Admin: complete control, user and master management, reports, audit, delete, and configuration.
- Head: design leadership, program/resource ownership, timesheet review, reports.
- Lead: program execution, timesheet approval, issues, knowledge review, reports.
- Designer: own timesheets, issue creation, knowledge search, program/resource visibility.
- HR: resource, shift, seating, people and timesheet reporting.
- Viewer: read-only leadership visibility.

## Plugin Strategy

Each plugin is represented as a connector record with category, name, status, capability, and owner. Production integration should use the same pattern:

1. Register connector metadata.
2. Add secure credential storage.
3. Implement a connector adapter.
4. Map connector events into audit logs.
5. Add role permissions and UI controls.
6. Add QA checks before enabling production use (see `docs/issue_log.md` for the loopback engineering process this project follows).

## AI Copilot Strategy

The scaffold reserves the AI Services plugin group for these agents: Chat Assistant, Engineering Assistant, Design Review Assistant, FHMS Assistant, Timesheet Assistant, Project Health Assistant, Knowledge Bank Assistant, Document Reader Assistant, Meeting Summary Assistant, Report Generator Assistant, Root Cause Analysis Assistant, and forecasting assistants. The rule-based insight generator in `analytics.py` (`generate_insights`) is the first, deterministic version of this: it studies computed KPIs and rows and surfaces plain-language risk callouts (award-hours-vs-milestone mismatches, compliance drops, overdue critical issues, license shortage, design maturity below target) without any model call.

No model key is embedded. Production should bind OpenAI, Claude, Gemini, DeepSeek, Llama, Mistral, or Ollama through secured provider adapters.
