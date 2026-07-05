# API List

All secured endpoints require `Authorization: Bearer <token>`.

## Authentication

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/auth/login` | Validate credentials and return signed token. Failed attempts are audited as `login_failed`. |
| POST | `/api/auth/logout` | Audit logout event |
| POST | `/api/auth/forgot-password` | Queue reset workflow stub |
| POST | `/api/auth/change-password` | Change password after verifying current password |
| GET | `/api/me` | Return current user and permissions |
| GET | `/api/bootstrap` | Return landing content, assets, role matrix, dropdowns, traceability |

## Core Modules (list + create)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/dashboard` | Executive Dashboard 1: 16 legacy KPI tiles (DB-backed via `kpi_targets`), 13 formula-driven KPIs, 10 charts, insights, filtered rows. Accepts filter query params (see below). |
| GET/POST | `/api/programs` | FHMS program list and creation |
| GET/POST | `/api/resources` | Resource list and creation |
| GET/POST | `/api/timesheets` | Timesheet list and submission |
| POST | `/api/timesheets/{id}/approve` | Lead approval |
| POST | `/api/timesheets/{id}/review` | Head review |
| GET/POST | `/api/design-status` | Weekly/monthly/quarterly/yearly design status list and creation |
| GET/POST | `/api/issues` | Issue tracker list and creation |
| POST | `/api/issues/{id}/comment` | Add issue comment |
| GET/POST | `/api/knowledge` | Knowledge bank list and creation |
| POST | `/api/knowledge/{id}/review` | Approve/reject a document (`{"status": "Approved" \| "Rejected" \| "Pending Review"}`) |
| POST | `/api/knowledge/{id}/view` | Increment a document's view counter |
| GET | `/api/plugins` | Plugin connector registry |

All list routes accept the same filter query params as the analytics routes below and return `{items, count}`.

## Analytics Routes (Dashboards 1-8)

Each returns `{kpis, insights, charts, ...raw filtered rows}`. Query params (all optional, combinable): `from`, `to` (ISO dates), `month` (`YYYY-MM`), `quarter` (`YYYY-Q#`), `year`, `oem`, `program`, `commodity`, `department`, `designer`, `status`, `priority`, `category`.

| Method | Path | Dashboard |
| --- | --- | --- |
| GET | `/api/dashboard` | 1 — Executive |
| GET | `/api/programs/analytics` | 2 — Program Management / FHMS |
| GET | `/api/timesheets/analytics` | 3 — Timesheet Tracking |
| GET | `/api/resources/analytics` | 4 — Resource / Software / Hardware / Seating |
| GET | `/api/design-status/analytics` | 5 — Design Status |
| GET | `/api/issues/analytics` | 6 — Issue Tracker |
| GET | `/api/knowledge/analytics` | 7 — Knowledge Bank |
| GET | `/api/admin/analytics` | 8 — Admin |

Formula definitions live in `analytics.py` and are documented in `docs/formula_documentation.md`.

## Admin

| Method | Path | Purpose |
| --- | --- | --- |
| GET/POST | `/api/admin/users` | User list and creation |
| GET/POST | `/api/admin/masters` | Master data list and creation |

## Delete (Admin only)

Every delete route requires the `admin:delete` permission, which only the Admin role's `{"*"}` permission set satisfies — every other role receives `403 Forbidden`. Matches the existing action-route convention (`.../approve`, `.../review`, `.../comment`).

| Method | Path |
| --- | --- |
| POST | `/api/programs/{id}/delete` |
| POST | `/api/resources/{id}/delete` |
| POST | `/api/timesheets/{id}/delete` |
| POST | `/api/issues/{id}/delete` |
| POST | `/api/knowledge/{id}/delete` |
| POST | `/api/design-status/{id}/delete` |
| POST | `/api/admin/users/{id}/delete` |
| POST | `/api/admin/masters/{id}/delete` |

## Reports

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/reports/{type}?format=json\|csv\|xlsx\|pdf` | Export a report. `type` is one of `program-health`, `timesheets`, `resources`, `issues`, `design-status`, `knowledge`, `licenses`. Accepts the same filter query params as the analytics routes. |

CSV and XLSX always work (XLSX is a hand-rolled stdlib-only writer, no external dependency). PDF requires the optional `reportlab` package and returns `501` with a clear error if it isn't installed — this only affects PDF, not CSV/XLSX.

## Notes on prior documentation drift

Earlier drafts of this document referenced a `tasks` table and `/api/tasks`, `/api/tasks/{id}/loopback` "Loop Engineering" API. That was never implemented in `server.py` and has been removed from the docs (see `docs/issue_log.md` ISS-025) rather than built, since it isn't part of the actual product requirement — "loopback engineering" in this project refers to the development *process* (requirement → issue → fix → retest → approval), tracked in `docs/issue_log.md`, not a runtime API.
