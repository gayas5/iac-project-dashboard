# IAC Design Department Digitisation Platform

Enterprise portal scaffold for the Design Dashboard, Program Management / FHMS, Resource Management, Timesheet Tracking, Knowledge Bank, Issue Tracking, Reports, Admin Control, plugin integrations, and loopback engineering.

The platform is inspired by the public IAC Group site and the requirement deck `IAC_DIGITISATION_REQUIREMENT_29JUN26.pptx`. It is intentionally dependency-light so the first version can run locally without npm or pip installation.

## Quick Start

```powershell
cd "\\INBANDC01\DFSCommon$\04_PROJECT\EDA_UDT\IAC Project Dashboard"
python server.py
```

Open `http://127.0.0.1:8765`.

Seeded accounts:

| Role | Email | Password |
| --- | --- | --- |
| Admin | admin@iac.local | admin123 |
| Head | head@iac.local | head123 |
| Lead | lead@iac.local | lead123 |
| Designer | designer@iac.local | designer123 |
| HR | hr@iac.local | hr123 |
| Viewer | viewer@iac.local | viewer123 |

25 designers are seeded in total (headcount required for resource/utilization analytics). Besides `designer@iac.local` above, every other seeded designer account (Ravi Kumar, Meera Shah, Priya Nair, ... see `seed_data.py` `DESIGNER_NAMES`) logs in with email `firstname.lastname@iac.local` and the shared demo password **`Designer@123`**.

## What Is Included

- IAC-style landing website with Technology, Solutions, sustainability/innovation, contact/footer-inspired structure, and official public IAC image references.
- Token-based authentication, password change/reset workflow stub, logout, session expiry, roles, permissions, and audit logging (including failed-login tracking).
- Admin panel for users and masters, plus Admin-only delete across every module.
- Power BI-style analytics on all 8 core modules: KPI cards, charts (SVG line/donut/bar, no external charting library), target-vs-actual, WIP/completed/pending/delayed status, date-range and dimension filters, and a rule-based insights/alerts engine, built entirely from the existing IAC visual theme (see `docs/issue_log.md` for the gap analysis and `docs/formula_documentation.md` for every formula).
- Design dashboard with the original 16 PPT KPI tiles (now database-backed and editable, not hardcoded) plus 13 new formula-driven executive KPIs.
- FHMS program management with milestone-driven Program Progress %, award/utilized/remaining hours, billable/non-billable, plant support, outsourced hours, NVA, timelines, and delayed report exports.
- Resource management for headcount, shifts, competency, KRA, contract house rates, plus dedicated software license, hardware asset, and seating inventories with utilization/occupancy/expiry analytics.
- Design status tracking for all PPT status lines across weekly, monthly, quarterly, and yearly cadences, with Design Maturity %.
- Issue tracker with aging report and automatic escalation (Critical open more than 2 days, High open more than 5 days, past due date).
- Timesheet tracking with PPT dropdowns, NVA, leave, meetings, trainings, plant support, lead approval, head review, Efficiency %, and Timesheet Compliance %.
- Knowledge bank with an approval workflow (Pending Review / Approved / Rejected), view tracking, and Knowledge Completion %.
- CSV, Excel (.xlsx, stdlib-only, always works), and PDF (optional `reportlab`) report exports.
- Realistic demo dataset: 25 designers, 5 OEMs, 10 programs, 8 commodities, 100 timesheets, 50 design status records, 40 issues, 30 knowledge docs, 20 software licenses, 30 hardware assets, seating, contract-house vendors, milestones, KPI targets, and months of audit/login history (`seed_data.py`, fixed random seed).
- Plugin-ready architecture for SSO, CAD, PLM, AI services, Teams/Slack, file storage, Jira/Azure DevOps, BI, databases, workflow engines, and Amplitude telemetry.

## Project Layout

```text
server.py                 # Dependency-light backend, SQLite schema, migration, routing, auth, CSV/XLSX/PDF exports
analytics.py               # Pure-function formulas, filters, escalation rules, insights, per-dashboard composition
seed_data.py                # Customer-demo-ready seed data generator (fixed random seed)
static/index.html         # Landing page, login dialog, portal shell
static/styles.css         # IAC-inspired enterprise design system (unchanged theme; analytics UI reuses existing tokens)
static/app.js             # Client-side app logic, chart primitives, modules, forms, filters, exports, approvals
docs/issue_log.md         # Gap analysis / issue log (loopback engineering record)
docs/formula_documentation.md
docs/customer_demo_script.md
docs/architecture.md      # Enterprise architecture
docs/requirements_traceability.md
docs/api.md
docs/database_schema.md
docs/deployment.md
docs/qa_checklist.md
docs/roadmap.md
tests/smoke_test.py       # Hermetic smoke test for auth, analytics, RBAC, exports, delete permissions
```

## Configuration

| Environment Variable | Default | Purpose |
| --- | --- | --- |
| `DDMS_HOST` | `127.0.0.1` | Bind address |
| `DDMS_PORT` | `8765` | HTTP port |
| `DDMS_SECRET` | development value | Token signing secret. Change for every non-local deployment. |
| `DDMS_DATA_DIR` | `<project>/data` | Where the SQLite database lives. Useful for running an isolated instance (e.g. tests) without touching the shared dev database. |

## Schema Migration

`server.py` tracks a schema version. If the on-disk database doesn't match, it is renamed to `data/iac_platform.db.bak-<timestamp>` (never deleted) and a fresh database is created and reseeded automatically on next startup, no manual migration step needed. See `docs/database_schema.md`.

## Validation

Run:

```powershell
python tests\smoke_test.py
```

The smoke test runs against an isolated temporary data directory (via `DDMS_DATA_DIR`) so it never conflicts with a running dev server. It starts the server, logs in, verifies every analytics endpoint, the auto-escalation demo rows, filter behavior, CSV/XLSX/PDF exports, Admin-only delete RBAC, failed-login auditing, and the design-status/knowledge-review workflows.