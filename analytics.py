"""Analytics formulas, filters, escalation rules, and insight generation for DDMS.

Every function here is pure: it takes already-fetched rows (lists of dicts,
as produced by server.py's rows_to_dicts()) and query parameters, and returns
computed KPI/chart/insight payloads. No database or network access happens in
this module, so every formula can be unit-spot-checked in isolation.

See docs/formula_documentation.md for the narrative explanation of every
formula and the derivation decisions (Productive Hours, Expected Timesheets,
Department Health Score weights) made while implementing this module.
"""

from datetime import date, datetime, timedelta

# ---------------------------------------------------------------------------
# Shared numeric / date helpers
# ---------------------------------------------------------------------------


def safe_pct(numerator, denominator, digits=1):
    if not denominator:
        return 0.0
    return round((float(numerator) / float(denominator)) * 100, digits)


def safe_div(numerator, denominator, default=0.0):
    if not denominator:
        return default
    return float(numerator) / float(denominator)


def parse_date(value):
    if not value:
        return None
    text = str(value)[:10]
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def today():
    return date.today()


def _recent_business_days(n=14, end=None):
    """Last n business days ending at `end` (default today), oldest first --
    a continuous calendar range, not just days that happen to appear in the
    data (a day with zero activity must still show as a real zero)."""
    end = end or today()
    days = []
    current = end
    while len(days) < n:
        if current.weekday() < 5:
            days.append(current.isoformat())
        current -= timedelta(days=1)
    return list(reversed(days))


def business_days_between(start, end):
    """Count Mon-Fri days in [start, end], inclusive."""
    if not start or not end or start > end:
        return 0
    days = 0
    current = start
    while current <= end:
        if current.weekday() < 5:
            days += 1
        current += timedelta(days=1)
    return days


def month_range(year, month):
    start = date(year, month, 1)
    end = date(year, 12, 31) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)
    return start, end


def quarter_range(year, quarter):
    start_month = (quarter - 1) * 3 + 1
    start = date(year, start_month, 1)
    end_month = start_month + 2
    end = date(year, 12, 31) if end_month == 12 else date(year, end_month + 1, 1) - timedelta(days=1)
    return start, end


def health_from_pct(value, green_at=85, amber_at=65):
    if value >= green_at:
        return "Green"
    if value >= amber_at:
        return "Amber"
    return "Red"


def weighted_score(components):
    """components: iterable of (score_0_to_100, weight). Weighted average, 0-100."""
    total_weight = sum(weight for _, weight in components)
    if not total_weight:
        return 0.0
    return round(sum(score * weight for score, weight in components) / total_weight, 1)


# ---------------------------------------------------------------------------
# Period resolution + filtering
# ---------------------------------------------------------------------------


def _first(query, key):
    values = query.get(key) if query else None
    return values[0] if values else None


def resolve_period(query):
    """Normalize from/to/month/quarter/year query params into an ISO date range.

    month is "YYYY-MM", quarter is "YYYY-Q#" or requires a paired year param.
    Returns (from_iso, to_iso), either of which may be None.
    """
    date_from = _first(query, "from")
    date_to = _first(query, "to")
    if date_from or date_to:
        return date_from, date_to

    month = _first(query, "month")
    if month:
        try:
            if "-" in month:
                y, m = month.split("-")
            else:
                y, m = _first(query, "year") or today().year, month
            start, end = month_range(int(y), int(m))
            return start.isoformat(), end.isoformat()
        except (ValueError, TypeError):
            pass

    quarter = _first(query, "quarter")
    if quarter:
        try:
            if "-Q" in quarter.upper():
                y, q = quarter.upper().split("-Q")
            else:
                y, q = _first(query, "year") or today().year, quarter
            start, end = quarter_range(int(y), int(q))
            return start.isoformat(), end.isoformat()
        except (ValueError, TypeError):
            pass

    year = _first(query, "year")
    if year:
        try:
            y = int(year)
            return date(y, 1, 1).isoformat(), date(y, 12, 31).isoformat()
        except ValueError:
            pass

    return None, None


FIELD_ALIASES = {
    "oem": ["oem"],
    "program": ["program_code", "code"],
    "commodity": ["commodity"],
    "department": ["department"],
    "designer": ["designer", "name", "owner", "assigned_to"],
    "status": ["status"],
    "priority": ["priority"],
    "category": ["category"],
}

DATE_FIELDS = ["work_date", "due_date", "created_at", "start_date", "planned_date", "updated_at"]


def _row_date(row):
    for field in DATE_FIELDS:
        if field in row and row[field]:
            parsed = parse_date(row[field])
            if parsed:
                return parsed
    return None


def apply_filters(rows, query):
    """Filter already-fetched rows by date range + common dimension params.

    Rows lacking a given field are treated as non-matching for that filter
    (not excluded from unrelated filters). Safe against an empty query dict.
    """
    if not rows or not query:
        return rows

    date_from_raw, date_to_raw = resolve_period(query)
    date_from = parse_date(date_from_raw)
    date_to = parse_date(date_to_raw)
    active_dims = {key: _first(query, key) for key in FIELD_ALIASES if _first(query, key)}

    if not date_from and not date_to and not active_dims:
        return rows

    def matches(row):
        if date_from or date_to:
            row_date = _row_date(row)
            if row_date is None:
                return False
            if date_from and row_date < date_from:
                return False
            if date_to and row_date > date_to:
                return False
        for key, wanted in active_dims.items():
            wanted_norm = wanted.strip().lower()
            found = False
            for alias in FIELD_ALIASES[key]:
                if alias in row and row[alias] is not None and str(row[alias]).strip().lower() == wanted_norm:
                    found = True
                    break
            if not found:
                return False
        return True

    return [row for row in rows if matches(row)]


# ---------------------------------------------------------------------------
# Grouping / trend helpers (feed chart primitives)
# ---------------------------------------------------------------------------


def group_count(rows, field, top=12):
    counts = {}
    for row in rows:
        key = row.get(field) or "Unspecified"
        counts[key] = counts.get(key, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: -kv[1])[:top]
    return [{"label": str(k), "value": v} for k, v in ordered]


def group_sum(rows, field, value_field, top=12):
    sums = {}
    for row in rows:
        key = row.get(field) or "Unspecified"
        sums[key] = sums.get(key, 0) + float(row.get(value_field) or 0)
    ordered = sorted(sums.items(), key=lambda kv: -kv[1])[:top]
    return [{"label": str(k), "value": round(v, 1)} for k, v in ordered]


def trend_by_week(rows, date_field, value_field=None, weeks=8):
    buckets = {}
    for row in rows:
        d = parse_date(row.get(date_field))
        if not d:
            continue
        iso_year, iso_week, _ = d.isocalendar()
        key = f"{iso_year}-W{iso_week:02d}"
        buckets[key] = buckets.get(key, 0) + (float(row.get(value_field) or 0) if value_field else 1)
    ordered = sorted(buckets.items())[-weeks:]
    return [{"label": k, "value": round(v, 1)} for k, v in ordered]


def trend_by_month(rows, date_field, value_field=None, months=12):
    buckets = {}
    for row in rows:
        d = parse_date(row.get(date_field))
        if not d:
            continue
        key = f"{d.year}-{d.month:02d}"
        buckets[key] = buckets.get(key, 0) + (float(row.get(value_field) or 0) if value_field else 1)
    ordered = sorted(buckets.items())[-months:]
    return [{"label": k, "value": round(v, 1)} for k, v in ordered]


# ---------------------------------------------------------------------------
# Formulas — implemented literally per the requirement spec
# ---------------------------------------------------------------------------


def program_progress_pct(milestones_for_program):
    total = len(milestones_for_program)
    completed = sum(1 for m in milestones_for_program if str(m.get("status", "")).lower() == "completed")
    return safe_pct(completed, total)


def utilization_pct(used_hours, available_hours):
    return safe_pct(used_hours, available_hours)


def remaining_hours(award_hours, utilized_hours):
    return round(float(award_hours or 0) - float(utilized_hours or 0), 1)


def _is_leave_row(t):
    return bool(t.get("leave_type"))


def _is_meeting_row(t):
    return bool(t.get("meeting_purpose"))


def _is_training_row(t):
    return bool(t.get("training"))


def _is_plant_support_row(t):
    return float(t.get("plant_support_hours") or 0) > 0


def timesheet_hour_breakdown(timesheets):
    """Buckets timesheet rows and derives Productive Hours / Efficiency % / NVA %.

    Derivation (documented in docs/formula_documentation.md): a row is a
    "design" row unless it carries a leave/meeting/training/plant-support
    marker. Productive Hours = design-row hours minus their NVA portion.
    Total Working Hours (Efficiency % denominator) is scoped to design rows
    only, since leave/meeting/training/plant-support are not design output.
    NVA % uses total logged hours across every row as its denominator.
    """
    productive = design_working = nva_total = total_logged = 0.0
    leave = meeting = training = plant = 0.0
    for t in timesheets:
        hours = float(t.get("working_hours") or 0)
        nva = float(t.get("nva_hours") or 0)
        total_logged += hours
        nva_total += nva
        if _is_leave_row(t):
            leave += hours
        elif _is_meeting_row(t):
            meeting += hours
        elif _is_training_row(t):
            training += hours
        elif _is_plant_support_row(t):
            plant += hours
        else:
            design_working += hours
            productive += max(hours - nva, 0)
    return {
        "productiveHours": round(productive, 1),
        "nvaHours": round(nva_total, 1),
        "leaveHours": round(leave, 1),
        "meetingHours": round(meeting, 1),
        "trainingHours": round(training, 1),
        "plantSupportHours": round(plant, 1),
        "designWorkingHours": round(design_working, 1),
        "totalLoggedHours": round(total_logged, 1),
        "efficiencyPct": safe_pct(productive, design_working),
        "nvaPct": safe_pct(nva_total, total_logged),
    }


def timesheet_compliance_pct(timesheets, designer_count, date_from_iso, date_to_iso):
    """Expected Timesheets = active designers x business days in the period
    (computed, not a stored target). Falls back to the trailing 30 days when
    no explicit period is selected, so the KPI is always meaningful.

    Submitted is deliberately re-scoped to [start, end] here rather than
    trusting the caller's `timesheets` to already be limited to that range:
    when no date filter is active, callers often pass the *entire* dataset
    (apply_filters is a no-op with an empty query), which would count every
    historical submission against only a 30-day "expected" denominator and
    produce compliance > 100% -- exactly the kind of numerator/denominator
    mismatch this function exists to prevent. See docs/graph_issue_log.md."""
    start = parse_date(date_from_iso) or (today() - timedelta(days=30))
    end = parse_date(date_to_iso) or today()
    if end > today():
        end = today()
    expected = designer_count * business_days_between(start, end)
    submitted_pairs = set()
    for t in timesheets:
        work_date = parse_date(t.get("work_date"))
        if work_date and start <= work_date <= end:
            submitted_pairs.add((t.get("designer"), work_date.isoformat()))
    submitted = len(submitted_pairs)
    return safe_pct(submitted, expected), expected, submitted


def design_maturity_pct(design_status_rows):
    total = len(design_status_rows)
    closed = sum(1 for r in design_status_rows if str(r.get("status", "")).lower() == "closed")
    return safe_pct(closed, total)


def issue_closure_pct(issues):
    total = len(issues)
    closed = sum(1 for i in issues if str(i.get("status", "")).lower() == "closed")
    return safe_pct(closed, total)


def resource_utilization_pct(resources):
    total = len(resources)
    allocated = sum(1 for r in resources if str(r.get("availability", "")).lower() == "allocated")
    return safe_pct(allocated, total)


def license_utilization_pct(licenses):
    total = sum(float(item.get("total_seats") or 0) for item in licenses)
    used = sum(float(item.get("used_seats") or 0) for item in licenses)
    return safe_pct(used, total)


def seating_occupancy_pct(seats):
    total = len(seats)
    occupied = sum(1 for s in seats if str(s.get("status", "")).lower() == "occupied")
    return safe_pct(occupied, total)


def knowledge_completion_pct(docs, planned_target):
    approved = sum(1 for d in docs if str(d.get("status", "")).lower() == "approved")
    return safe_pct(approved, planned_target)


# ---------------------------------------------------------------------------
# Aging / escalation — issues.escalation already means "escalated to whom";
# this computes a *separate*, compute-on-read escalation_state instead of
# overwriting that column.
# ---------------------------------------------------------------------------


def aging_days(issue):
    created = parse_date(issue.get("created_at"))
    if not created:
        return 0
    return (today() - created).days


def escalation_state(issue):
    if str(issue.get("status", "")).lower() == "closed":
        return "None"
    due = parse_date(issue.get("due_date"))
    if due and today() > due:
        return "Delayed"
    priority = str(issue.get("priority", "")).lower()
    age = aging_days(issue)
    if priority == "critical" and age > 2:
        return "Escalated"
    if priority == "high" and age > 5:
        return "Warning"
    return "None"


def with_escalation(issues):
    enriched = []
    for issue in issues:
        item = dict(issue)
        item["agingDays"] = aging_days(issue)
        item["escalationState"] = escalation_state(issue)
        enriched.append(item)
    return enriched


def aging_buckets(issues):
    buckets = {"0-2 days": 0, "3-5 days": 0, "6-10 days": 0, "11+ days": 0}
    for issue in issues:
        if str(issue.get("status", "")).lower() == "closed":
            continue
        age = aging_days(issue)
        if age <= 2:
            buckets["0-2 days"] += 1
        elif age <= 5:
            buckets["3-5 days"] += 1
        elif age <= 10:
            buckets["6-10 days"] += 1
        else:
            buckets["11+ days"] += 1
    return [{"label": k, "value": v} for k, v in buckets.items()]


# ---------------------------------------------------------------------------
# Chart spec builders — every chart this module returns is one of these typed
# shapes, consumed by static/app.js's renderChartCard() dispatcher. Replaces
# the old free-for-all {label,value} arrays that let every "trend" chart
# collapse onto the same generic line-chart primitive regardless of business
# meaning. See docs/chart_engine.md for the full contract and
# docs/graph_issue_log.md for the chart-by-chart audit that drove this.
# ---------------------------------------------------------------------------


def spec_donut(title, rows, insight="", color_fn=None):
    rows = rows or []
    has_data = any(float(r.get("value") or 0) > 0 for r in rows)
    slices = [{**r, "status": color_fn(r["label"])} for r in rows] if color_fn else rows
    return {"type": "donut", "title": title, "slices": slices, "insight": insight, "empty": not has_data}


def spec_hbar(title, rows, x_axis="", target=None, target_label=None, status_fn=None, insight="", unit=""):
    rows = rows or []
    colors = [status_fn(r) for r in rows] if status_fn else None
    return {
        "type": "hbar", "title": title, "xAxis": x_axis, "unit": unit,
        "categories": [r["label"] for r in rows],
        "series": [{"name": title, "data": [r["value"] for r in rows]}],
        "target": target, "targetLabel": target_label, "colors": colors,
        "insight": insight or _auto_insight_top(rows), "empty": not rows,
    }


def spec_combo(title, categories, bars, line=None, target=None, target_label=None, granularity=None, unit="", insight="", points=None, stacked=False):
    """bars: [(name, data)]; line: (name, data) or None. stacked=True renders
    the bars stacked (e.g. an hour-type breakdown) instead of grouped side by
    side -- grouping more than 3-4 bar series per category becomes illegible
    slivers, see docs/graph_issue_log.md."""
    series = [{"name": name, "data": data, "kind": "bar"} for name, data in bars]
    if line:
        series.append({"name": line[0], "data": line[1], "kind": "line"})
    return {
        "type": "combo", "title": title, "categories": categories or [], "series": series,
        "granularity": granularity, "unit": unit, "target": target, "targetLabel": target_label,
        "points": points or [], "insight": insight, "empty": not categories, "stacked": stacked,
    }


def spec_stacked(title, categories, series, granularity=None, insight=""):
    return {
        "type": "stacked-bar", "title": title, "categories": categories or [],
        "series": [{"name": name, "data": data} for name, data in series],
        "granularity": granularity, "insight": insight, "empty": not categories,
    }


def spec_line_target(title, categories, series, target=None, target_label=None, granularity=None, unit="", insight=""):
    """series: [(name, data)] -- usually one line."""
    return {
        "type": "line-target", "title": title, "categories": categories or [],
        "series": [{"name": name, "data": data, "kind": "line"} for name, data in series],
        "target": target, "targetLabel": target_label, "granularity": granularity,
        "unit": unit, "insight": insight, "empty": not categories,
    }


def spec_multiline(title, categories, series, granularity=None, insight=""):
    return {
        "type": "multi-line", "title": title, "categories": categories or [],
        "series": [{"name": name, "data": data, "kind": "line"} for name, data in series],
        "granularity": granularity, "insight": insight, "empty": not categories,
    }


def spec_area(title, categories, series, granularity=None, insight=""):
    return {
        "type": "area", "title": title, "categories": categories or [],
        "series": [{"name": name, "data": data} for name, data in series],
        "granularity": granularity, "insight": insight, "empty": not categories,
    }


def spec_gauge(title, value, target=None, min_v=0, max_v=100, green_at=85, amber_at=65, unit="%", insight="", status=None):
    return {
        "type": "gauge", "title": title, "value": value, "target": target,
        "min": min_v, "max": max_v, "unit": unit,
        "status": status or health_from_pct(value, green_at, amber_at),
        "insight": insight,
    }


def spec_gantt(title, items, insight=""):
    return {"type": "gantt", "title": title, "items": items or [], "insight": insight, "empty": not items}


def spec_heatmap(title, rows, cols, matrix, insight="", unit="", cols_full=None):
    return {
        "type": "heatmap", "title": title, "rows": rows or [], "cols": cols or [],
        "colsFull": cols_full or cols or [],
        "matrix": matrix or [], "unit": unit, "insight": insight, "empty": not rows or not cols,
    }


def spec_pareto(title, rows, insight=""):
    rows = sorted(rows or [], key=lambda r: -float(r.get("value") or 0))
    total = sum(float(r.get("value") or 0) for r in rows) or 1
    cumulative = []
    running = 0.0
    for r in rows:
        running += float(r.get("value") or 0)
        cumulative.append(round(running / total * 100, 1))
    return {
        "type": "pareto", "title": title,
        "categories": [r["label"] for r in rows], "values": [r["value"] for r in rows],
        "cumulativePct": cumulative, "insight": insight or _auto_insight_top(rows), "empty": not rows,
    }


def _auto_insight_top(rows, noun="records"):
    if not rows:
        return ""
    top = max(rows, key=lambda r: r.get("value", 0) or 0)
    if not top.get("value"):
        return ""
    return f"{top['label']} leads with {top['value']} {noun}."


# ---------------------------------------------------------------------------
# Previous-period comparison — powers KPI card "Trend vs previous period".
# ---------------------------------------------------------------------------


def previous_period_range(date_from_iso, date_to_iso, fallback_days=30):
    end = parse_date(date_to_iso) or today()
    start = parse_date(date_from_iso) or (end - timedelta(days=fallback_days))
    span = (end - start).days + 1
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span - 1)
    return prev_start.isoformat(), prev_end.isoformat()


def previous_period_query(query, fallback_days=30):
    """Synthetic query pointing at the period immediately before the current
    filter's date range, keeping every other filter dimension unchanged, so
    KPI trend-vs-previous-period compares like-for-like."""
    date_from, date_to = resolve_period(query)
    prev_from, prev_to = previous_period_range(date_from, date_to, fallback_days)
    shifted = {k: v for k, v in (query or {}).items() if k not in ("from", "to", "month", "quarter", "year")}
    shifted["from"] = [prev_from]
    shifted["to"] = [prev_to]
    return shifted


def kpi_card(key, name, value, unit="", target=None, previous_value=None, status=None, green_at=85, amber_at=65):
    gap = round(value - target, 1) if target is not None and isinstance(value, (int, float)) else None
    trend = round(value - previous_value, 1) if previous_value is not None and isinstance(value, (int, float)) else None
    final_status = status if status is not None else (health_from_pct(value, green_at, amber_at) if unit == "%" else "Blue")
    return {"key": key, "name": name, "value": value, "unit": unit, "target": target, "gap": gap, "trend": trend, "status": final_status}


def status_lower_is_better(value, green_max=10, amber_max=20):
    if value <= green_max:
        return "Green"
    if value <= amber_max:
        return "Amber"
    return "Red"


# ---------------------------------------------------------------------------
# Multi-series period bucketing -- powers every stacked/combo trend chart.
# ---------------------------------------------------------------------------


def monthly_average(rows, date_field, value_field, months=12):
    buckets = {}
    for row in rows:
        d = parse_date(row.get(date_field))
        if not d:
            continue
        key = f"{d.year}-{d.month:02d}"
        buckets.setdefault(key, []).append(float(row.get(value_field) or 0))
    ordered = sorted(buckets.keys())[-months:]
    return ordered, [round(sum(buckets[k]) / len(buckets[k]), 1) if buckets[k] else 0 for k in ordered]


def _period_key(d, granularity):
    if granularity == "week":
        iso_year, iso_week, _ = d.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    if granularity == "month":
        return f"{d.year}-{d.month:02d}"
    if granularity == "quarter":
        return f"{d.year}-Q{(d.month - 1) // 3 + 1}"
    if granularity == "year":
        return str(d.year)
    return d.isoformat()


def multi_series_trend(rows, date_field, series_defs, granularity="week", periods=10):
    """series_defs: [(name, value_fn(row) -> float)]. Returns (categories, [(name, data)])."""
    buckets = {}
    for row in rows:
        d = parse_date(row.get(date_field))
        if not d:
            continue
        key = _period_key(d, granularity)
        bucket = buckets.setdefault(key, {name: 0.0 for name, _ in series_defs})
        for name, value_fn in series_defs:
            bucket[name] += value_fn(row)
    ordered_keys = sorted(buckets.keys())[-periods:]
    series = [(name, [round(buckets[k][name], 1) for k in ordered_keys]) for name, _ in series_defs]
    return ordered_keys, series


def _hours_if(predicate):
    return lambda row: float(row.get("working_hours") or 0) if predicate(row) else 0.0


def _productive_hours_fn(row):
    if _is_leave_row(row) or _is_meeting_row(row) or _is_training_row(row) or _is_plant_support_row(row):
        return 0.0
    return max(float(row.get("working_hours") or 0) - float(row.get("nva_hours") or 0), 0.0)


def _nva_hours_fn(row):
    if _is_leave_row(row) or _is_meeting_row(row) or _is_training_row(row) or _is_plant_support_row(row):
        return 0.0
    return float(row.get("nva_hours") or 0)


HOUR_BUCKET_SERIES = [
    ("Productive", _productive_hours_fn),
    ("NVA", _nva_hours_fn),
    ("Meeting", _hours_if(_is_meeting_row)),
    ("Training", _hours_if(_is_training_row)),
    ("Leave", _hours_if(_is_leave_row)),
    ("Plant Support", _hours_if(_is_plant_support_row)),
]


def _planned_hours_for_period(period_key, designer_count, hours_per_day=8):
    try:
        if "-Q" in period_key:
            year, quarter = period_key.split("-Q")
            start, end = quarter_range(int(year), int(quarter))
        elif "-W" in period_key:
            year, week = period_key.split("-W")
            start = date.fromisocalendar(int(year), int(week), 1)
            end = date.fromisocalendar(int(year), int(week), 5)
        else:
            year, month = period_key.split("-")
            start, end = month_range(int(year), int(month))
    except (ValueError, TypeError):
        return designer_count * 5 * hours_per_day
    return designer_count * business_days_between(start, end) * hours_per_day


def _department_performance_trend(timesheets, design_status, issues, designer_count, quarters=6):
    """Yearly/long-range multi-line: Efficiency %, NVA %, Timesheet Compliance %,
    Design Maturity %, Issue Closure % -- one point per quarter (not month):
    monthly buckets this far back have too few issues/design-status rows
    each, so ratios swing wildly between 0/50/100 on small denominators;
    quarterly buckets have enough volume per point to read as a real trend
    instead of noise (see docs/graph_issue_log.md)."""
    def quarter_key(d):
        return f"{d.year}-Q{(d.month - 1) // 3 + 1}"

    ts_by_q, ds_by_q, is_by_q = {}, {}, {}
    for t in timesheets:
        d = parse_date(t.get("work_date"))
        if d:
            ts_by_q.setdefault(quarter_key(d), []).append(t)
    for r in design_status:
        d = parse_date(r.get("updated_at"))
        if d:
            ds_by_q.setdefault(quarter_key(d), []).append(r)
    for i in issues:
        d = parse_date(i.get("created_at"))
        if d:
            is_by_q.setdefault(quarter_key(d), []).append(i)

    keys = sorted(set(ts_by_q) | set(ds_by_q) | set(is_by_q))[-quarters:]
    efficiency, nva, compliance, maturity, closure = [], [], [], [], []
    for key in keys:
        breakdown = timesheet_hour_breakdown(ts_by_q.get(key, []))
        efficiency.append(breakdown["efficiencyPct"])
        nva.append(breakdown["nvaPct"])
        maturity.append(design_maturity_pct(ds_by_q.get(key, [])))
        closure.append(issue_closure_pct(is_by_q.get(key, [])))
        year, quarter = key.split("-Q")
        start, end = quarter_range(int(year), int(quarter))
        pct, _, _ = timesheet_compliance_pct(ts_by_q.get(key, []), designer_count, start.isoformat(), end.isoformat())
        compliance.append(pct)
    return keys, [
        ("Efficiency %", efficiency), ("NVA %", nva), ("Timesheet Compliance %", compliance),
        ("Design Maturity %", maturity), ("Issue Closure %", closure),
    ]


def _gantt_items(milestones):
    items = [
        {
            "label": m.get("name"), "group": m.get("program_code"),
            "start": m.get("planned_date"), "end": m.get("actual_date") or m.get("planned_date"),
            "status": m.get("status"), "sequence": m.get("sequence") or 0,
        }
        for m in milestones
    ]
    return sorted(items, key=lambda x: (x["group"] or "", x["sequence"]))


def _abbreviate(name, max_len=4):
    """Short column code for narrow heatmap cells (e.g. "Instrument Panel &
    Cockpit Systems" -> "IPCS"). The full name is still shown in the cell
    tooltip -- see spec_heatmap's col_labels_full."""
    letters = "".join(word[0].upper() for word in name.replace("&", " ").split() if word[0].isalpha())
    return (letters or name.upper())[:max_len]


def _designer_commodity_heatmap(timesheets, programs, top_designers=15):
    commodity_lookup = {p.get("code"): p.get("commodity") for p in programs}
    matrix_map, commodities_seen = {}, []
    for t in timesheets:
        commodity = commodity_lookup.get(t.get("program_code"))
        if not commodity:
            continue
        designer = t.get("designer")
        matrix_map.setdefault(designer, {})
        matrix_map[designer][commodity] = matrix_map[designer].get(commodity, 0) + float(t.get("working_hours") or 0)
        if commodity not in commodities_seen:
            commodities_seen.append(commodity)
    designers_sorted = sorted(matrix_map.keys(), key=lambda d: -sum(matrix_map[d].values()))[:top_designers]
    matrix = [[round(matrix_map[d].get(c, 0), 1) for c in commodities_seen] for d in designers_sorted]
    return designers_sorted, [_abbreviate(c) for c in commodities_seen], matrix, commodities_seen


def _action_day_heatmap(audit_logs):
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    actions = sorted({a.get("action") for a in audit_logs if a.get("action")})
    matrix_map = {a: {d: 0 for d in days} for a in actions}
    for a in audit_logs:
        d = parse_date(a.get("created_at"))
        if not d or a.get("action") not in matrix_map:
            continue
        matrix_map[a["action"]][days[d.weekday()]] += 1
    matrix = [[matrix_map[a][d] for d in days] for a in actions]
    return actions, days, matrix


def _login_trend(audit_logs, weeks=10):
    login_series = trend_by_week([a for a in audit_logs if a.get("action") == "login"], "created_at", weeks=weeks)
    failed_series = trend_by_week([a for a in audit_logs if a.get("action") == "login_failed"], "created_at", weeks=weeks)
    categories = sorted({r["label"] for r in login_series} | {r["label"] for r in failed_series})[-weeks:]
    login_map = {r["label"]: r["value"] for r in login_series}
    failed_map = {r["label"]: r["value"] for r in failed_series}
    return categories, [
        ("Successful", [login_map.get(c, 0) for c in categories]),
        ("Failed", [failed_map.get(c, 0) for c in categories]),
    ]


# ---------------------------------------------------------------------------
# Insight generation — rule-based "data science agent"
# ---------------------------------------------------------------------------


def generate_insights(bundle):
    """bundle: dict of already-computed rows/metrics; every rule is defensive
    against missing keys so any subset of dashboards can reuse this. Returns
    a list of {severity, message} ordered most severe first."""
    insights = []

    for program in bundle.get("programs", []):
        award = float(program.get("award_hours") or 0)
        used = float(program.get("utilized_hours") or 0)
        completion = float(program.get("completion") or 0)
        used_pct = safe_pct(used, award)
        if award and used_pct >= 80 and completion < 60:
            insights.append({
                "severity": "Red",
                "message": f"{program.get('code')} has used {used_pct}% of award hours but completed only {completion}% of milestones.",
            })

    compliance_trend = bundle.get("complianceTrend") or []
    if len(compliance_trend) >= 2 and compliance_trend[-1]["value"] < compliance_trend[-2]["value"]:
        insights.append({
            "severity": "Amber",
            "message": f"Timesheet compliance dropped from {compliance_trend[-2]['value']}% to {compliance_trend[-1]['value']}% versus the previous period.",
        })

    overdue_critical = [
        i for i in bundle.get("issues", [])
        if str(i.get("priority")) == "Critical" and escalation_state(i) in ("Escalated", "Delayed")
    ]
    if overdue_critical:
        insights.append({
            "severity": "Red",
            "message": f"{len(overdue_critical)} critical issue(s) are overdue and need escalation.",
        })

    for lic in bundle.get("licenses", []):
        pct = safe_pct(float(lic.get("used_seats") or 0), float(lic.get("total_seats") or 0))
        if pct >= 90:
            insights.append({
                "severity": "Amber",
                "message": f"{lic.get('name')} license utilization is at {pct}%, license shortage risk exists.",
            })
        expiry = parse_date(lic.get("expiry_date"))
        if expiry and 0 <= (expiry - today()).days <= 30:
            insights.append({
                "severity": "Amber",
                "message": f"{lic.get('name')} license expires in {(expiry - today()).days} day(s) - renewal required.",
            })

    for commodity, pct in (bundle.get("maturityByCommodity") or {}).items():
        target = bundle.get("maturityTarget", 75)
        if pct < target:
            insights.append({
                "severity": "Amber",
                "message": f"Design maturity is {pct}% for {commodity}, below the {target}% monthly target.",
            })

    seats = bundle.get("seats") or []
    if seats:
        occ = seating_occupancy_pct(seats)
        if occ >= 95:
            insights.append({"severity": "Amber", "message": f"Seating occupancy is {occ}% — seating shortage risk exists."})

    resources = bundle.get("resources") or []
    overloaded = [r for r in resources if float(r.get("utilization") or 0) >= 95]
    if overloaded:
        insights.append({
            "severity": "Amber",
            "message": f"{len(overloaded)} designer(s) are at or above 95% utilization — overload risk.",
        })

    hardware = bundle.get("hardware") or []
    if hardware:
        unavailable = [h for h in hardware if str(h.get("status", "")).lower() not in ("available", "allocated")]
        if len(unavailable) / max(len(hardware), 1) >= 0.15:
            insights.append({"severity": "Amber", "message": f"{len(unavailable)} hardware asset(s) are unavailable or in repair — allocation risk."})

    severity_rank = {"Red": 0, "Amber": 1, "Green": 2}
    insights.sort(key=lambda item: severity_rank.get(item["severity"], 3))
    return insights


# ---------------------------------------------------------------------------
# Per-dashboard composition — each takes already-fetched raw rows and the
# parsed query dict, applies filters, and returns the KPI/chart/insight
# payload for that dashboard. No I/O.
# ---------------------------------------------------------------------------


def _milestones_by_program(milestones):
    grouped = {}
    for m in milestones:
        grouped.setdefault(m.get("program_code"), []).append(m)
    return grouped


def executive_analytics(data, query):
    programs = apply_filters(data.get("programs", []), query)
    resources = apply_filters(data.get("resources", []), query)
    timesheets = apply_filters(data.get("timesheets", []), query)
    issues = apply_filters(data.get("issues", []), query)
    design_status = apply_filters(data.get("designStatus", []), query)
    knowledge = apply_filters(data.get("knowledge", []), query)
    licenses = data.get("licenses", [])
    kpi_targets = data.get("kpiTargets", [])

    total_programs = len(programs)
    active_programs = sum(1 for p in programs if p.get("status") not in ("Delayed", "Closed"))
    delayed_programs = sum(1 for p in programs if p.get("status") == "Delayed")
    total_designers = len({r.get("name") for r in resources}) or len(resources)

    breakdown = timesheet_hour_breakdown(timesheets)
    design_maturity = design_maturity_pct(design_status)
    resource_util = resource_utilization_pct(resources)
    issue_closure = issue_closure_pct(issues)
    open_issues = sum(1 for i in issues if i.get("status") != "Closed")
    critical_issues = sum(1 for i in issues if i.get("priority") == "Critical" and i.get("status") != "Closed")

    knowledge_target = next((t.get("target_value") for t in kpi_targets if t.get("metric_key") == "knowledge_planned_docs"), 40) or 40
    knowledge_completion = knowledge_completion_pct(knowledge, knowledge_target)

    program_health_index = safe_pct(sum(1 for p in programs if p.get("health") == "Green"), total_programs)
    date_from, date_to = resolve_period(query)
    compliance_pct, expected_ts, submitted_ts = timesheet_compliance_pct(timesheets, total_designers, date_from, date_to)

    health_score = weighted_score([
        (program_health_index, 0.25),
        (resource_util, 0.15),
        (compliance_pct, 0.15),
        (issue_closure, 0.15),
        (design_maturity, 0.15),
        (knowledge_completion, 0.15),
    ])

    # Previous-period comparison for the headline percentage KPIs' trend arrow.
    prev_query = previous_period_query(query)
    prev_timesheets = apply_filters(data.get("timesheets", []), prev_query)
    prev_design_status = apply_filters(data.get("designStatus", []), prev_query)
    prev_issues = apply_filters(data.get("issues", []), prev_query)
    prev_knowledge = apply_filters(data.get("knowledge", []), prev_query)
    prev_breakdown = timesheet_hour_breakdown(prev_timesheets)
    prev_maturity = design_maturity_pct(prev_design_status)
    prev_closure = issue_closure_pct(prev_issues)
    prev_knowledge_completion = knowledge_completion_pct(prev_knowledge, knowledge_target)
    prev_from, prev_to = resolve_period(prev_query)
    prev_compliance_pct, _, _ = timesheet_compliance_pct(prev_timesheets, total_designers, prev_from, prev_to)
    prev_health_score = weighted_score([
        (program_health_index, 0.25), (resource_util, 0.15), (prev_compliance_pct, 0.15),
        (prev_closure, 0.15), (prev_maturity, 0.15), (prev_knowledge_completion, 0.15),
    ])

    legacy_kpis = [
        {
            "key": t.get("metric_key"),
            "name": t.get("label"),
            "value": t.get("manual_current_value"),
            "target": t.get("target_value"),
            "trend": t.get("trend_direction"),
            "status": t.get("status") or "Amber",
        }
        for t in kpi_targets if t.get("category") == "legacy"
    ]

    formula_kpis = [
        kpi_card("total_programs", "Total Programs", total_programs),
        kpi_card("active_programs", "Active Programs", active_programs),
        kpi_card("delayed_programs", "Delayed Programs", delayed_programs),
        kpi_card("total_designers", "Total Designers", total_designers),
        kpi_card("resource_utilization", "Resource Utilization %", resource_util, unit="%", target=85, green_at=70, amber_at=50),
        kpi_card("design_maturity", "Design Maturity %", design_maturity, unit="%", target=75, previous_value=prev_maturity),
        kpi_card("timesheet_compliance", "Timesheet Compliance %", compliance_pct, unit="%", target=95, previous_value=prev_compliance_pct, green_at=95, amber_at=85),
        kpi_card("nva_pct", "NVA %", breakdown["nvaPct"], unit="%", target=10, previous_value=prev_breakdown["nvaPct"], status=status_lower_is_better(breakdown["nvaPct"])),
        kpi_card("efficiency_pct", "Efficiency %", breakdown["efficiencyPct"], unit="%", target=85, previous_value=prev_breakdown["efficiencyPct"]),
        kpi_card("open_issues", "Open Issues", open_issues),
        kpi_card("critical_issues", "Critical Issues", critical_issues),
        kpi_card("knowledge_completion", "Knowledge Bank Completion %", knowledge_completion, unit="%", target=100, previous_value=prev_knowledge_completion),
        kpi_card("department_health", "Department Health Score", health_score, unit="%", target=85, previous_value=prev_health_score),
    ]

    maturity_by_commodity_rows = [{"label": k, "value": design_maturity_pct(v)} for k, v in _group_rows_by(design_status, "commodity").items()]

    insights = generate_insights({
        "programs": programs,
        "issues": issues,
        "licenses": licenses,
        "maturityByCommodity": {r["label"]: r["value"] for r in maturity_by_commodity_rows},
        "maturityTarget": 75,
        "complianceTrend": trend_by_week(timesheets, "work_date", weeks=8),
        "resources": resources,
    })

    achievement_categories, achievement_values = monthly_average(programs, "due_date", "completion", months=12)
    achievement_target_values = [100 for _ in achievement_categories]

    weekly_categories, weekly_series = multi_series_trend(timesheets, "work_date", HOUR_BUCKET_SERIES, granularity="week", periods=10)
    weekly_series_map = dict(weekly_series)
    weekly_efficiency = [safe_pct(p, p + n) for p, n in zip(weekly_series_map["Productive"], weekly_series_map["NVA"])]

    compliance_trend_cats, compliance_trend_vals = [], []
    for wk in trend_by_week(timesheets, "work_date", weeks=8):
        compliance_trend_cats.append(wk["label"])
    for cat in compliance_trend_cats:
        year, week = cat.split("-W")
        start = date.fromisocalendar(int(year), int(week), 1)
        end = date.fromisocalendar(int(year), int(week), 5)
        week_rows = [t for t in timesheets if (parse_date(t.get("work_date")) or date.min) >= start and (parse_date(t.get("work_date")) or date.max) <= end]
        pct, _, _ = timesheet_compliance_pct(week_rows, total_designers, start.isoformat(), end.isoformat())
        compliance_trend_vals.append(pct)

    return {
        "kpis": legacy_kpis,
        "formulaKpis": formula_kpis,
        "insights": insights,
        "charts": {
            "monthlyTargetVsAchievement": spec_combo(
                "Monthly Target vs Achievement", achievement_categories,
                [("Target", achievement_target_values), ("Achievement", achievement_values)],
                line=("Achievement %", achievement_values), target=100, target_label="Target 100%",
                granularity="month", unit="%",
                insight=f"Latest month achievement is {achievement_values[-1]}% against a 100% target." if achievement_values else "",
            ),
            "weeklyTrend": spec_combo(
                "Weekly Performance Trend", weekly_categories,
                [(name, data) for name, data in weekly_series],
                line=("Efficiency %", weekly_efficiency), granularity="week", unit="h", stacked=True,
                insight=f"Efficiency is {weekly_efficiency[-1] if weekly_efficiency else 0}% in the latest week." if weekly_efficiency else "",
            ),
            "programStatus": spec_donut("Program Status", group_count(programs, "status"), color_fn=lambda s: statusish_color(s)),
            "resourceUtilization": spec_hbar(
                "Resource Utilization", [{"label": r.get("name"), "value": r.get("utilization", 0)} for r in resources],
                x_axis="Utilization %", unit="%", target=85, target_label="Target 85%",
                status_fn=lambda r: health_from_pct(r["value"], 70, 50),
            ),
            "issuePriority": spec_donut("Issue Priority", group_count(issues, "priority"), color_fn=priority_color),
            "designMaturityProgress": spec_hbar(
                "Design Maturity by Commodity", maturity_by_commodity_rows, x_axis="Maturity %", unit="%",
                target=75, target_label="Target 75%", status_fn=lambda r: health_from_pct(r["value"], 85, 65),
            ),
            "timesheetComplianceTrend": spec_line_target(
                "Timesheet Compliance Trend", compliance_trend_cats, [("Compliance %", compliance_trend_vals)],
                target=95, target_label="Target 95%", granularity="week", unit="%",
                insight=f"Compliance is {compliance_trend_vals[-1] if compliance_trend_vals else 0}% against a 95% target." if compliance_trend_vals else "",
            ),
            "nvaBreakdown": spec_donut("NVA Breakdown", [
                {"label": "Productive", "value": breakdown["productiveHours"]},
                {"label": "NVA", "value": breakdown["nvaHours"]},
                {"label": "Leave", "value": breakdown["leaveHours"]},
                {"label": "Meeting", "value": breakdown["meetingHours"]},
                {"label": "Training", "value": breakdown["trainingHours"]},
                {"label": "Plant Support", "value": breakdown["plantSupportHours"]},
            ]),
            "oemProgramCount": spec_hbar("OEM-wise Program Count", group_count(programs, "oem"), x_axis="Programs"),
            "commodityWorkload": spec_hbar("Commodity-wise Workload", group_sum(programs, "commodity", "utilized_hours"), x_axis="Hours", unit="h"),
            "health": spec_donut("Program Health", group_count(programs, "health"), color_fn=lambda s: s),
            "departmentHealthGauge": spec_gauge("Department Health Score", health_score, target=85,
                                                 insight=f"Department health is {health_score}%, {'on target' if health_score >= 85 else 'below the 85% target'}."),
        },
        "programs": programs,
        "resources": resources,
        "timesheets": timesheets,
        "issues": with_escalation(issues),
        "designStatus": design_status,
        "meta": {"expectedTimesheets": expected_ts, "submittedTimesheets": submitted_ts},
    }


def statusish_color(value):
    text = str(value or "").lower()
    if any(k in text for k in ("green", "track", "closed", "complete", "approved")):
        return "Green"
    if any(k in text for k in ("red", "delayed", "critical", "blocked")):
        return "Red"
    if any(k in text for k in ("amber", "risk", "wip", "pending")):
        return "Amber"
    return "Blue"


def priority_color(value):
    text = str(value or "").lower()
    if text == "critical":
        return "Red"
    if text == "high":
        return "Amber"
    if text == "medium":
        return "Blue"
    return "Green"


def _group_rows_by(rows, field):
    grouped = {}
    for row in rows:
        grouped.setdefault(row.get(field) or "Unspecified", []).append(row)
    return grouped


def programs_analytics(data, query):
    programs = apply_filters(data.get("programs", []), query)
    milestones = data.get("milestones", [])
    by_program = _milestones_by_program(milestones)

    for program in programs:
        program_milestones = by_program.get(program.get("code"), [])
        program["progressPct"] = program_progress_pct(program_milestones) if program_milestones else program.get("completion", 0)
        program["remainingHours"] = remaining_hours(program.get("award_hours"), program.get("utilized_hours"))
        program["utilizationPct"] = utilization_pct(program.get("utilized_hours"), program.get("award_hours"))

    total_award = sum(float(p.get("award_hours") or 0) for p in programs)
    total_used = sum(float(p.get("utilized_hours") or 0) for p in programs)
    total_billable = sum(float(p.get("billable_hours") or 0) for p in programs)
    total_non_billable = sum(float(p.get("non_billable_hours") or 0) for p in programs)
    wip = sum(1 for p in programs if p.get("status") == "WIP")
    completed = sum(1 for p in programs if p.get("status") == "Closed")
    delayed = sum(1 for p in programs if p.get("status") == "Delayed")
    delayed_milestones = sum(1 for m in milestones if m.get("status") == "Delayed")
    program_util_pct = utilization_pct(total_used, total_award)
    program_health_score = safe_pct(sum(1 for p in programs if p.get("health") == "Green"), len(programs))
    avg_progress = round(safe_div(sum(p["progressPct"] for p in programs), len(programs)), 1)

    formula_kpis = [
        kpi_card("award_hours", "Award Hours", round(total_award, 1), unit="h"),
        kpi_card("utilized_hours", "Utilized Hours", round(total_used, 1), unit="h"),
        kpi_card("remaining_hours", "Remaining Hours", round(total_award - total_used, 1), unit="h"),
        kpi_card("billable_hours", "Billable Hours", round(total_billable, 1), unit="h"),
        kpi_card("non_billable_hours", "Non-Billable Hours", round(total_non_billable, 1), unit="h"),
        kpi_card("program_progress", "Avg Program Progress %", avg_progress, unit="%", target=100),
        kpi_card("program_utilization", "Program Utilization %", program_util_pct, unit="%", target=90, green_at=75, amber_at=60),
        kpi_card("delayed_milestones", "Delayed Milestone Count", delayed_milestones),
        kpi_card("program_health", "Program Health Score", program_health_score, unit="%", target=90),
        kpi_card("wip_programs", "WIP Programs", wip),
        kpi_card("completed_programs", "Completed Programs", completed),
        kpi_card("delayed_programs", "Delayed Programs", delayed),
    ]

    insights = generate_insights({"programs": programs})

    oem_progress_rows = [{"label": k, "value": round(safe_div(sum(p["progressPct"] for p in v), len(v)), 1)} for k, v in _group_rows_by(programs, "oem").items()]
    billable_by_commodity = _group_rows_by(programs, "commodity")

    return {
        "kpis": formula_kpis,
        "insights": insights,
        "charts": {
            "awardVsUtilized": spec_combo(
                "Award vs Utilized Hours", [p.get("code") for p in programs],
                [("Award", [p.get("award_hours") for p in programs]), ("Utilized", [p.get("utilized_hours") for p in programs])],
                line=("Utilization %", [p["utilizationPct"] for p in programs]), target=90, target_label="Target 90%", unit="h",
                insight=f"Portfolio utilization is {program_util_pct}% of award hours." if programs else "",
            ),
            "plannedVsActual": spec_gantt("Planned vs Actual Milestones", _gantt_items(milestones)),
            "programProgress": spec_hbar(
                "Program-wise Progress", [{"label": p.get("code"), "value": p["progressPct"]} for p in programs],
                x_axis="Progress %", unit="%", target=100, status_fn=lambda r: health_from_pct(r["value"], 90, 60),
            ),
            "oemProgress": spec_hbar("OEM-wise Progress %", oem_progress_rows, x_axis="Progress %", unit="%"),
            "commodityHours": spec_stacked(
                "Commodity-wise Hours (Billable vs Non-Billable)",
                list(billable_by_commodity.keys()),
                [
                    ("Billable", [round(sum(float(p.get("billable_hours") or 0) for p in rows), 1) for rows in billable_by_commodity.values()]),
                    ("Non-Billable", [round(sum(float(p.get("non_billable_hours") or 0) for p in rows), 1) for rows in billable_by_commodity.values()]),
                ],
            ),
            "billableVsNonBillable": spec_donut("Billable vs Non-Billable", [{"label": "Billable", "value": round(total_billable, 1)}, {"label": "Non-Billable", "value": round(total_non_billable, 1)}]),
            "milestoneStatus": spec_stacked(
                "Milestone Status by Program", [code for code in by_program.keys()],
                [
                    (status, [sum(1 for m in by_program[code] if m.get("status") == status) for code in by_program.keys()])
                    for status in ["Completed", "WIP", "Pending", "Delayed"]
                ],
            ),
            "timeline": [{"label": p.get("code"), "milestone": p.get("milestone"), "start": p.get("start_date"), "due": p.get("due_date"), "progress": p["progressPct"]} for p in programs],
            "monthlyUtilizationTrend": spec_combo(
                "Monthly Utilization Trend",
                *_monthly_available_used(programs, months=12),
                target=90, target_label="Target 90%", unit="h", granularity="month",
            ),
            "statusSplit": spec_donut("WIP / Completed / Delayed", [{"label": "WIP", "value": wip}, {"label": "Completed", "value": completed}, {"label": "Delayed", "value": delayed}], color_fn=statusish_color),
            "programHealthGauge": spec_gauge("Program Health Score", program_health_score, target=90, insight=f"{program_health_score}% of programs are Green."),
        },
        "programs": programs,
        "milestones": milestones,
    }


def _monthly_available_used(programs, months=12):
    """Buckets programs by due-date month; 'available' approximates the
    award-hours pace for that month, 'used' the utilized-hours pace -- gives
    the Monthly Utilization Trend chart real bar+line data instead of a bare
    line of raw hours."""
    categories, series = multi_series_trend(
        programs, "due_date",
        [("Available Hours", lambda p: float(p.get("award_hours") or 0) / 12.0), ("Used Hours", lambda p: float(p.get("utilized_hours") or 0) / 12.0)],
        granularity="month", periods=months,
    )
    series_map = dict(series)
    utilization_line = [safe_pct(u, a) for u, a in zip(series_map["Used Hours"], series_map["Available Hours"])]
    return categories, [("Available Hours", series_map["Available Hours"]), ("Used Hours", series_map["Used Hours"])], ("Utilization %", utilization_line)


def timesheets_analytics(data, query):
    timesheets = apply_filters(data.get("timesheets", []), query)
    resources = data.get("resources", [])
    designer_count = len({r.get("name") for r in resources}) or 1
    date_from, date_to = resolve_period(query)

    breakdown = timesheet_hour_breakdown(timesheets)
    compliance_pct, expected_ts, submitted_ts = timesheet_compliance_pct(timesheets, designer_count, date_from, date_to)
    approved = sum(1 for t in timesheets if t.get("lead_approval") == "Approved")
    rejected = sum(1 for t in timesheets if t.get("lead_approval") == "Rejected")
    pending_approvals = sum(1 for t in timesheets if t.get("lead_approval") == "Pending")
    daily_submitted = len({(t.get("designer"), str(t.get("work_date"))[:10]) for t in timesheets if str(t.get("work_date"))[:10] == today().isoformat()})
    designer_hours = group_sum(timesheets, "designer", "working_hours")
    productivity_score = safe_pct(breakdown["productiveHours"], breakdown["totalLoggedHours"])

    prev_timesheets = apply_filters(data.get("timesheets", []), previous_period_query(query))
    prev_breakdown = timesheet_hour_breakdown(prev_timesheets)
    prev_from, prev_to = resolve_period(previous_period_query(query))
    prev_compliance_pct, _, _ = timesheet_compliance_pct(prev_timesheets, designer_count, prev_from, prev_to)

    formula_kpis = [
        kpi_card("daily_submitted", "Daily Submitted Timesheets", daily_submitted),
        kpi_card("expected_timesheets", "Expected Timesheets", expected_ts),
        kpi_card("pending_approvals", "Pending Approvals", pending_approvals),
        kpi_card("approved_hours", "Approved Hours", round(sum(float(t.get("working_hours") or 0) for t in timesheets if t.get("lead_approval") == "Approved"), 1), unit="h"),
        kpi_card("rejected_hours", "Rejected Hours", round(sum(float(t.get("working_hours") or 0) for t in timesheets if t.get("lead_approval") == "Rejected"), 1), unit="h"),
        kpi_card("productive_hours", "Productive Hours", breakdown["productiveHours"], unit="h"),
        kpi_card("nva_hours", "NVA Hours", breakdown["nvaHours"], unit="h"),
        kpi_card("leave_hours", "Leave Hours", breakdown["leaveHours"], unit="h"),
        kpi_card("meeting_hours", "Meeting Hours", breakdown["meetingHours"], unit="h"),
        kpi_card("training_hours", "Training Hours", breakdown["trainingHours"], unit="h"),
        kpi_card("plant_support_hours", "Plant Support Hours", breakdown["plantSupportHours"], unit="h"),
        kpi_card("efficiency_pct", "Efficiency %", breakdown["efficiencyPct"], unit="%", target=85, previous_value=prev_breakdown["efficiencyPct"]),
        kpi_card("nva_pct_ts", "NVA %", breakdown["nvaPct"], unit="%", target=10, previous_value=prev_breakdown["nvaPct"], status=status_lower_is_better(breakdown["nvaPct"])),
        kpi_card("timesheet_compliance", "Timesheet Compliance %", compliance_pct, unit="%", target=95, previous_value=prev_compliance_pct, green_at=95, amber_at=85),
        kpi_card("productivity_score", "Designer Productivity Score", productivity_score, unit="%", target=85),
    ]

    insights = generate_insights({"complianceTrend": trend_by_week(timesheets, "work_date", weeks=8)})

    # Continuous business-day range (not "only days that happen to have a
    # row") so a day with zero submissions shows as a real zero instead of a
    # silently-skipped gap, and counts are deduped per designer -- a
    # designer logging 2 rows the same day (e.g. a design task + a meeting)
    # must still count as one submitted timesheet, matching
    # timesheet_compliance_pct's own definition. See docs/graph_issue_log.md.
    daily_cats = _recent_business_days(14)
    submitted_by_day = {}
    for t in timesheets:
        d = parse_date(t.get("work_date"))
        if not d:
            continue
        submitted_by_day.setdefault(d.isoformat(), set()).add(t.get("designer"))
    daily_submitted_counts = [len(submitted_by_day.get(day, set())) for day in daily_cats]
    daily_expected = [designer_count for _ in daily_cats]
    daily_compliance = [safe_pct(s, designer_count) for s in daily_submitted_counts]

    weekly_cats, weekly_series = multi_series_trend(timesheets, "work_date", HOUR_BUCKET_SERIES, granularity="week", periods=10)
    weekly_map = dict(weekly_series)
    weekly_efficiency = [safe_pct(p, p + n) for p, n in zip(weekly_map["Productive"], weekly_map["NVA"])]

    monthly_cats, monthly_hours_series = multi_series_trend(
        timesheets, "work_date",
        [
            ("Actual", lambda t: float(t.get("working_hours") or 0)),
            ("Approved", lambda t: float(t.get("working_hours") or 0) if t.get("lead_approval") == "Approved" else 0.0),
            ("Rejected", lambda t: float(t.get("working_hours") or 0) if t.get("lead_approval") == "Rejected" else 0.0),
        ],
        # 6 months, not 12: aligned with the ~4-month dense seeding window
        # (see seed_data._seed_timesheets) so most bars shown are actually
        # densely populated instead of mostly-historical/sparse.
        granularity="month", periods=6,
    )
    monthly_map = dict(monthly_hours_series)
    monthly_planned = [_planned_hours_for_period(k, designer_count) for k in monthly_cats]
    monthly_utilization = [safe_pct(a, p) for a, p in zip(monthly_map["Actual"], monthly_planned)]

    yearly_cats, yearly_series = _department_performance_trend(timesheets, data.get("designStatus", []), data.get("issues", []), designer_count, quarters=6)

    return {
        "kpis": formula_kpis,
        "insights": insights,
        "charts": {
            "dailySubmissionTrend": spec_combo(
                "Daily Submitted vs Expected", daily_cats,
                [("Submitted", daily_submitted_counts), ("Expected", daily_expected)],
                line=("Compliance %", daily_compliance), target=95, target_label="Target 95%",
                granularity="day",
                insight=f"Compliance is {daily_compliance[-1] if daily_compliance else 0}% on the latest day tracked." if daily_compliance else "",
            ),
            "weeklyHours": spec_combo(
                "Weekly Hours Breakdown", weekly_cats, weekly_series,
                line=("Efficiency %", weekly_efficiency), granularity="week", unit="h", stacked=True,
                insight=f"Efficiency is {weekly_efficiency[-1] if weekly_efficiency else 0}% in the latest week." if weekly_efficiency else "",
            ),
            "monthlyHours": spec_combo(
                "Monthly Planned vs Actual", monthly_cats,
                [("Planned", monthly_planned), ("Actual", monthly_map["Actual"]), ("Approved", monthly_map["Approved"]), ("Rejected", monthly_map["Rejected"])],
                line=("Utilization %", monthly_utilization), target=90, target_label="Target 90%", granularity="month", unit="h",
            ),
            "yearlyTrend": spec_multiline("Yearly Performance Trend", yearly_cats, yearly_series, granularity="quarter"),
            "designerHours": spec_hbar("Designer-wise Hours", designer_hours, x_axis="Hours", unit="h"),
            "productiveVsNva": spec_donut("Productive vs NVA", [{"label": "Productive", "value": breakdown["productiveHours"]}, {"label": "NVA", "value": breakdown["nvaHours"]}], color_fn=lambda l: "Green" if l == "Productive" else "Red"),
            "approvedVsRejected": spec_donut("Approved vs Rejected vs Pending", [{"label": "Approved", "value": approved}, {"label": "Rejected", "value": rejected}, {"label": "Pending", "value": pending_approvals}], color_fn=statusish_color),
            "nvaActivityBreakdown": spec_pareto("NVA Activity Breakdown", group_sum([t for t in timesheets if float(t.get("nva_hours") or 0) > 0], "nva_activity", "nva_hours")),
            "categoryBreakdown": spec_donut("Leave / Meeting / Training / Plant Support", [
                {"label": "Leave", "value": breakdown["leaveHours"]},
                {"label": "Meeting", "value": breakdown["meetingHours"]},
                {"label": "Training", "value": breakdown["trainingHours"]},
                {"label": "Plant Support", "value": breakdown["plantSupportHours"]},
            ]),
            "productivityRanking": spec_hbar("Designer Productivity Ranking", sorted(designer_hours, key=lambda r: -r["value"])[:10], x_axis="Hours", unit="h"),
        },
        "timesheets": timesheets,
    }


def resources_analytics(data, query):
    resources = apply_filters(data.get("resources", []), query)
    licenses = data.get("licenses", [])
    hardware = data.get("hardware", [])
    seats = data.get("seating", [])
    vendors = data.get("vendors", [])
    programs = data.get("programs", [])
    timesheets = data.get("timesheets", [])

    total_designers = len(resources)
    available = sum(1 for r in resources if r.get("availability") == "Available")
    allocated = sum(1 for r in resources if r.get("availability") == "Allocated")
    overloaded = sum(1 for r in resources if float(r.get("utilization") or 0) >= 95)
    resource_util = resource_utilization_pct(resources)
    license_util = license_utilization_pct(licenses)
    expired_licenses = sum(1 for l in licenses if str(l.get("status", "")).lower() in ("expired", "blocked"))
    hardware_allocated = sum(1 for h in hardware if h.get("status") == "Allocated")
    workstation_available = sum(1 for h in hardware if h.get("status") == "Available")
    seat_occupancy = seating_occupancy_pct(seats)
    contract_usage = sum(1 for r in resources if r.get("contract_house"))

    formula_kpis = [
        kpi_card("designer_headcount", "Designer Headcount", total_designers),
        kpi_card("available_designers", "Available Designers", available),
        kpi_card("allocated_designers", "Allocated Designers", allocated),
        kpi_card("overloaded_designers", "Overloaded Designers", overloaded),
        kpi_card("resource_utilization", "Resource Utilization %", resource_util, unit="%", target=85, green_at=70, amber_at=50),
        kpi_card("software_license_usage", "Software License Usage %", license_util, unit="%", target=90, amber_at=70),
        kpi_card("expired_licenses", "Expired License Count", expired_licenses),
        kpi_card("hardware_allocation", "Hardware Allocation", hardware_allocated),
        kpi_card("workstation_availability", "Workstation Availability", workstation_available),
        kpi_card("seating_occupancy", "Seating Occupancy %", seat_occupancy, unit="%", target=90, amber_at=70),
        kpi_card("contract_house_usage", "Contract House Usage", contract_usage),
        kpi_card("resource_shortage_alert", "Resource Shortage Alerts", (1 if license_util >= 90 else 0) + (1 if seat_occupancy >= 95 else 0) + (1 if overloaded else 0)),
    ]

    insights = generate_insights({"licenses": licenses, "resources": resources, "seats": seats, "hardware": hardware})

    heatmap_designers, heatmap_commodities, heatmap_matrix, heatmap_commodities_full = _designer_commodity_heatmap(timesheets, programs)

    return {
        "kpis": formula_kpis,
        "insights": insights,
        "charts": {
            "resourceLoading": spec_hbar(
                "Resource Loading (Utilization %)", [{"label": r.get("name"), "value": r.get("utilization", 0)} for r in resources],
                x_axis="Utilization %", unit="%", target=85, target_label="Target 85%",
                status_fn=lambda r: health_from_pct(r["value"], 70, 50) if r["value"] <= 100 else "Red",
            ),
            "allocationByProgram": spec_donut("Allocation by Role", group_count(resources, "role")),
            "skillMatrix": spec_hbar("Competency Count", group_count(resources, "competency"), x_axis="Designers"),
            "skillHeatmap": spec_heatmap("Designer x Commodity Hours Heatmap", heatmap_designers, heatmap_commodities, heatmap_matrix, unit="h",
                                          cols_full=heatmap_commodities_full,
                                          insight="Cell intensity = hours logged by that designer on that commodity. Hover a column header for its full name."),
            "licenseUsage": spec_hbar(
                "Software License Usage %", [{"label": l.get("name"), "value": safe_pct(l.get("used_seats"), l.get("total_seats"))} for l in licenses],
                x_axis="Usage %", unit="%", target=90, target_label="Shortage risk at 90%",
                status_fn=lambda r: health_from_pct(r["value"], 90, 70) if r["value"] < 90 else "Red",
            ),
            "licenseExpiryTimeline": sorted([{"label": l.get("name"), "value": l.get("expiry_date")} for l in licenses], key=lambda r: r["value"] or "")[:10],
            "hardwareAllocation": spec_donut("Hardware Allocation", group_count(hardware, "status"), color_fn=statusish_color),
            "seatingOccupancy": spec_donut("Seating Occupancy", group_count(seats, "status"), color_fn=statusish_color),
            "contractHouseUsage": spec_hbar("Contract House Usage", [{"label": v.get("name"), "value": v.get("headcount", 0)} for v in vendors], x_axis="Headcount"),
            "resourceShortage": spec_hbar(
                "Resource Shortage Risk", [{"label": "License", "value": license_util}, {"label": "Seating", "value": seat_occupancy}, {"label": "Resource", "value": resource_util}],
                x_axis="%", unit="%", status_fn=lambda r: health_from_pct(r["value"], 85, 65) if r["value"] < 100 else "Red",
            ),
        },
        "resources": resources,
        "licenses": licenses,
        "hardware": hardware,
        "seating": seats,
        "vendors": vendors,
    }


def design_status_analytics(data, query):
    rows = apply_filters(data.get("designStatus", []), query)
    total = len(rows)
    open_items = sum(1 for r in rows if r.get("status") == "Open")
    wip_items = sum(1 for r in rows if r.get("status") == "WIP")
    closed_items = sum(1 for r in rows if r.get("status") == "Closed")
    delayed_items = sum(1 for r in rows if r.get("status") == "Delayed")
    maturity = design_maturity_pct(rows)
    weekly_progress = round(safe_div(sum(r.get("progress", 0) for r in rows if r.get("cadence") == "Weekly"), max(sum(1 for r in rows if r.get("cadence") == "Weekly"), 1)), 1)
    monthly_health = round(safe_div(sum(r.get("progress", 0) for r in rows if r.get("cadence") == "Monthly"), max(sum(1 for r in rows if r.get("cadence") == "Monthly"), 1)), 1)

    prev_rows = apply_filters(data.get("designStatus", []), previous_period_query(query))
    prev_maturity = design_maturity_pct(prev_rows)

    formula_kpis = [
        kpi_card("total_design_items", "Total Design Items", total),
        kpi_card("open_items", "Open Items", open_items),
        kpi_card("wip_items", "WIP Items", wip_items),
        kpi_card("closed_items", "Closed Items", closed_items),
        kpi_card("delayed_items", "Delayed Items", delayed_items),
        kpi_card("design_maturity", "Design Maturity %", maturity, unit="%", target=75, previous_value=prev_maturity),
        kpi_card("weekly_progress", "Weekly Design Progress", weekly_progress, unit="%", target=80),
        kpi_card("monthly_health", "Monthly Design Health", monthly_health, unit="%", target=80),
    ]

    maturity_by_commodity_rows = [{"label": k, "value": design_maturity_pct(v)} for k, v in _group_rows_by(rows, "commodity").items()]
    insights = generate_insights({"maturityByCommodity": {r["label"]: r["value"] for r in maturity_by_commodity_rows}, "maturityTarget": 75})

    status_by_commodity = _group_rows_by(rows, "commodity")
    statuses = ["Open", "WIP", "Closed", "Delayed"]

    return {
        "kpis": formula_kpis,
        "insights": insights,
        "charts": {
            "statusSplit": spec_stacked(
                "Open / WIP / Closed / Delayed by Commodity", list(status_by_commodity.keys()),
                [(status, [sum(1 for r in items if r.get("status") == status) for items in status_by_commodity.values()]) for status in statuses],
            ),
            "maturityProgress": spec_hbar("Design Maturity % by Commodity", maturity_by_commodity_rows, x_axis="Maturity %", unit="%",
                                           target=75, target_label="Target 75%", status_fn=lambda r: health_from_pct(r["value"], 85, 65)),
            "weeklyProgress": spec_line_target("Weekly Design Progress", *trend_by_week_labels_values(rows, "updated_at", "progress", weeks=8),
                                                target=80, target_label="Target 80%", granularity="week", unit="%"),
            "monthlyHealth": spec_line_target("Monthly Design Health", *trend_by_month_labels_values(rows, "updated_at", "progress", months=12),
                                               target=80, target_label="Target 80%", granularity="month", unit="%"),
            "byProgram": spec_hbar("Status by Program", group_count(rows, "program_code"), x_axis="Items"),
            "byCommodity": spec_hbar("Status by Commodity", group_count(rows, "commodity"), x_axis="Items"),
            "byOwner": spec_hbar("Status by Owner", group_count(rows, "owner"), x_axis="Items"),
            "delayedAging": spec_hbar("Delayed Items by Commodity", group_count([r for r in rows if r.get("status") == "Delayed"], "commodity"), x_axis="Delayed Items", status_fn=lambda r: "Red"),
            "checklistCompletion": spec_hbar("Checklist Completion", [{"label": r.get("name"), "value": r.get("progress", 0)} for r in rows if "checklist" in str(r.get("name", "")).lower()], x_axis="Progress %", unit="%"),
            "designMaturityGauge": spec_gauge("Design Maturity %", maturity, target=75, insight=f"{maturity}% closed against a 75% maturity target."),
        },
        "designStatus": rows,
    }


def trend_by_week_labels_values(rows, date_field, value_field, weeks=8):
    series = trend_by_week(rows, date_field, value_field, weeks=weeks)
    return [r["label"] for r in series], [("Progress %", [r["value"] for r in series])]


def trend_by_month_labels_values(rows, date_field, value_field, months=12):
    series = trend_by_month(rows, date_field, value_field, months=months)
    return [r["label"] for r in series], [("Progress %", [r["value"] for r in series])]


def issues_analytics(data, query):
    issues = apply_filters(data.get("issues", []), query)
    enriched = with_escalation(issues)
    program_lookup = {p.get("code"): p for p in data.get("programs", [])}
    for issue in enriched:
        program = program_lookup.get(issue.get("program_code"), {})
        issue["oem"] = program.get("oem", "Unspecified")
        issue["commodity"] = program.get("commodity", "Unspecified")
    total = len(enriched)
    open_issues = sum(1 for i in enriched if i.get("status") == "Open")
    wip_issues = sum(1 for i in enriched if i.get("status") == "WIP")
    closed_issues = sum(1 for i in enriched if i.get("status") == "Closed")
    critical_issues = sum(1 for i in enriched if i.get("priority") == "Critical")
    delayed_issues = sum(1 for i in enriched if i["escalationState"] == "Delayed")
    escalated_issues = sum(1 for i in enriched if i["escalationState"] == "Escalated")
    closure_pct = issue_closure_pct(enriched)
    open_ages = [i["agingDays"] for i in enriched if i.get("status") != "Closed"]
    avg_aging = round(sum(open_ages) / len(open_ages), 1) if open_ages else 0

    prev_issues = with_escalation(apply_filters(data.get("issues", []), previous_period_query(query)))
    prev_closure_pct = issue_closure_pct(prev_issues)

    formula_kpis = [
        kpi_card("total_issues", "Total Issues", total),
        kpi_card("open_issues", "Open Issues", open_issues),
        kpi_card("wip_issues", "WIP Issues", wip_issues),
        kpi_card("closed_issues", "Closed Issues", closed_issues),
        kpi_card("critical_issues", "Critical Issues", critical_issues),
        kpi_card("delayed_issues", "Delayed Issues", delayed_issues),
        kpi_card("escalated_issues", "Escalated Issues", escalated_issues),
        kpi_card("issue_closure", "Issue Closure %", closure_pct, unit="%", target=90, previous_value=prev_closure_pct, green_at=90, amber_at=75),
        kpi_card("avg_aging_days", "Average Aging Days", avg_aging, unit="d", target=5, status=status_lower_is_better(avg_aging, green_max=3, amber_max=7)),
    ]

    insights = generate_insights({"issues": issues})

    weekly_cats, weekly_series = multi_series_trend(
        enriched, "created_at",
        [
            ("Closed", lambda i: 1.0 if i.get("status") == "Closed" else 0.0),
            ("Open", lambda i: 1.0 if i.get("status") == "Open" else 0.0),
            ("WIP", lambda i: 1.0 if i.get("status") == "WIP" else 0.0),
            ("Delayed", lambda i: 1.0 if i.get("escalationState") == "Delayed" else 0.0),
        ],
        granularity="week", periods=10,
    )
    weekly_map = dict(weekly_series)
    total_per_week = [c + o + w for c, o, w in zip(weekly_map["Closed"], weekly_map["Open"], weekly_map["WIP"])]
    closure_trend_pct = [safe_pct(c, t) for c, t in zip(weekly_map["Closed"], total_per_week)]

    return {
        "kpis": formula_kpis,
        "insights": insights,
        "charts": {
            "ownerWiseCount": spec_pareto("Owner-wise Issue Count", group_count(enriched, "owner")),
            "priorityWise": spec_donut("Priority-wise Issues", group_count(enriched, "priority"), color_fn=priority_color),
            "agingReport": spec_hbar("Aging Report", aging_buckets(enriched), x_axis="Open Issues",
                                      status_fn=lambda r: {"0-2 days": "Green", "3-5 days": "Amber", "6-10 days": "Red", "11+ days": "Red"}.get(r["label"], "Blue")),
            "escalationChart": spec_donut("Escalation State", group_count(enriched, "escalationState"),
                                           color_fn=lambda s: {"Escalated": "Red", "Warning": "Amber", "Delayed": "Red", "None": "Green"}.get(s, "Blue")),
            "designReviewPoints": spec_hbar("Design Review Points by Program", group_count([i for i in enriched if i.get("category") == "Design Review Point"], "program_code"), x_axis="Points"),
            "closureTrend": spec_combo(
                "Closure Trend", weekly_cats, [("Closed", weekly_map["Closed"]), ("Open", weekly_map["Open"])],
                line=("Closure %", closure_trend_pct), target=90, target_label="Target 90%", granularity="week",
                insight=f"Closure rate is {closure_trend_pct[-1] if closure_trend_pct else 0}% in the latest week against a 90% target." if closure_trend_pct else "",
            ),
            "openVsClosedTrend": spec_stacked(
                "Open vs Closed Trend", weekly_cats,
                [("Open", weekly_map["Open"]), ("WIP", weekly_map["WIP"]), ("Closed", weekly_map["Closed"]), ("Delayed", weekly_map["Delayed"])],
                granularity="week", insight="Backlog composition by week -- watch for a growing Open+Delayed share.",
            ),
            "programWise": spec_hbar("Program-wise Issues", group_count(enriched, "program_code"), x_axis="Issues"),
            "oemWise": spec_hbar("OEM-wise Issues", group_count(enriched, "oem"), x_axis="Issues"),
            "commodityWise": spec_hbar("Commodity-wise Issues", group_count(enriched, "commodity"), x_axis="Issues"),
            "categoryWise": spec_hbar("Category-wise Issues", group_count(enriched, "category"), x_axis="Issues"),
            "closureGauge": spec_gauge("Issue Closure %", closure_pct, target=90, green_at=90, amber_at=75, insight=f"{closure_pct}% closed against a 90% target."),
        },
        "issues": enriched,
    }


def knowledge_analytics(data, query):
    docs = apply_filters(data.get("knowledge", []), query)
    kpi_targets = data.get("kpiTargets", [])
    planned = next((t.get("target_value") for t in kpi_targets if t.get("metric_key") == "knowledge_planned_docs"), 40) or 40

    total = len(docs)
    approved = sum(1 for d in docs if d.get("status") == "Approved")
    pending = sum(1 for d in docs if d.get("status") == "Pending Review")
    rejected = sum(1 for d in docs if d.get("status") == "Rejected")
    training = sum(1 for d in docs if "Training" in str(d.get("category", "")))
    cad_standards = sum(1 for d in docs if "CAD" in str(d.get("category", "")))
    best_practices = sum(1 for d in docs if "Best Practices" in str(d.get("category", "")))
    lessons = sum(1 for d in docs if "Lessons" in str(d.get("category", "")))
    completion = knowledge_completion_pct(docs, planned)
    most_viewed = sorted(docs, key=lambda d: -(d.get("views") or 0))[:5]
    total_views = sum(int(d.get("views") or 0) for d in docs)

    formula_kpis = [
        kpi_card("total_documents", "Total Documents", total),
        kpi_card("uploaded_documents", "Uploaded Documents", total),
        kpi_card("approved_documents", "Approved Documents", approved),
        kpi_card("pending_documents", "Pending Review Documents", pending),
        kpi_card("rejected_documents", "Rejected Documents", rejected),
        kpi_card("training_material", "Training Material Count", training),
        kpi_card("cad_standards", "CAD Standards Count", cad_standards),
        kpi_card("best_practices", "Best Practices Count", best_practices),
        kpi_card("lessons_learnt", "Lessons Learnt Count", lessons),
        kpi_card("knowledge_completion", "Knowledge Completion %", completion, unit="%", target=100),
        kpi_card("search_count", "Search Count", total_views),
    ]

    # Upload Trend (this month's activity mix) vs Monthly Growth (cumulative
    # base size over time) were previously the exact same trend_by_month()
    # call with only the title changed -- see docs/graph_issue_log.md
    # GRAPH-065. They now answer genuinely different questions.
    upload_cats, upload_series = multi_series_trend(
        docs, "created_at",
        [
            ("Uploaded", lambda d: 1.0),
            ("Approved", lambda d: 1.0 if d.get("status") == "Approved" else 0.0),
            ("Pending Review", lambda d: 1.0 if d.get("status") == "Pending Review" else 0.0),
            ("Rejected", lambda d: 1.0 if d.get("status") == "Rejected" else 0.0),
        ],
        granularity="month", periods=12,
    )
    upload_map = dict(upload_series)
    cumulative_approved = []
    running = 0
    all_months_sorted = sorted({parse_date(d.get("created_at")).strftime("%Y-%m") for d in docs if parse_date(d.get("created_at"))})
    approved_by_month = {}
    for d in docs:
        parsed = parse_date(d.get("created_at"))
        if parsed and d.get("status") == "Approved":
            key = f"{parsed.year}-{parsed.month:02d}"
            approved_by_month[key] = approved_by_month.get(key, 0) + 1
    for key in all_months_sorted[-12:]:
        running += approved_by_month.get(key, 0)
        cumulative_approved.append(running)

    return {
        "kpis": formula_kpis,
        "insights": [],
        "charts": {
            "uploadTrend": spec_combo(
                "Upload Trend", upload_cats,
                [("Uploaded", upload_map["Uploaded"]), ("Approved", upload_map["Approved"]), ("Pending Review", upload_map["Pending Review"]), ("Rejected", upload_map["Rejected"])],
                line=("Knowledge Completion %", [safe_pct(a, planned) for a in upload_map["Approved"]]), granularity="month",
                insight="Monthly upload volume split by approval outcome.",
            ),
            "approvedVsPending": spec_donut("Approved vs Pending vs Rejected", [{"label": "Approved", "value": approved}, {"label": "Pending Review", "value": pending}, {"label": "Rejected", "value": rejected}], color_fn=statusish_color),
            "completionProgress": spec_gauge("Knowledge Completion %", completion, target=100, insight=f"{approved} of {planned} planned documents approved."),
            "departmentUsage": spec_hbar("Department Usage", group_count(docs, "department"), x_axis="Documents"),
            "categoryChart": spec_hbar("Category Breakdown", group_count(docs, "category"), x_axis="Documents"),
            "mostViewed": spec_hbar("Most Viewed Documents", [{"label": d.get("title"), "value": d.get("views", 0)} for d in most_viewed], x_axis="Views"),
            "searchAnalytics": spec_hbar("Search Analytics", [{"label": d.get("title"), "value": d.get("views", 0)} for d in docs[:10]], x_axis="Views"),
            "monthlyGrowth": spec_area(
                "Cumulative Knowledge Base Growth", all_months_sorted[-12:], [("Approved Documents (Cumulative)", cumulative_approved)],
                granularity="month",
                insight=f"Approved knowledge base has grown to {cumulative_approved[-1] if cumulative_approved else 0} documents." if cumulative_approved else "",
            ),
        },
        "knowledge": docs,
    }


def admin_analytics(data, query):
    users = data.get("users", [])
    audit_logs = apply_filters(data.get("auditLogs", []), query)

    total_users = len(users)
    active_users = sum(1 for u in users if u.get("status") == "Active")
    inactive_users = total_users - active_users
    role_counts = group_count(users, "role")
    login_events = [a for a in audit_logs if a.get("action") == "login"]
    failed_logins = [a for a in audit_logs if a.get("action") == "login_failed"]
    data_changes = [a for a in audit_logs if a.get("action") in ("create", "update", "delete")]

    formula_kpis = [
        kpi_card("total_users", "Total Users", total_users),
        kpi_card("active_users", "Active Users", active_users),
        kpi_card("inactive_users", "Inactive Users", inactive_users),
        kpi_card("login_count", "Login Count", len(login_events)),
        kpi_card("failed_login_count", "Failed Login Count", len(failed_logins)),
        kpi_card("audit_log_count", "Audit Log Count", len(audit_logs)),
        kpi_card("recent_data_changes", "Recent Data Changes", len(data_changes)),
        kpi_card("permission_groups", "Permission Groups", len({u.get("role") for u in users})),
    ]

    heatmap_actions, heatmap_days, heatmap_matrix = _action_day_heatmap(audit_logs)
    login_cats, login_series = _login_trend(audit_logs, weeks=10)

    return {
        "kpis": formula_kpis,
        "insights": [],
        "charts": {
            "roleWiseUsers": spec_donut("Role-wise Users", role_counts),
            "loginActivityTrend": spec_area("Login Activity Trend (Successful vs Failed)", login_cats, login_series, granularity="week",
                                             insight=f"{login_series[1][1][-1] if login_series[1][1] else 0} failed login(s) in the latest week." if login_series[1][1] else ""),
            "userActivityHeatmap": spec_heatmap("User Activity Heatmap (Action x Day)", heatmap_actions, heatmap_days, heatmap_matrix),
            "auditTimeline": sorted(audit_logs, key=lambda a: a.get("created_at") or "", reverse=True)[:25],
            "dataChangeHistory": sorted(data_changes, key=lambda a: a.get("created_at") or "", reverse=True)[:25],
            "accessPermissionSummary": role_counts,
            "activeVsInactive": spec_donut("Active vs Inactive Users", [{"label": "Active", "value": active_users}, {"label": "Inactive", "value": inactive_users}], color_fn=statusish_color),
            "moduleUsage": spec_hbar("Module Usage", group_count(audit_logs, "entity"), x_axis="Events"),
        },
        "users": users,
        "auditLogs": audit_logs[:100],
    }
