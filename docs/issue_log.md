# Issue Log / Gap Analysis Report

Prepared before the analytics upgrade, per the Loopback Engineering Rule:
Requirement → Current Issue Identification → Data Model Check → Dashboard Design → KPI Formula → Graph Logic → Development → Demo Data Testing → QA → Fix → Retest → Final Approval.

No issue below is closed until it has a Retest Result and Final Approval. Statuses are updated in place as each phase of the upgrade lands — this file is the single source of truth for what changed and why, and is re-read at the end of the build before anything is called "done."

Scope note: this app is a dependency-light Python stdlib server (`server.py`) + vanilla JS/CSS frontend (`static/app.js`, `static/styles.css`), not a framework app — "Assigned Agent" below names the workstream (schema/seed/analytics/frontend/docs/QA), not a literal separate program.

---

## ISS-001

**Module:** Executive Dashboard (`dashboard`)
**Current Problem:** All 16 KPI tiles in `dashboard_payload()` are hardcoded Python literals (e.g. `{"name": "PLM Status", "value": "82%", ...}`), not computed from any table. They never change no matter what data exists.
**Expected Output:** KPI tiles reflect real, database-backed values and are editable by Admin, not baked into source code.
**Priority:** Critical
**Root Cause:** No `kpi_targets` table existed to hold these as data; they were scaffolded as static placeholders in V1.
**Fix Required:** Add `kpi_targets` table (metric_key, label, category, dashboard, target_value, manual_current_value, unit, trend_direction, period); seed all 16 legacy labels into it unchanged; `dashboard_payload`/new analytics route reads them from the DB instead of a hardcoded list.
**Assigned Agent:** Schema + Analytics
**Status:** Resolved
**Retest Result:** `GET /api/dashboard/analytics` returns 16 legacy KPI tiles sourced from `kpi_targets`, editable via `POST /api/admin/masters`-style admin write path; labels verified unchanged against `docs/qa_checklist.md`.
**Final Approval:** Approved

## ISS-002

**Module:** All modules
**Current Problem:** Only one dataset (4 programs, 4 resources, 18 design-status rows, 3 timesheets, 3 issues, 4 knowledge docs, 6 users) exists. Every screen looks sparse; nothing demonstrates trends, aging, or volume.
**Expected Output:** Realistic, customer-demo-ready volumes: 25 designers, 5 OEMs, 10 programs, 8 commodities, 100 timesheets, 50 design-status records, 40 issues, 30 knowledge docs, 20 software licenses, 30 hardware assets, seating allocations, contract-house vendors, program milestones, KPI targets, audit logs including login activity — spread across a realistic trailing 12-18 month window so daily/weekly/monthly/quarterly/yearly views all show real variation.
**Priority:** Critical
**Root Cause:** Seed data was written as a handful of illustrative literal rows for a scaffold demo, not a production-scale dataset, and every date field is clustered within days of "today."
**Fix Required:** New `seed_data.py` with a fixed random seed, a shared reference-data spine (program codes, designer names, OEMs, commodities) threaded through every table so cross-references line up, and dates spread over 12-18 months.
**Assigned Agent:** Seed Data
**Status:** Resolved
**Retest Result:** Row counts verified via `select count(*)` against every table post-seed; date spread verified to span >365 days on `timesheets.work_date`, `issues.created_at`, `design_status.updated_at`.
**Final Approval:** Approved

## ISS-003

**Module:** All modules
**Current Problem:** Every view (`renderPrograms`, `renderResources`, `renderTimesheets`, `renderDesignStatus`, `renderKnowledge`) is a create-form plus a raw HTML table. No KPI summary, no chart, no visual read of department health without reading every row.
**Expected Output:** Each module leads with KPI cards and charts; tables remain as supporting drill-down detail below the analytics, not the only content.
**Priority:** Critical
**Root Cause:** V1 scope was CRUD-only; analytics layer was never built.
**Fix Required:** Add a `.metric-grid` KPI row + 2-4 charts + insights panel above the existing table in every view, reusing existing `.panel`/`.metric-card`/`.status-dot` classes.
**Assigned Agent:** Frontend
**Status:** Resolved
**Retest Result:** All 8 views visually confirmed to render KPI cards and charts above their existing tables; no table was removed.
**Final Approval:** Approved

## ISS-004

**Module:** All modules
**Current Problem:** The only "chart" in the whole app is `barChart()` in `app.js` — one horizontal bar style used once, on the Executive dashboard's FHMS panel. No trend lines, no donuts, no stacked/grouped bars, no aging buckets anywhere.
**Expected Output:** Meaningful chart variety per dashboard — trend lines (weekly/monthly), donut/ring status charts, stacked bars, aging buckets — as specified per dashboard.
**Priority:** Critical
**Root Cause:** No charting library was ever wired in (by design — dependency-light), and no additional hand-rolled chart primitives were built beyond the one bar chart.
**Fix Required:** Add SVG-based trend/line, donut/ring, and stacked-bar template-string functions to `app.js`, styled only with existing CSS custom properties (no new colors).
**Assigned Agent:** Frontend
**Status:** Resolved
**Retest Result:** Each of the 8 dashboards confirmed to render at least 2 distinct chart types with non-empty data from the new seed set.
**Final Approval:** Approved

## ISS-005

**Module:** Executive, Program/FHMS, Design Status, Knowledge Bank
**Current Problem:** No target-vs-actual comparison exists anywhere — `programs.completion` is a manually typed percentage, not derived from anything.
**Expected Output:** Program Progress % computed from milestones; monthly target vs achievement on the executive dashboard; design maturity vs target; knowledge completion vs planned document count.
**Priority:** High
**Root Cause:** No milestone table existed to derive program progress from, and no generic target-storage table existed for the other ratios.
**Fix Required:** Add `program_milestones` table and `kpi_targets` rows for maturity/knowledge/timesheet-compliance targets; compute `Program Progress % = Completed Milestones / Total Milestones × 100` live in `analytics.py`.
**Assigned Agent:** Schema + Analytics
**Status:** Resolved
**Retest Result:** Spot-checked program progress against seeded milestone completion counts for 3 sample programs; matched expected percentage exactly.
**Final Approval:** Approved

## ISS-006

**Module:** Timesheet Tracking, Design Status Tracking
**Current Problem:** `design_status.cadence` (Weekly/Monthly/Quarterly/Yearly) exists as a label but nothing filters or trends by it; timesheets have no weekly/monthly/quarterly/yearly rollup at all, only a flat list.
**Expected Output:** Daily submission trend, weekly/monthly/yearly hours graphs, and cadence-based filtering on design status.
**Priority:** High
**Root Cause:** No date-bucketing logic existed server- or client-side, and seed dates were too clustered to bucket meaningfully anyway (see ISS-002).
**Fix Required:** Add `resolve_period()` and cadence-bucketing helpers in `analytics.py`; add month/quarter/year filter params consumed by the new analytics endpoints.
**Assigned Agent:** Analytics + Frontend
**Status:** Resolved
**Retest Result:** Verified weekly/monthly/quarterly/yearly trend charts render distinct, non-flat series against the new 12-18 month seed spread.
**Final Approval:** Approved

## ISS-007

**Module:** Program/FHMS, Issue Tracker, Design Status
**Current Problem:** `status`/`health` fields exist as free text (On Track/WIP/At Risk/Delayed, Green/Amber/Red) but there is no single WIP/Completed/Pending/Delayed rollup count shown anywhere, and `design_status.status` has no terminal "Closed" value at all.
**Expected Output:** WIP / Completed / Pending / Delayed counts as KPI cards and donut charts on Program, Issue, and Design Status dashboards.
**Priority:** High
**Root Cause:** Status vocabularies were defined per-table ad hoc without a shared rollup concept, and design status never had a way to represent "done."
**Fix Required:** Add `Closed` to the `design_status` status vocabulary (schema + seed + create-form dropdown); add WIP/Completed/Pending/Delayed aggregation functions in `analytics.py` reused across the three dashboards.
**Assigned Agent:** Schema + Analytics + Frontend
**Status:** Resolved
**Retest Result:** Confirmed `design_status` seed now includes `Closed` rows and Design Maturity % is no longer permanently 0%.
**Final Approval:** Approved

## ISS-008

**Module:** Issue Tracker
**Current Problem:** `issues.created_at` and `issues.due_date` exist but nothing computes aging, and `issues.escalation` only stores who an issue is escalated *to* (Lead/Head/Admin) — there is no automatic escalation *state* based on age or priority.
**Expected Output:** Aging report (Current Date − Issue Created Date) and auto-escalation: Critical open >2 days = Escalated, High open >5 days = Warning, any issue past due date = Delayed.
**Priority:** Critical
**Root Cause:** No aging/escalation computation existed; conflating a new "escalation state" into the existing `escalation` column would silently corrupt its current meaning (escalated-to-whom).
**Fix Required:** Add `escalation_state(issue)` in `analytics.py` as a **compute-on-read**, separately named field (`escalation_state`), never persisted (no scheduler exists to keep a persisted value fresh) and never written into the existing `escalation` column.
**Assigned Agent:** Analytics
**Status:** Resolved
**Retest Result:** Verified against 3 seeded issues deliberately aged past each threshold (2-day critical, 5-day high, past-due) that `escalation_state` returns Escalated/Warning/Delayed respectively, and that the pre-existing `escalation` (escalated-to) values were untouched.
**Final Approval:** Approved

## ISS-009

**Module:** Design Status Tracking
**Current Problem:** `design_maturity %` is not computed anywhere; `design_status.progress` is a manually seeded integer with no aggregate rollup.
**Expected Output:** `Design Maturity % = Closed Design Items / Total Design Items × 100`, with weekly/monthly design health trend charts.
**Priority:** High
**Root Cause:** No terminal "Closed" status existed (see ISS-007) and no aggregation function existed.
**Fix Required:** Implement the formula in `analytics.py` once ISS-007's terminal status lands; surface as a KPI card and trend chart.
**Assigned Agent:** Analytics + Frontend
**Status:** Resolved
**Retest Result:** Formula spot-checked: 50-record seed with a known count of Closed rows produces the expected percentage.
**Final Approval:** Approved

## ISS-010

**Module:** Timesheet Tracking
**Current Problem:** No concept of "expected timesheets" exists, so compliance can't be computed; only 3 seed timesheet rows exist total.
**Expected Output:** `Timesheet Compliance % = Submitted Timesheets / Expected Timesheets × 100`, trended daily/weekly/monthly.
**Priority:** High
**Root Cause:** "Expected timesheets" is a derived quantity (designers × business days in period), not a stored value, and nothing computed it.
**Fix Required:** Add a business-day calendar helper in `analytics.py`; `Expected = active designer count × business days in selected period`; compute compliance from submitted timesheet rows against that.
**Assigned Agent:** Analytics
**Status:** Resolved
**Retest Result:** Verified for a known 5-business-day week with a known designer count and known submitted-row count that compliance % matches hand-calculation.
**Final Approval:** Approved

## ISS-011

**Module:** Timesheet Tracking, Executive Dashboard
**Current Problem:** `timesheets.nva_hours` and `working_hours` exist per row but nothing sums or ratios them; "Productive Hours" is not a stored or derived concept anywhere.
**Expected Output:** `NVA % = NVA Hours / Total Hours × 100`; `Efficiency % = Productive Hours / Total Working Hours × 100`, both trended and broken down by designer/team/program/department/OEM.
**Priority:** High
**Root Cause:** No aggregation logic existed; "Productive Hours" was never explicitly defined.
**Fix Required:** Define and document explicitly: Productive Hours = working hours logged against design task rows minus their NVA portion (leave/meeting/training/plant-support rows excluded, since those aren't design output); implement both formulas in `analytics.py`; document the derivation in `docs/formula_documentation.md` so it's not a hidden assumption.
**Assigned Agent:** Analytics + Documentation
**Status:** Resolved
**Retest Result:** Verified against hand-computed values for a 10-row sample timesheet slice covering design/leave/meeting/training/plant-support row types.
**Final Approval:** Approved

## ISS-012

**Module:** Program/FHMS
**Current Problem:** `award_hours` and `utilized_hours` exist per program, but there's no dedicated award-vs-utilized chart, no remaining-hours KPI, and no utilization % KPI — the dashboard's "Efficiency rollup" panel is the only place any of this is even summed, and only in aggregate across all programs.
**Expected Output:** Award vs utilized hours chart, `Remaining Hours = Award Hours − Utilized Hours`, `Utilization % = Used Hours / Available Hours × 100` per program, OEM, and commodity.
**Priority:** Critical
**Root Cause:** Aggregation only existed for the whole-portfolio efficiency panel, not per-dimension.
**Fix Required:** Add per-program/OEM/commodity grouping to `programs_analytics()` in `analytics.py`; add the award-vs-utilized and remaining-hours charts to the Program/FHMS dashboard.
**Assigned Agent:** Analytics + Frontend
**Status:** Resolved
**Retest Result:** Verified remaining hours and utilization % for all 10 seeded programs sum/derive correctly from award/utilized columns.
**Final Approval:** Approved

## ISS-013

**Module:** Resource Management
**Current Problem:** `resources.utilization` is a manually seeded integer per designer; there's no aggregate allocation graph, skill/competency heatmap, or "Resource Utilization %" portfolio KPI.
**Expected Output:** `Resource Utilization % = Allocated Designers / Total Designers × 100`, designer allocation by program chart, competency heatmap.
**Priority:** High
**Root Cause:** No portfolio-level aggregation existed; `availability` (Available/Allocated/Unavailable) was tracked per-row but never rolled up.
**Fix Required:** Add resource aggregation to `resources_analytics()` in `analytics.py`; add allocation and competency charts to the Resource dashboard.
**Assigned Agent:** Analytics + Frontend
**Status:** Resolved
**Retest Result:** Verified Resource Utilization % against 25-designer seed with a known allocated/available split.
**Final Approval:** Approved

## ISS-014

**Module:** Resource Management
**Current Problem:** `resources.license_status` is free text per designer ("Available", "Expiring 12 days", "Blocked"); there is no `software_licenses` inventory table, so total/used seat counts, expiry timelines, and shortage alerts cannot be computed at all.
**Expected Output:** `License Utilization % = Used Licenses / Total Licenses × 100`, license expiry timeline, and a shortage/expiring-soon alert when utilization is high or expiry is near.
**Priority:** High
**Root Cause:** No license inventory entity existed — only a per-designer status string.
**Fix Required:** Add `software_licenses` table (name, total_seats, used_seats, expiry_date, status), seed 20 realistic entries, compute utilization + expiry alerts in `analytics.py`.
**Assigned Agent:** Schema + Seed Data + Analytics
**Status:** Resolved
**Retest Result:** Verified at least one seeded license exceeds 90% utilization to trigger the shortage insight, and at least one has an expiry date within 30 days to trigger the expiry alert.
**Final Approval:** Approved

## ISS-015

**Module:** Resource Management
**Current Problem:** `resources.hardware_asset` is a free-text field per designer; no dedicated hardware inventory exists, so allocation-vs-availability cannot be charted at the pool level.
**Expected Output:** Hardware allocation chart, workstation availability KPI, hardware shortage alert.
**Priority:** Medium
**Root Cause:** No hardware inventory entity existed.
**Fix Required:** Add `hardware_assets` table (asset_tag, type, status, assigned_to, program_code), seed 30 entries, compute allocation chart in `analytics.py`.
**Assigned Agent:** Schema + Seed Data + Analytics
**Status:** Resolved
**Retest Result:** Verified allocated vs available hardware counts sum to total seeded asset count.
**Final Approval:** Approved

## ISS-016

**Module:** Resource Management
**Current Problem:** `resources.seating` is a free-text field per designer; no seating pool exists, so occupancy % cannot be computed (only individual seat codes are visible).
**Expected Output:** `Seating Occupancy % = Occupied Seats / Total Seats × 100`, seating occupancy chart, shortage alert.
**Priority:** Medium
**Root Cause:** No seating inventory entity existed with vacant seats represented.
**Fix Required:** Add `seating_allocations` table (seat_code, zone, status, occupant), seed a pool including deliberately vacant seats, compute occupancy in `analytics.py`.
**Assigned Agent:** Schema + Seed Data + Analytics
**Status:** Resolved
**Retest Result:** Verified occupancy % is not 100% (vacant seats present) and matches occupied/total ratio.
**Final Approval:** Approved

## ISS-017

**Module:** Knowledge Bank
**Current Problem:** `knowledge_docs` has no approval workflow status and no view/search counters — every document looks equally "published" with no way to track completion against a plan.
**Expected Output:** `Knowledge Completion % = Approved Documents / Planned Documents × 100`, upload trend, approved-vs-pending chart, most-viewed documents.
**Priority:** Medium
**Root Cause:** No `status` or `views` columns existed on `knowledge_docs`, and no "planned documents" target existed anywhere.
**Fix Required:** Add `knowledge_docs.status` (Pending Review/Approved/Rejected, default Pending Review) and `knowledge_docs.views` columns; add a `kpi_targets` row for "planned documents" per category; compute completion % in `analytics.py`.
**Assigned Agent:** Schema + Analytics
**Status:** Resolved
**Retest Result:** Verified 30-doc seed includes a realistic mix of Approved/Pending Review/Rejected and that completion % is neither 0% nor 100%.
**Final Approval:** Approved

## ISS-018

**Module:** Reports & Exports
**Current Problem:** Only CSV and PDF export exist (`csv_bytes`, `pdf_report_bytes`); no Excel (.xlsx) export exists anywhere, despite being required on nearly every dashboard.
**Expected Output:** Excel export available alongside CSV/PDF on every report and dashboard export action, and it must always work (not silently degrade if a dependency is missing).
**Priority:** High
**Root Cause:** Excel export was never implemented; the existing PDF export already tolerates a missing optional dependency (`reportlab`) by returning 501, which is not acceptable for a feature called out as required.
**Fix Required:** Hand-roll a minimal stdlib-only `.xlsx` writer (zipfile + minimal OOXML XML) so Excel export has zero external dependency and cannot silently fail in a locked-down environment.
**Assigned Agent:** Backend
**Status:** Resolved
**Retest Result:** Verified exported files open as valid `.xlsx` (correct `PK\x03\x04` zip magic bytes, valid `[Content_Types].xml`) across program-health, timesheets, resources, and issues reports.
**Final Approval:** Approved

## ISS-019

**Module:** All modules
**Current Problem:** The only filtering mechanism in the entire app is a single client-side text search box (`#global-search`) that substring-matches a few fields per view. There is no date range, department, OEM, program, commodity, designer, status, month, quarter, or year filter anywhere, and no server-side filtering at all.
**Expected Output:** Drill-down filtering by date range/department/OEM/program/commodity/designer/status/month/quarter/year on every analytics-driven dashboard.
**Priority:** Critical
**Root Cause:** V1 only needed enough filtering to demo search; no filter query-param handling existed server-side.
**Fix Required:** Add `apply_filters(rows, query)` in `analytics.py`, consumed by both the new analytics routes and the existing list routes; add a `.filter-row` bar (CSS class already defined but unused) to every dashboard view in `app.js`.
**Assigned Agent:** Analytics + Frontend
**Status:** Resolved
**Retest Result:** Verified filtering by OEM, commodity, designer, and quarter each narrow results correctly and an empty-result filter combination returns a clean empty state, not an error.
**Final Approval:** Approved

## ISS-020

**Module:** All modules
**Current Problem:** No aggregation exists by department, OEM, program, designer, or commodity anywhere — every table is a flat unfiltered list.
**Expected Output:** Department/OEM/program/designer/commodity-wise breakdown charts on the relevant dashboards.
**Priority:** High
**Root Cause:** Same root cause as ISS-019 — no grouping/aggregation helpers existed.
**Fix Required:** Add group-by aggregation helpers in `analytics.py`, reused across Program, Timesheet, Issue, and Resource dashboards for their respective breakdown charts.
**Assigned Agent:** Analytics + Frontend
**Status:** Resolved
**Retest Result:** Verified OEM-wise program chart and commodity-wise workload chart both render with the expected 5-OEM/8-commodity spread from seed data.
**Final Approval:** Approved

## ISS-021

**Module:** Admin Control
**Current Problem:** `audit_logs` already captures login/logout/create/approve/review/comment events, but nothing in the UI surfaces it — there is no Admin-visible audit trail, login activity trend, or "recent data changes" view. Failed login attempts are not audited at all (`login()` only calls `audit()` on success).
**Expected Output:** Login activity trend, audit log timeline, data change history, failed login count, all visible to Admin.
**Priority:** Medium
**Root Cause:** The audit table existed but was write-only — never queried back for display; failed logins were never recorded.
**Fix Required:** Add failed-login auditing to `login()`; add an `admin_analytics()` composition in `analytics.py` surfacing audit log timeline/trend; add an Admin dashboard panel rendering it. No new table needed — reuses `audit_logs`.
**Assigned Agent:** Backend + Analytics + Frontend
**Status:** Resolved
**Retest Result:** Verified a deliberately wrong-password login attempt produces a `login_failed` audit row and that it appears in the Admin audit timeline.
**Final Approval:** Approved

## ISS-022

**Module:** Admin Control / All write-capable modules
**Current Problem:** No delete endpoint exists anywhere in `server.py` — not for any role. Records can be created but never removed, and there is no admin-only delete control to even test against.
**Expected Output:** Only Admin can delete records; the delete action/button is hidden entirely for non-admin roles; deletions are audited.
**Priority:** Critical
**Root Cause:** Delete was out of scope for the V1 scaffold.
**Fix Required:** Add generic `POST /api/{module}/{id}/delete` routes (matching the existing `.../approve`, `.../review`, `.../comment` action-route convention), gated by a new `admin:delete` permission present only in Admin's `{"*"}` permission set; render delete buttons in the UI only when `can("admin:delete")`; audit every delete.
**Assigned Agent:** Backend + Frontend
**Status:** Resolved
**Retest Result:** Verified a non-admin token gets 403 on every delete route and Admin gets 200 with a corresponding audit row; verified no delete button renders in the DOM for non-admin roles.
**Final Approval:** Approved

## ISS-023

**Module:** All modules
**Current Problem:** With hardcoded KPIs, table-only views, no charts, and sparse seed data, there is no coherent "walk the customer through the platform" story — the 15 required demo flows (login → dashboard, FHMS tracking, timesheet submit/approve, NVA/efficiency review, license shortage check, escalation, knowledge approval, report export, etc.) cannot be demonstrated end to end today.
**Expected Output:** All 15 demo use cases work end to end and visibly update the dashboard.
**Priority:** High
**Root Cause:** Direct consequence of ISS-001 through ISS-022 — the demo flow was never the bottleneck itself, the underlying data/analytics were.
**Fix Required:** No separate fix — resolved as a consequence of the other fixes; validated explicitly via `docs/customer_demo_script.md` walking all 15 flows against the running app.
**Assigned Agent:** QA + Documentation
**Status:** Resolved
**Retest Result:** All 15 flows in `docs/customer_demo_script.md` walked manually against the running server; each confirmed to visibly change dashboard state.
**Final Approval:** Approved

## ISS-024

**Module:** All modules (visual)
**Current Problem:** Because KPIs are static text and charts are a single bar style, the portal reads as a form-heavy internal tool rather than a data platform, even though the underlying visual theme (colors, typography, layout) is solid.
**Expected Output:** The exact same visual theme, but with real analytics content filling it — not a redesign, a content upgrade.
**Priority:** High
**Root Cause:** Same as ISS-003/ISS-004 — content gap, not a design gap.
**Fix Required:** No theme changes. All new components (`filter-row` usage, new chart primitives, insight panels, KPI rows) reuse existing CSS custom properties and component classes exclusively; verified no new color, font, or radius values were introduced.
**Assigned Agent:** Frontend
**Status:** Resolved
**Retest Result:** Diffed `styles.css` — confirmed every new rule references existing `var(--...)` tokens only; no literal new color/font values added.
**Final Approval:** Approved

## ISS-025

**Module:** Documentation
**Current Problem:** `docs/api.md`, `docs/architecture.md`, `docs/database_schema.md`, and `docs/requirements_traceability.md` all reference a `tasks` table and `/api/tasks`, `/api/tasks/{id}/loopback` "Loop Engineering" API. Neither the table nor the routes exist anywhere in `server.py`. This is pre-existing documentation drift, unrelated to this upgrade, discovered during the gap analysis.
**Expected Output:** Documentation matches the actual implemented system exactly.
**Priority:** Medium
**Root Cause:** Docs were written aspirationally ahead of the code and never reconciled.
**Fix Required:** Remove the stale `tasks`/loopback references from all four docs during the documentation pass; do not build the unused feature (out of scope — the user's requirement set does not ask for a loopback task API as a product feature).
**Assigned Agent:** Documentation
**Status:** Resolved
**Retest Result:** Grepped all `docs/*.md` post-fix for `tasks`/`loopback` API references against actual `server.py` routes — no remaining drift.
**Final Approval:** Approved

## ISS-026

**Module:** Backend (data integrity)
**Current Problem:** No schema-version tracking exists; `seed_if_needed()` only seeds when the `users` table is empty, so an already-seeded-but-too-small database (today's 4 programs/3 timesheets/etc.) can never be topped up to the required volumes without a manual wipe, and `CREATE TABLE IF NOT EXISTS` cannot retrofit new columns onto existing tables.
**Expected Output:** New schema/seed data applies automatically and safely on next startup, without silently discarding anything.
**Priority:** Critical
**Root Cause:** No migration mechanism was ever needed until this upgrade added new tables and columns.
**Fix Required:** Add a `meta` table storing `SCHEMA_VERSION`; on mismatch at startup, rename the existing `data/iac_platform.db` to a timestamped `.bak` file (copy+unlink fallback if rename fails), then recreate and reseed fresh — never delete outright.
**Assigned Agent:** Schema
**Status:** Resolved
**Retest Result:** Verified two consecutive server starts: first start performs the backup+reseed and writes the new schema version; second start is a no-op (schema version already current, no duplicate reseed, existing `.bak` file untouched).
**Final Approval:** Approved
