# Development Roadmap

## Phase 1 - Local Enterprise Scaffold

- Landing website and app shell.
- Auth, RBAC, users, masters, seeded data.
- Dashboard, FHMS, resources, design status, issues, timesheets, knowledge, reports, plugins.
- CSV and PDF report exports.
- Traceability and QA documentation.

## Phase 1.5 - Analytics Upgrade (this change)

- Gap analysis and issue log (`docs/issue_log.md`) covering every identified analytics/data gap.
- Expanded schema: milestones, software licenses, hardware assets, seating, contract-house vendors, KPI targets, schema-version-gated migration.
- Realistic demo dataset at production-representative volume (`seed_data.py`, fixed seed, ~15 month spread).
- Formula/filter/insight engine (`analytics.py`): all 13 required formulas, aging/auto-escalation, rule-based insight generation, date-range/dimension filtering.
- KPI cards, charts (SVG line/donut/bar), filters, and insights panels added to all 8 dashboards, built entirely from the existing CSS design system — no theme change.
- Admin-only delete across every CRUD module.
- Stdlib-only Excel (.xlsx) export alongside existing CSV/PDF.
- Formula documentation and customer demo script (`docs/formula_documentation.md`, `docs/customer_demo_script.md`).

## Phase 2 - Production Backend

- FastAPI or NestJS API.
- PostgreSQL schema and migrations.
- Full CRUD validation and pagination.
- File upload service.
- Audit event stream.
- Report scheduler.

## Phase 3 - Enterprise Integrations

- Azure AD / Okta / LDAP / Google SSO.
- SharePoint / OneDrive / S3 document storage.
- Teams / Outlook notifications.
- Jira / Azure DevOps issue synchronization.
- Power BI or Tableau publishing.
- CATIA, NX, Creo, SolidWorks, Teamcenter, Windchill, ENOVIA, and SAP PLM adapter design.

## Phase 4 - AI Engineering Copilot

- Knowledge Bank Assistant.
- Document Reader Assistant.
- FHMS Assistant.
- Design Review Assistant.
- Timesheet Assistant.
- Project Health Assistant.
- Report Generator Assistant.
- Delay, resource, and schedule prediction models.
- Ollama local fallback for offline engineering Q&A.

## Phase 5 - Global Scale

- Multi-department and multi-OEM tenancy.
- 10,000+ user capacity testing.
- Mobile, PWA, and desktop/Electron options.
- Digital twin, manufacturing analytics, Industry 4.0, IoT, ERP, SAP, and MES expansion.