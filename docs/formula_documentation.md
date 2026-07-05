# Formula Documentation

Every formula below is implemented in `analytics.py` as a small, independently testable pure function (no database access). This document exists so every number on every dashboard is traceable to a definition — nothing is a "magic" percentage.

## Shared conventions

- **`safe_pct(numerator, denominator)`** — every percentage formula routes through this helper. If the denominator is zero (e.g. a filter narrows a dashboard to zero rows), the result is `0.0`, not an error. This is why an empty-filtered dashboard shows clean zeros instead of a server error.
- **Dates** are compared as ISO `YYYY-MM-DD` strings/`date` objects; "today" is the server's local date at request time.
- **Status vocabulary**: `Green` / `Amber` / `Red` thresholds for a percentage KPI are `>= 85% = Green`, `>= 65% = Amber`, `< 65% = Red` (`analytics.health_from_pct`), applied consistently to every formula-driven KPI unless noted otherwise.

## Required formulas (implemented literally)

| Formula | Definition | Function |
| --- | --- | --- |
| Program Progress % | Completed Milestones / Total Milestones × 100 | `program_progress_pct` |
| Utilization % | Used Hours / Available Hours × 100 | `utilization_pct` |
| Remaining Hours | Award Hours − Utilized Hours | `remaining_hours` |
| Efficiency % | Productive Hours / Total Working Hours × 100 | `timesheet_hour_breakdown` (see derivation below) |
| NVA % | NVA Hours / Total Hours × 100 | `timesheet_hour_breakdown` |
| Timesheet Compliance % | Submitted Timesheets / Expected Timesheets × 100 | `timesheet_compliance_pct` (see derivation below) |
| Resource Utilization % | Allocated Designers / Total Designers × 100 | `resource_utilization_pct` |
| License Utilization % | Used Licenses / Total Licenses × 100 | `license_utilization_pct` |
| Seating Occupancy % | Occupied Seats / Total Seats × 100 | `seating_occupancy_pct` |
| Design Maturity % | Closed Design Items / Total Design Items × 100 | `design_maturity_pct` |
| Issue Closure % | Closed Issues / Total Issues × 100 | `issue_closure_pct` |
| Aging Days | Current Date − Issue Created Date | `aging_days` |
| Knowledge Completion % | Approved Documents / Planned Documents × 100 | `knowledge_completion_pct` |

## Derivation decisions (not specified literally by the requirement — decided and documented here)

### Productive Hours / Total Working Hours (Efficiency %)

The requirement gives the formula (`Efficiency % = Productive Hours / Total Working Hours × 100`) but not how to derive "Productive Hours" from a timesheet row. A timesheet row (`timesheets` table) is classified into exactly one bucket, in this priority order:

1. **Leave** — `leave_type` is set.
2. **Meeting** — `meeting_purpose` is set.
3. **Training** — `training` is set.
4. **Plant Support** — `plant_support_hours > 0`.
5. **Design** (everything else) — a genuine design task row, which may carry an `nva_hours` sub-amount (a non-value-add portion of that row's time).

From this:

- **Productive Hours** = sum of `(working_hours − nva_hours)` across *Design* rows only. Leave/Meeting/Training/Plant Support hours are excluded entirely — they aren't design output.
- **Total Working Hours** (the Efficiency % denominator) = sum of `working_hours` across *Design* rows only — the same scope as Productive Hours, so Efficiency % is "what fraction of on-the-clock design time was value-adding," not diluted by leave.
- **NVA %** uses a wider denominator: **Total Hours** = sum of `working_hours` across *every* row (Design + Leave + Meeting + Training + Plant Support), since NVA % is meant to describe the whole logged workload, not just design time.

This means Efficiency % and NVA % are not simply complements of each other — that's intentional; they answer different questions ("how good is my design time" vs. "how much of everything I logged was non-value-add").

### Expected Timesheets (Timesheet Compliance %)

"Expected Timesheets" is not a stored value — it's computed as **active designer count × business days in the selected period** (`business_days_between`, a Mon-Fri calendar count). If no explicit date range/period filter is applied, it defaults to the trailing 30 days so the KPI is always meaningful. This is deliberately *not* stored in `kpi_targets`, because it's a derived denominator that changes with the filter, not a fixed target a manager sets.

### Auto-escalation state vs. `issues.escalation`

The `issues` table already has an `escalation` column meaning "who this issue is escalated **to**" (Lead/Head/Admin/None) — a field the requester fills in manually. The new auto-escalation rules (Critical open > 2 days → Escalated; High open > 5 days → Warning; any issue past its due date → Delayed) are computed on every read as a **separate** `escalationState` field (`analytics.escalation_state`) and are never written back to the database. Two reasons: (1) writing it would silently redefine what the existing `escalation` column means, corrupting historical data entered under the old meaning; (2) this server has no background scheduler, so a persisted "state" would go stale the moment time passes without anyone re-saving the row — computing it fresh on every request is the only way it stays accurate.

### Department Health Score

Not specified by the requirement as a formula — defined here as a weighted average (`analytics.weighted_score`) of six sub-scores, each already a 0-100 percentage:

| Component | Weight |
| --- | --- |
| Program health index (% of programs with `health = Green`) | 25% |
| Resource Utilization % | 15% |
| Timesheet Compliance % | 15% |
| Issue Closure % | 15% |
| Design Maturity % | 15% |
| Knowledge Completion % | 15% |

Program health is weighted higher because it's the most direct signal of whether the department is delivering against its core mission (design programs), with the five operational metrics weighted equally underneath it.

### Legacy 16 KPI tiles (PLM Status, GPTW Status, Hoshin Status, etc.)

These 16 tiles come directly from the original requirement PPT. Only one of them (NVA/Efficiency) is derivable from data actually tracked elsewhere in this system (patents submitted, GPTW survey scores, PO backlogs, etc. aren't modeled anywhere in this schema). Rather than inventing fake formulas for the other 15, they're stored as manually-managed rows in `kpi_targets` (`category = 'legacy'`) with a `manual_current_value`, `target_value`, `trend_direction`, and `status` — editable via the Admin masters API instead of hardcoded in Python. This keeps every label from the original requirement visible and interactive without fabricating a calculation that doesn't correspond to any real tracked data.

## Insight rules (`analytics.generate_insights`)

Deterministic, rule-based (no ML/LLM call) — mirrors the example insights in the requirement:

| Condition | Insight |
| --- | --- |
| Program has used ≥80% of award hours but completion < 60% | "`{code}` has used `{pct}`% of award hours but completed only `{pct}`% of milestones." |
| This period's timesheet compliance < previous period's | "Timesheet compliance dropped from `{prev}`% to `{latest}`%..." |
| Any Critical issue's `escalationState` is Escalated/Delayed | "`{n}` critical issue(s) are overdue and need escalation." |
| A license's utilization ≥ 90% | "`{license}` license utilization is at `{pct}`%, license shortage risk exists." |
| A license expires within 30 days | "`{license}` license expires in `{n}` day(s) - renewal required." |
| A commodity's Design Maturity % is below its target (default 75%) | "Design maturity is `{pct}`% for `{commodity}`, below the `{target}`% monthly target." |
| Seating occupancy ≥ 95% | "Seating occupancy is `{pct}`% - seating shortage risk exists." |
| Any designer's utilization ≥ 95% | "`{n}` designer(s) are at or above 95% utilization - overload risk." |
| ≥15% of hardware assets are unavailable/in repair | "`{n}` hardware asset(s) are unavailable or in repair - allocation risk." |

Insights are sorted most-severe-first (Red, then Amber, then Green) before being returned to the UI.
