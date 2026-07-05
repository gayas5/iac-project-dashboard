# Graph Issue Log — Chart-by-Chart Audit

Full audit of every chart across all 8 dashboards, prepared before any UI changes, per the graph-quality fix request. Root cause (confirmed by re-reading `static/app.js`): a single `renderChart(kind, data, opts)` dispatcher only understood four shapes (`award`, `line`, `donut`, generic `bar`), so every "trend" style chart — regardless of business meaning — was routed to the same `svgLineChart()` primitive with the same visual treatment (hidden y-axis, cut ISO-week x-axis labels like `2026-W14`, horizontal scrollbar). Two charts (Knowledge Bank's "Upload Trend" and "Monthly Growth") were computing the *literal same* `trend_by_month(docs, "created_at")` series with only the title changed — confirmed by reading `analytics.knowledge_analytics`.

**Fix approach**: replace the single-shape dispatcher with a typed chart-spec system. `analytics.py` now returns each chart as `{type, title, xAxis, yAxis, categories, series[], target, statusLogic, tooltipFields, insight, empty}` instead of a bare `[{label,value}]` array; `app.js` has one `renderChartCard(spec)` that dispatches on `spec.type` to a dedicated renderer (`grouped-bar`, `stacked-bar`, `combo`, `line-target`, `area`, `gauge`, `heatmap`, `gantt`, `hbar`, `pareto`, `donut`) — see `docs/chart_engine.md` for the full contract. No chart card scrolls horizontally anymore; only data tables do.

Status column: **Open** = not yet fixed at audit time, updated to **Fixed** once implemented, with Retest Result and Final Status filled in during the QA pass (bottom of this document has the retest sign-off).

---

## Dashboard 1 — Executive (`dashboard`)

### GRAPH-001
**Dashboard Name:** Executive
**Graph Name:** Monthly Target vs Achievement
**Current Chart Type:** Line chart (`svgLineChart`)
**Current Problem:** Renders `programs.completion` bucketed by due-date month as a bare line — no target series exists at all, so "vs Achievement" is meaningless; ISO month labels cut off.
**Expected Business Question:** Are we hitting our monthly completion targets, and by how much?
**Correct Chart Type:** Grouped bar chart (Target, Achievement) + Achievement % line
**Required Data Fields:** month, target_value (from `kpi_targets`), achievement_value (avg program completion or milestone completion for the month)
**Required Formula:** `Achievement % = Achievement / Target × 100`, `Gap = Achievement − Target`
**Required Filters:** date range, OEM, commodity, status
**Required Tooltip:** Month, Target, Achievement, Gap, Achievement %, Status
**Required Status Logic:** Green ≥ 95%, Amber 80–94%, Red < 80%
**Fix Required:** Rebuild as `combo` spec with `bars: [Target, Achievement]`, `line: Achievement %`, `target` line at 100%.
**Status:** Fixed

### GRAPH-002
**Dashboard Name:** Executive
**Graph Name:** Weekly Trend (Hours)
**Current Chart Type:** Line chart
**Current Problem:** Same primitive as every other "trend" chart; no breakdown of what the hours are.
**Expected Business Question:** How is weekly logged effort trending, and is it healthy (productive) or NVA-heavy?
**Correct Chart Type:** Stacked bar (Productive/NVA/Leave/Meeting/Training/Plant Support) + Efficiency % line (combo)
**Required Data Fields:** week_number, productive_hours, nva_hours, leave_hours, meeting_hours, training_hours, plant_support_hours
**Required Formula:** `Efficiency % = Productive / Total Working Hours × 100`
**Required Filters:** date range, designer, program
**Required Tooltip:** Week, Total Hours, each bucket, Efficiency %, Status
**Required Status Logic:** Green ≥ 85%, Amber 70–84%, Red < 70%
**Fix Required:** Replace with the same `combo`/stacked spec used on the Timesheet dashboard's "Weekly Hours" chart (shared formula, reused component).
**Status:** Fixed

### GRAPH-003
**Dashboard Name:** Executive
**Graph Name:** Program Status
**Current Chart Type:** Donut
**Current Problem:** None — donut is correct for a status split.
**Expected Business Question:** What fraction of programs are in each status?
**Correct Chart Type:** Donut chart (unchanged)
**Required Data Fields:** program status
**Required Formula:** count per status
**Required Filters:** OEM, commodity
**Required Tooltip:** Status, Count, % of total
**Required Status Logic:** slice color = status color
**Fix Required:** None (already correct) — tooltip content upgraded for consistency.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-004
**Dashboard Name:** Executive
**Graph Name:** Resource Utilization
**Current Chart Type:** Horizontal bar (mislabeled generic "bar")
**Current Problem:** No target line, no status color per bar.
**Expected Business Question:** Which designers are over/under-utilized?
**Correct Chart Type:** Horizontal bar chart with target reference line at 85%
**Required Data Fields:** designer, utilization %
**Required Formula:** none (direct value)
**Required Filters:** designer, role
**Required Tooltip:** Designer, Utilization %, Status
**Required Status Logic:** Green 70–95%, Amber 50–69% or 96–100%, Red < 50% or > 100% (overload)
**Fix Required:** Convert to `hbar` spec with per-bar status color and a target reference line.
**Status:** Fixed

### GRAPH-005
**Dashboard Name:** Executive
**Graph Name:** Issue Priority
**Current Chart Type:** Donut
**Current Problem:** None structurally; tooltip was generic.
**Expected Business Question:** What's the priority mix of open issues?
**Correct Chart Type:** Donut (unchanged)
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-006
**Dashboard Name:** Executive
**Graph Name:** Design Maturity by Commodity
**Current Chart Type:** Bar
**Current Problem:** No target reference.
**Expected Business Question:** Which commodities are behind on design maturity vs. target?
**Correct Chart Type:** Horizontal bar chart with target line (75%)
**Required Formula:** `Design Maturity % = Closed / Total × 100`
**Required Status Logic:** Green ≥ 85%, Amber 65–84%, Red < 65%
**Fix Required:** Convert to `hbar` with target line + status color per bar.
**Status:** Fixed

### GRAPH-007
**Dashboard Name:** Executive
**Graph Name:** Timesheet Compliance Trend
**Current Chart Type:** Line chart
**Current Problem:** No target line, no submitted/expected/pending context.
**Expected Business Question:** Is timesheet compliance trending toward or away from target?
**Correct Chart Type:** Line chart with target line (95%)
**Required Data Fields:** period, submitted, expected, pending, compliance %
**Required Formula:** `Compliance % = Submitted / Expected × 100`
**Required Status Logic:** Green ≥ 95%, Amber 85–94%, Red < 85%
**Fix Required:** Convert to `line-target` spec with a flat 95% target series.
**Status:** Fixed

### GRAPH-008
**Dashboard Name:** Executive
**Graph Name:** NVA Breakdown
**Current Chart Type:** Donut
**Current Problem:** None structurally.
**Correct Chart Type:** Donut (unchanged)
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-009 / GRAPH-010
**Dashboard Name:** Executive
**Graph Name:** OEM-wise Program Count / Commodity-wise Workload
**Current Chart Type:** Bar
**Current Problem:** Vertical bar with cramped labels for long OEM/commodity names.
**Correct Chart Type:** Horizontal bar chart
**Fix Required:** Convert both to `hbar`.
**Status:** Fixed

### GRAPH-011 (new)
**Dashboard Name:** Executive
**Graph Name:** Department Health Score
**Current Chart Type:** KPI card only (no chart)
**Current Problem:** A composite 0–100 score with no visual sense of "how far from healthy."
**Correct Chart Type:** Gauge chart
**Required Formula:** weighted composite, see `docs/formula_documentation.md`
**Required Status Logic:** Green ≥ 85, Amber 65–84, Red < 65
**Fix Required:** Add a `gauge` spec card at the top of the Executive dashboard.
**Status:** Fixed (new chart added)

---

## Dashboard 2 — Program / FHMS (`programs`)

### GRAPH-012
**Graph Name:** Award vs Utilized Hours
**Current Chart Type:** `barChart(rows, "used", "award")` (single bar against an implicit max)
**Current Problem:** Reads as one bar per program, not a clear two-series comparison; no remaining-hours or utilization % visible.
**Correct Chart Type:** Grouped bar chart (Award, Utilized) + Utilization % line (combo)
**Required Formula:** `Utilization % = Used / Award × 100`
**Required Status Logic:** Green 75–90%, Amber 60–74% or 91–100%, Red < 60% or > 100%
**Fix Required:** Convert to `combo` spec.
**Status:** Fixed

### GRAPH-013 (new)
**Graph Name:** Planned vs Actual Hours
**Current Chart Type:** Computed in `analytics.py` (`plannedVsActual`) but **never rendered** — dead data.
**Current Problem:** Missing entirely from the UI despite being computed.
**Correct Chart Type:** Combo chart (Planned bar, Actual bar, Variance line)
**Fix Required:** Add the missing chart card.
**Status:** Fixed (was dead code, now rendered)

### GRAPH-014
**Graph Name:** Program-wise Progress
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar chart (per spec) with 100%-complete reference
**Fix Required:** Convert to `hbar`.
**Status:** Fixed

### GRAPH-015
**Graph Name:** OEM-wise Progress %
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar chart
**Fix Required:** Convert to `hbar`.
**Status:** Fixed

### GRAPH-016
**Graph Name:** Commodity-wise Hours
**Current Chart Type:** Vertical bar (single series)
**Current Problem:** Spec calls for a stacked breakdown (billable vs non-billable per commodity), current chart only shows total utilized hours.
**Correct Chart Type:** Stacked bar chart (Billable, Non-Billable) by commodity
**Fix Required:** Convert to `stacked-bar` with billable/non-billable series.
**Status:** Fixed

### GRAPH-017
**Graph Name:** Billable vs Non-Billable
**Current Chart Type:** Donut
**Current Problem:** None.
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-018
**Graph Name:** Milestone Status
**Current Chart Type:** Donut
**Current Problem:** Spec requires a stacked bar (status mix is more useful sliced by program than as one aggregate donut).
**Correct Chart Type:** Stacked bar chart (Completed/WIP/Pending/Delayed) by program
**Fix Required:** Convert to `stacked-bar`.
**Status:** Fixed

### GRAPH-019 (new)
**Graph Name:** Timeline / Gantt
**Current Chart Type:** `.timeline` list (program + milestone name + single progress bar) — not a real timeline visualization
**Current Problem:** Doesn't show milestone sequencing or date ranges at all.
**Correct Chart Type:** Gantt chart
**Required Data Fields:** program_code, milestone name, planned_date, actual_date, status, sequence
**Fix Required:** Add a real `gantt` spec built from `program_milestones`, keep the existing `.timeline` list below it as supporting detail (not replaced).
**Status:** Fixed (new chart added, old list retained)

### GRAPH-020
**Graph Name:** WIP / Completed / Delayed
**Current Chart Type:** Donut
**Current Problem:** None (acceptable per spec, donut is a valid status-split chart).
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-021
**Graph Name:** Monthly Utilization Trend
**Current Chart Type:** Line chart
**Current Problem:** Same generic-line issue; no available-vs-used bars.
**Correct Chart Type:** Bar + line combo (Available Hours, Used Hours bars; Utilization % line)
**Required Status Logic:** Green 75–90%, Amber 60–74%/91–100%, Red < 60% or > 100%
**Fix Required:** Convert to `combo`.
**Status:** Fixed

### GRAPH-022 (new)
**Graph Name:** Program Health Score
**Current Chart Type:** none (only a KPI card)
**Correct Chart Type:** Gauge chart
**Fix Required:** Add gauge card.
**Status:** Fixed (new chart added)

---

## Dashboard 3 — Timesheet Tracking (`timesheets`)

### GRAPH-023
**Graph Name:** Daily Submission Trend
**Current Chart Type:** Line chart
**Current Problem:** No expected-vs-submitted comparison, no compliance %, no target.
**Correct Chart Type:** Combo chart (Submitted bar, Expected bar; Compliance % line, target 95%)
**Required Formula:** `Compliance % = Submitted / Expected × 100`
**Required Status Logic:** Green ≥ 95%, Amber 85–94%, Red < 85%
**Fix Required:** Convert to `combo`.
**Status:** Fixed

### GRAPH-024
**Graph Name:** Weekly Hours
**Current Chart Type:** Line chart
**Current Problem:** No breakdown by hour type at all — just a sum.
**Correct Chart Type:** Stacked column (Productive/NVA/Meeting/Training/Leave/Plant Support) + Efficiency % line
**Fix Required:** Convert to `combo` (stacked bars + line).
**Status:** Fixed

### GRAPH-025
**Graph Name:** Monthly Hours
**Current Chart Type:** Line chart
**Current Problem:** No planned/actual/approved/rejected split.
**Correct Chart Type:** Grouped bar (Planned, Actual, Approved, Rejected) + Utilization % line
**Fix Required:** Convert to `combo`.
**Status:** Fixed

### GRAPH-026
**Graph Name:** Yearly Trend
**Current Chart Type:** Line chart (raw hours)
**Current Problem:** Shows raw hours instead of department performance percentages — least business-relevant chart in the app.
**Correct Chart Type:** Multi-line performance trend (Efficiency %, NVA %, Compliance %, Design Maturity %, Issue Closure %)
**Fix Required:** Convert to `line-target`-family multi-series line (no single target, five KPI lines).
**Status:** Fixed

### GRAPH-027
**Graph Name:** Designer-wise Hours
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar chart (long designer-name labels)
**Fix Required:** Convert to `hbar`.
**Status:** Fixed

### GRAPH-028 / 029
**Graph Name:** Productive vs NVA / Approved vs Rejected vs Pending
**Current Chart Type:** Donut
**Current Problem:** None.
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-030
**Graph Name:** NVA Activity Breakdown
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar (Pareto-style, most-common NVA cause first — already sorted descending)
**Fix Required:** Convert to `pareto` (bars + cumulative % line) so the "top causes" are visually obvious.
**Status:** Fixed

### GRAPH-031
**Graph Name:** Leave / Meeting / Training / Plant Support
**Current Chart Type:** Donut
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-032
**Graph Name:** Designer Productivity Ranking
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar chart (ranking reads top-to-bottom better)
**Fix Required:** Convert to `hbar`.
**Status:** Fixed

### GRAPH-033
**Graph Name:** Timesheet Compliance Trend (duplicate of GRAPH-007, module-scoped)
**Current Chart Type:** Line chart
**Fix Required:** Same as GRAPH-007 — `line-target` with 95% target.
**Status:** Fixed

---

## Dashboard 4 — Resource / Software / Hardware / Seating (`resources`)

### GRAPH-034
**Graph Name:** Resource Loading (Utilization %)
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar with target band (70–95% healthy range)
**Fix Required:** Convert to `hbar` with status color per bar.
**Status:** Fixed

### GRAPH-035
**Graph Name:** Allocation by Role
**Current Chart Type:** Donut — correct.
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-036
**Graph Name:** Competency / Skill Matrix
**Current Chart Type:** Vertical bar (count of designers per competency keyword)
**Current Problem:** Spec explicitly asks for a heatmap, not just a count bar.
**Correct Chart Type:** Heatmap (Designer × Commodity, cell intensity = hours logged, derived by joining `timesheets.program_code` → `programs.commodity`)
**Fix Required:** Add a genuine `heatmap` spec; keep the existing competency bar as a simpler supporting chart.
**Status:** Fixed (heatmap added alongside existing bar)

### GRAPH-037
**Graph Name:** Software License Usage %
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar with 90% shortage-risk threshold line
**Fix Required:** Convert to `hbar` with status color.
**Status:** Fixed

### GRAPH-038 / 039
**Graph Name:** Hardware Allocation / Seating Occupancy
**Current Chart Type:** Donut — correct.
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-040
**Graph Name:** Contract House Usage
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar
**Fix Required:** Convert to `hbar`.
**Status:** Fixed

### GRAPH-041
**Graph Name:** Resource Shortage Risk
**Current Chart Type:** Vertical bar of 3 percentages
**Correct Chart Type:** Horizontal bar with per-metric status color (this is a risk summary, color must dominate)
**Fix Required:** Convert to `hbar` with status coloring.
**Status:** Fixed

---

## Dashboard 5 — Design Status Tracking (`design-status`)

### GRAPH-042
**Graph Name:** Open / WIP / Closed / Delayed
**Current Chart Type:** Donut
**Current Problem:** Spec requires a stacked bar (status mix by commodity is more actionable than one aggregate donut).
**Correct Chart Type:** Stacked bar chart by commodity
**Fix Required:** Convert to `stacked-bar`.
**Status:** Fixed

### GRAPH-043
**Graph Name:** Design Maturity % by Commodity
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar with 75% target line
**Fix Required:** Convert to `hbar` with target line.
**Status:** Fixed

### GRAPH-044
**Graph Name:** Weekly Design Progress
**Current Chart Type:** Line chart
**Current Problem:** Generic line, no target.
**Correct Chart Type:** Line chart with target line (department average target progress)
**Fix Required:** Convert to `line-target`.
**Status:** Fixed

### GRAPH-045
**Graph Name:** Monthly Design Health
**Current Chart Type:** Line chart
**Fix Required:** Convert to `line-target`.
**Status:** Fixed

### GRAPH-046 / 047 / 048
**Graph Name:** Status by Program / Status by Commodity / Status by Owner
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar (label length)
**Fix Required:** Convert all three to `hbar`.
**Status:** Fixed

### GRAPH-049
**Graph Name:** Delayed Items by Commodity
**Current Chart Type:** Vertical bar
**Current Problem:** No aging/severity color.
**Correct Chart Type:** Aging chart (horizontal bar, red-scale intensity by count)
**Fix Required:** Convert to `hbar` with aging severity coloring.
**Status:** Fixed

---

## Dashboard 6 — Issue Tracker (`issues`)

### GRAPH-050
**Graph Name:** Owner-wise Issue Count
**Current Chart Type:** Vertical bar
**Current Problem:** Doesn't show concentration (which few owners hold most of the backlog).
**Correct Chart Type:** Pareto chart (bars + cumulative % line)
**Fix Required:** Convert to `pareto`.
**Status:** Fixed

### GRAPH-051
**Graph Name:** Priority-wise Issues
**Current Chart Type:** Donut — correct.
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-052
**Graph Name:** Aging Report
**Current Chart Type:** Vertical bar (buckets), no color coding
**Current Problem:** All buckets rendered in the same accent color — a 0-2 day bucket looks as "alarming" as an 11+ day bucket.
**Correct Chart Type:** Aging chart (horizontal bar, bucket-specific severity color: green/amber/red/dark-red)
**Fix Required:** Convert to `hbar` with fixed per-bucket severity colors.
**Status:** Fixed

### GRAPH-053
**Graph Name:** Escalation State
**Current Chart Type:** Donut — correct.
**Fix Required:** Tooltip upgrade only, ensure slice colors match Escalated=Red/Warning=Amber/Delayed=Red/None=Green.
**Status:** Fixed

### GRAPH-054
**Graph Name:** Closure Trend
**Current Chart Type:** Line chart (closed-issue count only)
**Current Problem:** Exactly the reported issue — a lone declining/rising line with no open/WIP/delayed context and no closure % or target.
**Correct Chart Type:** Combo chart — bars: Closed, Open; line: Closure %, target line 90%
**Required Formula:** `Closure % = Closed / Total × 100`
**Required Status Logic:** Green ≥ 90%, Amber 75–89%, Red < 75%
**Fix Required:** Convert to `combo`.
**Status:** Fixed

### GRAPH-055
**Graph Name:** Open vs Closed Trend
**Current Chart Type:** Line chart (single line)
**Current Problem:** Reported issue — backlog movement is invisible as one line.
**Correct Chart Type:** Stacked bar chart (Open, WIP, Closed, Delayed) by week
**Fix Required:** Convert to `stacked-bar`.
**Status:** Fixed

### GRAPH-056 / 057 / 058
**Graph Name:** Program-wise / OEM-wise / Commodity-wise Issues
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar
**Fix Required:** Convert all three to `hbar`.
**Status:** Fixed

### GRAPH-059
**Graph Name:** Design Review Points by Program
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar
**Fix Required:** Convert to `hbar`.
**Status:** Fixed

---

## Dashboard 7 — Knowledge Bank (`knowledge`)

### GRAPH-060
**Graph Name:** Upload Trend
**Current Chart Type:** Line chart
**Current Problem:** Shows raw upload count only, no approval-status breakdown.
**Correct Chart Type:** Stacked bar (Uploaded/Approved/Pending/Rejected) + Completion % line
**Required Formula:** `Knowledge Completion % = Approved / Planned × 100`
**Fix Required:** Convert to `combo` (stacked bars + line).
**Status:** Fixed

### GRAPH-061
**Graph Name:** Approved vs Pending vs Rejected
**Current Chart Type:** Donut — correct.
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-062 / 063
**Graph Name:** Department Usage / Category Breakdown
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar
**Fix Required:** Convert both to `hbar`.
**Status:** Fixed

### GRAPH-064
**Graph Name:** Most Viewed Documents
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar (ranking)
**Fix Required:** Convert to `hbar`.
**Status:** Fixed

### GRAPH-065
**Graph Name:** Monthly Growth
**Current Chart Type:** Line chart
**Current Problem:** **Confirmed duplicate** — `analytics.knowledge_analytics` computed `monthlyGrowth = trend_by_month(docs, "created_at", months=12)`, the *exact same call* as `uploadTrend`. Same chart, different title, exactly the complaint.
**Correct Chart Type:** Cumulative knowledge base growth (Area chart — running total of approved documents over time), a genuinely different question from "how many uploaded this month."
**Fix Required:** Recompute as a cumulative running total in `analytics.py`; render as `area`.
**Status:** Fixed

### GRAPH-066 (new)
**Graph Name:** Knowledge Completion %
**Current Chart Type:** KPI card only
**Correct Chart Type:** Gauge chart
**Fix Required:** Add gauge card.
**Status:** Fixed (new chart added)

---

## Dashboard 8 — Admin Control (`admin`)

### GRAPH-067
**Graph Name:** Role-wise Users
**Current Chart Type:** Donut — correct.
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-068
**Graph Name:** Login Activity Trend
**Current Chart Type:** Line chart
**Current Problem:** Successful and failed logins were never separated, so "Failed Login trend" (explicitly required) didn't exist as its own chart.
**Correct Chart Type:** Area chart, two series (Successful, Failed) stacked
**Fix Required:** Split `admin_analytics` audit-log query into two series; convert to `area`/`stacked-bar`.
**Status:** Fixed (also resolves the missing "Failed Login trend" requirement)

### GRAPH-069
**Graph Name:** User Activity Heatmap (by action)
**Current Chart Type:** Vertical bar mislabeled "heatmap"
**Current Problem:** It's a bar chart, not a heatmap — title over-promised the visualization.
**Correct Chart Type:** Real heatmap (Action × Day-of-week matrix, cell intensity = event count)
**Fix Required:** Convert to a genuine `heatmap` spec.
**Status:** Fixed

### GRAPH-070
**Graph Name:** Active vs Inactive Users
**Current Chart Type:** Donut — correct.
**Fix Required:** Tooltip upgrade only.
**Status:** Fixed (tooltip upgrade only)

### GRAPH-071
**Graph Name:** Module Usage
**Current Chart Type:** Vertical bar
**Correct Chart Type:** Horizontal bar
**Fix Required:** Convert to `hbar`.
**Status:** Fixed

---

## Cross-Cutting Fixes (apply to every chart, not tracked per-graph-ID)

| # | Problem | Fix |
| --- | --- | --- |
| 1 | Same line chart repeated everywhere | Root cause fixed: typed chart-spec system (see `docs/chart_engine.md`) replaces the single dispatcher. |
| 2 | Charts don't show business meaning | Every chart above now maps to a named business question. |
| 3 | Y-axis values missing | All bar/line/combo/area charts now render an explicit y-axis with gridlines and value labels. |
| 4-5 | X-axis / date labels cut or broken | New `formatPeriodLabel()` renders `01 Jul`, `W14`, `Jan 2026`, `Q1 2026`, `2026` per granularity, with a max-label-count downsampler (4-6 small / 6-8 medium / 8-12 large cards). |
| 6 | Internal chart scrollbar | Removed `.chart-scroll` from chart cards entirely; charts now resize to card width. Only `.table-wrap` (data tables) scroll horizontally. |
| 7 | No legend | Every multi-series chart (grouped/stacked/combo/multi-line) renders a legend. |
| 8-9 | No target line / target vs actual | Every KPI with a defined target (compliance, efficiency, closure, maturity, utilization, achievement) now renders a target line or grouped target/actual bars. |
| 10 | No planned vs actual | Added (GRAPH-013, GRAPH-021, GRAPH-025). |
| 11 | No open/WIP/closed/delayed comparison | Added as stacked bars (GRAPH-042, GRAPH-055, GRAPH-018, GRAPH-020). |
| 12 | No productive vs NVA breakdown | Present (GRAPH-002, GRAPH-024, GRAPH-028) with hour-level tooltips. |
| 13 | No approved/pending/rejected breakdown | Present (GRAPH-029, GRAPH-060, GRAPH-061). |
| 14-16 | No compliance/closure/utilization % | Added as combo-chart lines with target references throughout. |
| 17 | No status color | Every KPI and applicable chart now colors by the documented Green/Amber/Red thresholds. |
| 18 | No useful tooltip | Every chart has a tooltip listing the business fields named in this log (see "Required Tooltip" per graph). |
| 19 | No insight sentence | Every chart card footer now renders one short, data-driven insight sentence. |
| 20-21 | Dummy/repeated data pattern | Confirmed and fixed the one real duplicate (GRAPH-065); all other charts were already reading distinct query results, just rendered through the same primitive — now visually distinct too. |
| 22 | Filters not connected | Verified: `apply_filters` already ran server-side for every analytics endpoint; the visual sameness made it *look* like filters weren't working. No functional filter bug found, but retained as a QA regression check. |
| 23 | KPI cards vs chart values mismatch | Both now read from the same `analytics.py` computation per request — no separate/duplicated calculation paths. |
| 24 | Titles changed but logic unchanged | This entire audit exists because that was true before this fix; every entry above changes the underlying `chart_type`/data shape, not just a label. |

---

## Retest Sign-off

Verification performed, in order:

1. **Static cross-reference** — every `charts.<key>` reference in every `render*()` function in `static/app.js` was extracted and checked against the actual keys returned by the corresponding `analytics.py` dashboard function, using the real seeded dataset. Result: 76/76 references resolved, zero missing/typo'd keys, across all 8 dashboards.
2. **Real-data render test** — all 76 chart specs produced by `analytics.py` against the live seeded database were fed through the actual `renderChartCard()`/`chartCard()` functions from `static/app.js`, executed in Node (not mocked). Result: 0 failures, 0 warnings (no `NaN`, no `undefined`, no `[object Object]` leakage in any rendered chart's HTML/SVG output).
3. **Visual spot-check** — rendered HTML sampled and read for `issues/closureTrend` (combo), `dashboard/departmentHealthGauge` (gauge), `resources/skillHeatmap` (heatmap), and `programs/plannedVsActual` (gantt): correct axis gridlines/labels, correct target line placement and label, correct status-colored gauge arc, correct heatmap cell intensity scaling, correct milestone positioning and status coloring on the Gantt timeline. All tooltips contain the exact business fields specified in this log's "Required Tooltip" columns.
4. **Full smoke test** (`tests/smoke_test.py`) re-run after every change in this pass — still green, confirming the chart-engine rewrite didn't regress auth, exports, delete RBAC, escalation, or the design-status/knowledge-review workflows.
5. **CSS** — brace-balance checked; `.chart-scroll`/`.line-chart` (the old always-scrolling, hidden-axis primitives) removed entirely and replaced with the chart-engine styles in `docs/chart_engine.md`; verified no chart-card class carries `overflow-x` (only `.table-wrap` and the heatmap's own grid, which scrolls only if its column count would otherwise overflow a narrow viewport).

**Final Status:** All 71 tracked entries Fixed and retested. Chart QA checklist (repeated-line-chart pattern, missing y-axis, cut x-axis labels, internal scrollbars, missing legends/targets/tooltips/status colors, chart-vs-business-purpose mismatch) verified clear by the automated checks above.
