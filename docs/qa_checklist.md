# QA Checklist

## Requirement Validation

- Confirm every PPT slide maps to a module, screen, API, or report.
- Confirm all 16 legacy design dashboard KPI labels are present (now sourced from `kpi_targets`, not hardcoded).
- Confirm the 13 new formula-driven executive KPIs are present and non-zero against seed data.
- Confirm FHMS includes OEM, commodity, milestone, department, award hours, utilized hours, billable, non-billable, plant support, outsourced, leave, NVA, weekly hours, program progress %, remaining hours, and delayed reports.
- Confirm timesheet dropdowns include all requested activity, NVA, leave, training, and meeting options.
- Confirm Knowledge Bank categories match the PPT, plus the approval workflow (Pending Review/Approved/Rejected) and view counter.
- Confirm plugin categories match the enterprise plugin note.
- Confirm `docs/issue_log.md` covers every gap identified in the requirement and each issue has a Retest Result and Final Approval before being called resolved.

## Functional QA

- Login works for Admin, Head, Lead, Designer, HR, Viewer, and every seeded Designer account (shared demo password documented in `README.md`).
- Failed login attempts are audited (`login_failed`) and surfaced in the Admin "Failed Login Count" KPI.
- Logout clears local token.
- Forgot password returns a reset workflow ticket.
- Change password rejects wrong current password and short new password.
- Role navigation only shows allowed modules.
- Admin can create users and masters.
- Program, resource, issue, timesheet, knowledge, and design-status creation all work (design-status previously had no create form — now added).
- Lead approval and Head review update timesheet state.
- Knowledge review (Approve/Reject) updates document status and reflects in Knowledge Completion %.
- Every dashboard's filter bar (date range, OEM, commodity, department, designer, status, priority, month/quarter/year) narrows both the KPI/chart payload and the underlying table, and an empty-result filter combination returns a clean empty state instead of an error.
- CSV, XLSX, and PDF reports download; XLSX always succeeds (no external dependency); PDF returns a clear `501` if `reportlab` isn't installed (does not block CSV/XLSX).
- Global search filters visible rows/cards on top of server-side filters.
- Admin-only delete: every delete route rejects non-admin tokens with `403` and accepts Admin with `200`; delete buttons are not rendered in the DOM for non-admin roles.
- Auto-escalation: a Critical issue open more than 2 days shows "Escalated", a High issue open more than 5 days shows "Warning", any issue past its due date shows "Delayed" — verified against the three deliberately-aged seed issues.

## Visual QA

- Landing page loads official IAC-hosted logo and automotive imagery when internet is available.
- Layout remains readable on desktop and mobile widths, including the new filter bars and chart grids (verified responsive breakpoints in `styles.css`).
- Text does not overflow buttons, cards, tables, charts, or forms.
- Status colors are legible in light and dark modes (all new components reuse existing `--green/--amber/--red/--blue` tokens — no new colors introduced).
- Tables scroll horizontally on small screens.
- No dashboard is blank: every KPI grid, chart, and table renders non-empty content against the seed dataset.
- Theme, header style, sidebar, card style, and typography are pixel-identical to the pre-upgrade version — only content was added.

## Security QA

- Secured APIs reject missing or invalid tokens.
- Tokens expire.
- Passwords are stored as PBKDF2 hashes.
- Admin-only operations (including all new delete routes) reject non-admin roles.
- Audit log captures login, login_failed, logout, create, approve, review, comment, and delete actions, and is visible on the Admin dashboard's audit timeline and data change history panels.

## UAT Exit Criteria

- Requirement satisfied.
- QA passed.
- Validation passed.
- User acceptance passed.
- Documentation completed (including `docs/formula_documentation.md` and `docs/customer_demo_script.md`).
- No task is marked complete without loopback closure evidence in `docs/issue_log.md`.
- All 15 customer demo flows in `docs/customer_demo_script.md` walk end-to-end against the running app.
