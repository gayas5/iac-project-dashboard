# Requirements Traceability

## Source Inputs

- Public IAC Group site: visual and structural inspiration, automotive interiors positioning, technology, solutions, sustainability, company, suppliers, and careers language.
- `IAC_DIGITISATION_REQUIREMENT_29JUN26.pptx`: primary requirement source.
- Pasted enterprise plugins and AI services note: plugin-ready architecture and loopback engineering mandate.

## PPT Coverage

| Slide | Requirement | Implementation |
| --- | --- | --- |
| 1 | Digitisation, Design Dashboard, Program Management / FHMS, Resource Management, Timesheet Tracking, Knowledge Bank | Landing, sidebar modules, dashboard, FHMS, resources, timesheets, knowledge bank |
| 2 | Design department portal module list | `static/app.js` navigation and `server.py` bootstrap module registry |
| 3 | Resource / contract house / software / hardware / seating status | Resource Management, Admin masters, resource report exports |
| 4 | Award hours vs utilized hours, commodity/program/milestone/OEM/department, billable/non-billable, plant support, outsourced design work | Program schema, FHMS tables, charts, program health report |
| 5 | Program management hours status | Program Management / FHMS view and APIs |
| 6 | Issue tracker, critical points, design reviews, review points, hours, schedule calendar | Issue Tracker view, issue schema, schedule date, review hours, comments, escalation |
| 7 | Weekly/monthly/quarterly/yearly design status across commodities and programs | Design Status view and `design_status` table |
| 8 | Individual program commodity timeline, delayed report, org chart | FHMS timeline, delayed/issues report, `program_milestones`, Program Progress % |
| 9 | Individual timesheet, NVA and efficiency by person/team/program/department/OEM | Timesheet form, NVA/Efficiency % formulas (`analytics.timesheet_hour_breakdown`), designer/program breakdown charts, timesheet report |
| 10 | PLM, automation, digitisation, patent, POR, OPS, AI, 4DX WIGS, GPTW, leads, PO, MRF, resignation, Hoshin, NVA/efficiency, CSI | 16 KPI cards, now DB-backed via `kpi_targets` (editable, not hardcoded) |
| 11 | Design guidelines, best practices, standards, mistakes to avoid, training, manufacturing videos, CAD standards | Knowledge Bank categories, approval workflow (`status`), view tracking, Knowledge Completion % |
| 12 | Closing slide | Roadmap, `docs/issue_log.md` gap analysis, `docs/qa_checklist.md`, UAT completion workflow |

## Analytics Upgrade Coverage

| Requirement | Implementation |
| --- | --- |
| KPI cards, charts, target vs actual, WIP/completed/pending/delayed status on every module | `analytics.py` per-dashboard composition functions + `static/app.js` chart primitives (SVG line/donut/bar) built from existing CSS tokens |
| Daily/weekly/monthly/quarterly/yearly tracking | `analytics.trend_by_week` / `trend_by_month` + `resolve_period` filter parsing (`month`, `quarter`, `year` query params) |
| Design maturity, timesheet compliance, NVA/efficiency, resource/license/seating utilization formulas | `analytics.py` — see `docs/formula_documentation.md` for every formula and derivation decision |
| Issue aging report and auto-escalation | `analytics.aging_days` / `analytics.escalation_state`, compute-on-read, kept separate from the pre-existing `issues.escalation` (escalated-to) field |
| Demo database at production-representative volume | `seed_data.py` — 25 designers, 5 OEMs, 10 programs, 8 commodities, 100 timesheets, 50 design status records, 40 issues, 30 knowledge docs, 20 licenses, 30 hardware assets, seating, vendors, milestones, KPI targets, audit/login history |
| Excel/PDF export, drill-down filtering | `server.py` `xlsx_report_bytes` (stdlib-only), `pdf_report_bytes` (optional `reportlab`), `analytics.apply_filters` |
| Admin-only delete | `admin:delete` permission, generic `/api/{module}/{id}/delete` routes, delete controls hidden client-side for non-admins |
| Data science / insights agent | `analytics.generate_insights` — rule-based, deterministic, documented in `docs/architecture.md` AI Copilot Strategy |
| Issue log / gap analysis before development | `docs/issue_log.md` |

## Additional Pasted Requirements

| Requirement | Implementation |
| --- | --- |
| Authentication plugins: AD, Azure AD, Google SSO, Okta, LDAP, OAuth2, MFA, SSO, RBAC, audit | Connector registry plus local token/RBAC/audit baseline |
| Engineering software: CATIA, NX, Creo, SolidWorks, AutoCAD, Teamcenter, Windchill, ENOVIA, SAP PLM, Vault | Engineering Software and PLM plugin categories |
| AI copilot and supported models | AI Services connector plus architecture notes |
| Communication plugins | Communication connector category |
| File management plugins | File Management connector category and knowledge bank metadata |
| Project management plugins | Project Management connector category |
| BI plugins | Reporting & BI connector category |
| Database plugins | Database-ready schema documentation and migration roadmap |
| Workflow engines | Workflow Engine connector category |
| Loop Engineering Engine | Development-process discipline (Requirement → Issue → Fix → Retest → Approval), tracked in `docs/issue_log.md`, not a runtime API — see note below |
| Autonomous agent ecosystem | Plugin owners and roadmap agent list; `analytics.generate_insights` is the first working "data science agent" |
| 10,000+ users and global deployment | Roadmap calls for Postgres, reverse proxy, SSO, background jobs, and scaling gates |

**Note:** earlier drafts of this document described a `tasks` database table and `/api/tasks` / `/api/tasks/{id}/loopback` runtime API implementing "Loop Engineering" as a product feature. That was never built in `server.py` and has been removed from the documentation rather than implemented, since "Loop Engineering" in the actual requirement set is a development-process discipline, not a requested end-user feature — see `docs/issue_log.md` ISS-025.