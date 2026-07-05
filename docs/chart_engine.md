# Chart Engine Contract

Replaces the old single-shape `{title, kind, data, opts}` chart dispatch (root cause of the repeated-line-chart problem, see `docs/graph_issue_log.md`). Every chart is now a **typed spec object**, produced by `analytics.py`'s `charts.*` builder functions and consumed by a single `renderChartCard(spec)` dispatcher in `static/app.js`. Neither side hardcodes a chart type per dashboard — the spec is fully self-describing.

## Spec fields (per chart)

```text
type            one of: kpi-gauge, grouped-bar, stacked-bar, combo, donut,
                line-target, multi-line, area, gauge, heatmap, gantt, hbar, pareto
title           chart title (rendered in the card header)
xAxis / yAxis   axis labels
granularity     day | week | month | quarter | year | null — drives x-axis label formatting
categories      x-axis category keys (raw ISO-ish strings; formatted for display client-side)
series          [{name, data[], kind?: 'bar'|'line'}] — one or more series sharing the x-axis
target          flat reference value (e.g. a compliance target), or null
targetLabel     label for the target line, e.g. "Target 95%"
points          optional per-category extra fields for richer tooltips (list aligned to categories)
insight         one pre-computed business-insight sentence for the card footer
status          overall Green/Amber/Red for the card header badge, or null
empty           true if there is no data for the current filter — renders the empty state, not a broken chart
```

Type-specific shapes: `donut` uses `slices: [{label, value}]` instead of `series`/`categories`. `gauge` uses `value/target/min/max`. `heatmap` uses `rows/cols/matrix`. `gantt` uses `items: [{label, group, start, end, status, progress}]`. `pareto` uses `categories/values/cumulativePct`.

## Builder functions (`analytics.py`)

`spec_hbar`, `spec_donut`, `spec_combo`, `spec_stacked`, `spec_line_target`, `spec_multiline`, `spec_area`, `spec_gauge`, `spec_gantt`, `spec_heatmap`, `spec_pareto` — every dashboard composition function builds its `charts` dict entirely from these, so a chart's type is decided once, at the data layer, and the frontend only renders what it's told.

## Renderer (`static/app.js`)

`renderChartCard(spec)` dispatches on `spec.type` to one of: `cartesianChart` (shared renderer for grouped-bar/stacked-bar/combo/line-target/multi-line/area/pareto — they differ only in series `kind` and whether bars stack), `donutChart`, `gaugeChart`, `heatmapChart`, `ganttChart`, `hbarChart`. All of them:

- Render an explicit y-axis with gridlines and value labels (never hidden).
- Format x-axis labels via `formatPeriodLabel(rawLabel, granularity)` — `2026-W14` → `W14`, `2026-07` → `Jul 2026`, `2026-Q1` → `Q1 2026`, plain ISO dates → `01 Jul`, `2026` stays `2026` — and downsample to the card's max visible label count (small card 4-6, medium 6-8, large 8-12) rather than clipping.
- Never scroll horizontally — the chart resizes to the card width. Only `.table-wrap` (data tables) may scroll.
- Show a legend when there is more than one series.
- Draw a dashed target reference line with a label when `target` is set.
- Attach a shared floating tooltip (`.chart-tooltip`, styled from existing tokens) on hover/focus that lists every series value plus any `points[i]` metadata for that category, matching the field lists in `docs/graph_issue_log.md`.
- Render `spec.insight` as one line in the card footer.
- Render `spec.empty` as the existing `.empty-state` block instead of an empty axis.

No new colors are introduced: status coloring reuses `--green/--amber/--red/--blue`, series coloring reuses `--accent/--blue/--green/--amber/--red/--brand-2` (`CHART_PALETTE`).
