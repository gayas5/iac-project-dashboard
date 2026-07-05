# Database Schema

The scaffold uses SQLite for local portability. Production should migrate this model to PostgreSQL with migrations, backups, row-level audit trails, and connector-specific schemas.

## Tables

| Table | Purpose |
| --- | --- |
| `meta` | Single-row schema version marker driving the backup-and-reseed migration (see below) |
| `users` | Login identity, password hash, role, department, active status |
| `master_records` | Department, OEM, program, commodity, vendor, software, hardware, seating masters |
| `programs` | FHMS program tracking, award/utilized hours, billable/non-billable, plant support, outsourced, NVA, milestone, health |
| `program_milestones` | Per-program milestone list (planned/actual dates, status, sequence) — drives Program Progress % |
| `resources` | Per-designer headcount, shifts, competency, KRA/goals, contract house rates, license/software/hardware/seating text fields, availability |
| `software_licenses` | License inventory: seats total/used, expiry, status — drives License Utilization % and expiry alerts |
| `hardware_assets` | Hardware inventory: asset tag, type, status, assignment |
| `seating_allocations` | Seat inventory: zone, status (Occupied/Vacant), occupant — drives Seating Occupancy % |
| `contract_house_vendors` | Vendor roster: headcount, rate card |
| `kpi_targets` | Unifies two needs: (1) the 16 legacy PPT KPI tiles, now DB-backed/editable instead of hardcoded; (2) target values for formula-driven KPIs (e.g. knowledge "planned documents") |
| `design_status` | Weekly/monthly/quarterly/yearly status lines from the PPT, now including a terminal `Closed` status (needed for Design Maturity %) |
| `timesheets` | Designer daily tasks, NVA, leave, meetings, trainings, plant support, approval workflow |
| `issues` | Issue list, critical points, design review points, owner, priority, status, schedule, comments. `escalation` = who it's escalated to (unchanged meaning); auto-escalation *state* (Escalated/Warning/Delayed) is computed on read in `analytics.py`, never stored, to avoid conflating the two concepts |
| `knowledge_docs` | Searchable library metadata, now with `status` (Pending Review/Approved/Rejected approval workflow) and `views` (view/search counter) |
| `plugin_connectors` | Enterprise connector catalog and owners |
| `audit_logs` | Security and workflow audit events — also used for login activity trend and failed-login tracking (`action = 'login_failed'`), no separate table needed |

## Schema Migration

`server.py` stores `SCHEMA_VERSION` and compares it against `meta.schema_version` at startup. On mismatch, the existing database file is renamed to `data/iac_platform.db.bak-<timestamp>` (never deleted — copy+unlink with retry as a fallback if the rename is blocked by a file lock) and a fresh database is created and reseeded. This exists because `CREATE TABLE IF NOT EXISTS` cannot retrofit new columns onto an existing table, and the seed routine only tops up an empty database — see `docs/issue_log.md` ISS-026.

## Production Migration Notes

- Replace SQLite with PostgreSQL.
- Store secrets in a vault or platform secret manager.
- Add migration tooling such as Alembic or Prisma.
- Add foreign keys for users, programs, resources, documents, issues, milestones, licenses, hardware, and seating.
- Add indexes on `programs.code`, `timesheets.work_date`, `issues.status`, `issues.priority`, `issues.created_at`, `knowledge_docs.tags`, `knowledge_docs.status`, and `audit_logs.created_at`.
- Add file storage metadata for SharePoint, OneDrive, S3, Azure Blob, NAS, and local file server connectors.
- Add append-only audit records for every create/update/delete and approval transition (create/approve/review/comment/delete are already audited; production should also capture before/after field values).
