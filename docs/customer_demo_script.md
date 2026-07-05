# Customer Demo Script

All 15 flows below use the seeded demo dataset (`seed_data.py`) and can be run start-to-finish against a freshly started server (`python server.py`, then `http://127.0.0.1:8765`). Each step names the exact screen and the visible change that proves the flow worked — this is the walkthrough for a live customer demo.

Seeded accounts (see `README.md` for the full table): `admin@iac.local` / `admin123`, `head@iac.local` / `head123`, `lead@iac.local` / `lead123`, `designer@iac.local` / `designer123`. Every other seeded designer shares the password documented in `README.md`.

## 1. Admin logs in and views the executive dashboard

Log in as `admin@iac.local`. Land on **Design Dashboard**. Point out: the 16-tile "Design Department KPI Cockpit" (DB-backed, editable — not hardcoded text), the "Executive Analytics" row of 13 formula-driven KPIs, the Insights & Alerts panel, and the 10-chart grid below it. Nothing here is blank.

## 2. Design Head checks department health

Log in as `head@iac.local`. On **Design Dashboard**, point at the "Department Health Score" tile in Executive Analytics — explain the weighted composite (see `docs/formula_documentation.md`). Use the filter bar to set OEM = "Global EV OEM" and show the KPI grid and charts recompute for that OEM only.

## 3. Program Manager tracks FHMS status

Log in as `lead@iac.local`, open **Program Management / FHMS**. Show the KPI row (Award/Utilized/Remaining Hours, Program Health Score, WIP/Completed/Delayed counts), the "Award vs Utilized Hours" chart, and "Program Progress %" per program (driven by `program_milestones`, not the manually typed `completion` field).

## 4. Designer submits a timesheet

Log in as `designer@iac.local` (or any seeded designer), open **Timesheet Tracking**, submit a new entry via the "Daily timesheet entry" form. Confirm the new row appears at the top of the approval table with `Lead: Pending`.

## 5. Lead approves the timesheet

Log in as `lead@iac.local`, open **Timesheet Tracking**, click "Lead approve" on the row from step 4. Confirm the row's Lead pill turns Approved and the status becomes "Lead Approved".

## 6. Head checks NVA and efficiency

Log in as `head@iac.local`, open **Timesheet Tracking**. Point at the "Efficiency %" and "NVA %" KPI tiles and the "Productive vs NVA" donut chart. Explain the derivation in `docs/formula_documentation.md` (Productive Hours excludes leave/meeting/training/plant-support rows).

## 7. Program Manager checks delayed milestones

Open **Program Management / FHMS** as `lead@iac.local`. Point at "Delayed Milestone Count" and the "Milestone Status" donut chart. Filter Status = "Delayed" to isolate at-risk programs (e.g. `FHMS-2402`, seeded as Delayed/Red).

## 8. Resource Manager checks license shortage

Log in as `hr@iac.local` (or Admin), open **Resource Management**. Point at "Software License Usage %" and the Insights panel — the seed data deliberately includes CATIA V5 and 3DEXPERIENCE above 90% utilization, so a shortage insight is always present. Scroll to "License expiry timeline" to show at least one license expiring within 30 days.

## 9. Lead checks design status progress

Open **Design Status Tracking** as `lead@iac.local`. Point at "Design Maturity %" and the "Design Maturity % by Commodity" chart. Filter Commodity = "Door Trim Systems" to show a single-commodity maturity view.

## 10. User creates an issue

As any Designer, open **Issue Tracker**, submit a new issue via "Create issue or design review point" with Priority = Critical and a Due Date in the past. Confirm it appears in the "Open" kanban column.

## 11. Critical issue escalates automatically

Still on **Issue Tracker**, point at the three seeded demo issues (titles containing "requires escalation", "review overdue", "past due date") — these are deliberately aged so the auto-escalation rules always have something to show: Critical > 2 days → **Escalated**, High > 5 days → **Warning**, past due date → **Delayed**. Point at the pill on each issue card and the "Aging Report" / "Escalation State" charts.

## 12. Knowledge document uploaded

As `designer@iac.local`, open **Knowledge Bank**, submit a document via "Upload-ready knowledge item". Confirm it appears in the grid with status "Pending Review".

## 13. Knowledge document approved

Log in as `lead@iac.local` (or Head/Admin), open **Knowledge Bank**, click "Approve" on the document from step 12. Confirm its status pill turns "Approved" and the "Approved vs Pending vs Rejected" chart and "Knowledge Completion %" KPI update.

## 14. Monthly report exported

Open **Reports & Exports** (any role with `reports:read`). Click "program-health Excel" — a valid `.xlsx` file downloads (stdlib-only writer, no external dependency, so this always works). Also demonstrate CSV and, if `reportlab` is installed, PDF.

## 15. Dashboard presented to customer

Return to **Design Dashboard** as Admin. Toggle the theme button to show dark mode still matches the same design language. Walk the filter bar (date range / OEM / commodity / status) to show the whole dashboard — KPIs, charts, insights — recomputing live, closing on the Insights & Alerts panel as the "so what" summary of the whole platform.

---

Each flow above visibly changes dashboard state, per the requirement. If any flow does not visibly change something on screen, treat it as an open item in `docs/issue_log.md`, not a documentation gap.
