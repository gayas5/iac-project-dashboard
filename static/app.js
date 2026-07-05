const state = {
  token: localStorage.getItem("ddms_token") || "",
  user: null,
  bootstrap: null,
  dashboard: null,
  activeView: "dashboard",
  cache: {},
  analytics: {},
  filters: {},
  search: "",
};

const qs = (selector, root = document) => root.querySelector(selector);
const qsa = (selector, root = document) => [...root.querySelectorAll(selector)];

const viewTitles = {
  dashboard: "Design Dashboard",
  programs: "Program Management / FHMS",
  resources: "Resource Management",
  timesheets: "Timesheet Tracking",
  "design-status": "Design Status Tracking",
  issues: "Issue Tracker",
  knowledge: "Knowledge Bank",
  reports: "Reports & Exports",
  admin: "Admin Control",
  plugins: "Plugins & AI Services",
};

async function api(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const response = await fetch(path, { ...options, headers });
  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    const error = contentType.includes("application/json") ? await response.json() : { error: await response.text() };
    throw new Error(error.error || response.statusText);
  }
  if (contentType.includes("application/json")) return response.json();
  return response.blob();
}

function can(permission) {
  if (!state.user || !permission) return false;
  const permissions = state.bootstrap?.roles?.[state.user.role] || [];
  return permissions.includes("*") || permissions.includes(permission);
}

function trackEvent(name, properties = {}) {
  const events = JSON.parse(localStorage.getItem("ddms_events") || "[]");
  events.push({ name, properties, user: state.user?.email || "anonymous", at: new Date().toISOString() });
  localStorage.setItem("ddms_events", JSON.stringify(events.slice(-250)));
}

function toast(message) {
  const node = document.createElement("div");
  node.className = "toast";
  node.textContent = message;
  document.body.appendChild(node);
  setTimeout(() => node.remove(), 3200);
}

function statusClass(value = "") {
  const normalized = String(value).toLowerCase();
  if (normalized.includes("green") || normalized.includes("track") || normalized.includes("approved") || normalized.includes("closed") || normalized.includes("complete") || normalized.includes("healthy") || normalized.includes("available")) return "status-green";
  if (normalized.includes("red") || normalized.includes("critical") || normalized.includes("delayed") || normalized.includes("blocked") || normalized.includes("unavailable") || normalized.includes("escalated") || normalized.includes("expired") || normalized.includes("rejected")) return "status-red";
  if (normalized.includes("amber") || normalized.includes("risk") || normalized.includes("pending") || normalized.includes("hold") || normalized.includes("expiring") || normalized.includes("wip") || normalized.includes("warning")) return "status-amber";
  return "status-blue";
}

function pill(value) {
  return `<span class="status-dot ${statusClass(value)}">${escapeHtml(value || "NA")}</span>`;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setImages() {
  const assets = state.bootstrap?.assets || {};
  const imageMap = {
    "landing-logo": "logo",
    "portal-logo": "logo",
    "login-logo": "logo",
    "tech-image": "technology",
    "solutions-image": "solutions",
    "ev-image": "ev",
    "door-image": "door",
    "console-image": "console",
    "cockpit-image": "cockpit",
    "overhead-image": "overhead",
  };
  Object.entries(imageMap).forEach(([id, key]) => {
    const node = qs(`#${id}`);
    if (node && assets[key]) node.src = assets[key];
  });
  const hero = qs(".hero");
  if (hero && assets.hero) hero.style.backgroundImage = `url("${assets.hero}")`;
}

async function init() {
  state.bootstrap = await api("/api/bootstrap");
  setImages();
  wireLanding();
  wirePortal();
  if (state.token) {
    try {
      const me = await api("/api/me");
      state.user = me.user;
      showPortal();
      await renderView("dashboard");
    } catch {
      localStorage.removeItem("ddms_token");
      state.token = "";
      showLanding();
    }
  } else {
    showLanding();
  }
}

function wireLanding() {
  ["#open-login-top", "#open-login-hero"].forEach((selector) => qs(selector)?.addEventListener("click", () => qs("#login-dialog").showModal()));
  qs("#forgot-password").addEventListener("click", async () => {
    const email = qs("#email").value;
    const result = await api("/api/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) });
    qs("#login-message").textContent = `${result.message}: ${result.resetTicket}`;
  });
  qs("#login-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    qs("#login-message").textContent = "";
    try {
      const result = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: qs("#email").value, password: qs("#password").value }),
      });
      state.token = result.token;
      state.user = result.user;
      localStorage.setItem("ddms_token", state.token);
      qs("#login-dialog").close();
      trackEvent("login", { role: state.user.role });
      showPortal();
      await renderView("dashboard");
    } catch (error) {
      qs("#login-message").textContent = error.message;
    }
  });
}

function wirePortal() {
  qs("#logout-btn").addEventListener("click", async () => {
    try {
      await api("/api/auth/logout", { method: "POST", body: JSON.stringify({}) });
    } catch {
      // Local logout should still work if the server session is already gone.
    }
    trackEvent("logout");
    state.token = "";
    state.user = null;
    localStorage.removeItem("ddms_token");
    showLanding();
  });
  qs("#theme-toggle").addEventListener("click", () => {
    document.body.classList.toggle("dark");
    localStorage.setItem("ddms_theme", document.body.classList.contains("dark") ? "dark" : "light");
  });
  if (localStorage.getItem("ddms_theme") === "dark") document.body.classList.add("dark");
  qs("#global-search").addEventListener("input", (event) => {
    state.search = event.target.value.toLowerCase();
    renderView(state.activeView, { skipFetch: true });
  });
  wireChartTooltips();
}

function showLanding() {
  qs("#landing").classList.remove("hidden");
  qs("#portal").classList.add("hidden");
}

function showPortal() {
  qs("#landing").classList.add("hidden");
  qs("#portal").classList.remove("hidden");
  qs("#profile-chip").textContent = `${state.user.name} - ${state.user.role}`;
  renderNavigation();
}

function renderNavigation() {
  const nav = qs("#side-nav");
  const items = state.bootstrap.navigation.filter((item) => can(item.permission));
  nav.innerHTML = items
    .map((item) => `<button class="nav-item ${item.id === state.activeView ? "active" : ""}" data-view="${item.id}">${item.label}</button>`)
    .join("");
  qsa(".nav-item", nav).forEach((button) =>
    button.addEventListener("click", () => {
      renderView(button.dataset.view);
    })
  );
}

async function renderView(view, options = {}) {
  state.activeView = view;
  renderNavigation();
  qs("#view-title").textContent = viewTitles[view] || "DDMS";
  qs("#breadcrumb").textContent = `DDMS / ${viewTitles[view] || view}`;
  if (!options.skipFetch) await refreshData(view);
  const renderers = {
    dashboard: renderDashboard,
    programs: renderPrograms,
    resources: renderResources,
    timesheets: renderTimesheets,
    "design-status": renderDesignStatus,
    issues: renderIssues,
    knowledge: renderKnowledge,
    reports: renderReports,
    admin: renderAdmin,
    plugins: renderPlugins,
  };
  qs("#content").innerHTML = renderers[view] ? renderers[view]() : `<div class="panel">Unknown view</div>`;
  bindViewActions(view);
  trackEvent("view_rendered", { view });
}

function buildQuery(filters) {
  const params = new URLSearchParams();
  Object.entries(filters || {}).forEach(([key, value]) => {
    if (value) params.set(key, value);
  });
  const text = params.toString();
  return text ? `?${text}` : "";
}

const ANALYTICS_ROUTES = {
  programs: "programs",
  resources: "resources",
  timesheets: "timesheets",
  "design-status": "design-status",
  issues: "issues",
  knowledge: "knowledge",
  admin: "admin",
};

const LIST_ROUTES = {
  programs: "/api/programs",
  resources: "/api/resources",
  timesheets: "/api/timesheets",
  "design-status": "/api/design-status",
  issues: "/api/issues",
  knowledge: "/api/knowledge",
  admin: "/api/admin/users",
  plugins: "/api/plugins",
};

async function refreshData(view) {
  const query = buildQuery(state.filters[view]);
  if (view === "dashboard") {
    state.dashboard = await api(`/api/dashboard${query}`);
    state.analytics.dashboard = state.dashboard;
  } else if (ANALYTICS_ROUTES[view]) {
    state.analytics[view] = await api(`/api/${ANALYTICS_ROUTES[view]}/analytics${query}`);
  }
  if (LIST_ROUTES[view]) state.cache[view] = await api(`${LIST_ROUTES[view]}${query}`);
  if (view === "admin") state.cache.masters = await api("/api/admin/masters");
  if (view === "reports" && !state.dashboard) state.dashboard = await api("/api/dashboard");
}

function filterRows(rows, fields) {
  if (!state.search) return rows;
  return rows.filter((row) => fields.some((field) => String(row[field] || "").toLowerCase().includes(state.search)));
}

// ---------------------------------------------------------------------------
// Chart engine -- one typed spec per chart (see docs/chart_engine.md),
// produced by analytics.py, dispatched here to a dedicated renderer per
// type. Replaces the old single-line-chart-for-everything dispatcher (see
// docs/graph_issue_log.md). Every renderer: shows an explicit y-axis, never
// scrolls horizontally, shows a legend when there is more than one series,
// draws a target reference line when one is defined, and attaches a
// data-tooltip attribute (read by the delegated tooltip handler wired once
// in wirePortal()) to every hoverable element.
// ---------------------------------------------------------------------------

const CHART_PALETTE = ["var(--accent)", "var(--blue)", "var(--green)", "var(--amber)", "var(--red)", "var(--brand-2)"];
// Overlay lines drawn on top of bars (combo charts) never reuse a bar color
// -- var(--ink) is never used for bars/fills, so a KPI line is always
// visually distinct from whatever it's laid over, regardless of how many
// bar series already exhausted CHART_PALETTE (see docs/graph_issue_log.md).
const LINE_OVERLAY_COLORS = ["var(--ink)", "var(--red)", "var(--blue)"];
const STATUS_COLOR_VAR = { Green: "var(--green)", Amber: "var(--amber)", Red: "var(--red)", Blue: "var(--blue)" };
const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MAX_AXIS_LABELS = 8;

function emptyState(message) {
  return `<p class="empty-state">${escapeHtml(message)}</p>`;
}

function tooltipData(lines) {
  return escapeHtml(lines.filter((line) => line !== undefined && line !== null && line !== "").join("\n"));
}

function formatPeriodLabel(raw, granularity) {
  if (raw === undefined || raw === null) return "";
  const text = String(raw);
  let match = text.match(/^(\d{4})-W(\d{2})$/);
  if (granularity === "week" || match) {
    match = match || text.match(/W(\d{2})/);
    return match ? `W${match[2] || match[1]}` : text;
  }
  match = text.match(/^(\d{4})-Q(\d)$/);
  if (granularity === "quarter" || match) {
    // Q1'26, not "Q1 2026" -- shorter labels need less axis width, the
    // real fix for overlap (CSS truncation alone can't help when the slot
    // is narrower than even one character at a readable size).
    return match ? `Q${match[2]}'${match[1].slice(2)}` : text;
  }
  match = text.match(/^(\d{4})-(\d{2})$/);
  if (granularity === "month" || match) {
    return match ? `${MONTH_NAMES[parseInt(match[2], 10) - 1]}-${match[1].slice(2)}` : text;
  }
  match = text.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (granularity === "day" || match) {
    return match ? `${match[3]} ${MONTH_NAMES[parseInt(match[2], 10) - 1]}` : text;
  }
  if (granularity === "year" || /^\d{4}$/.test(text)) return text;
  return text;
}

function formatDateShort(d) {
  if (!d || Number.isNaN(d.getTime())) return "";
  return `${String(d.getDate()).padStart(2, "0")} ${MONTH_NAMES[d.getMonth()]} ${d.getFullYear()}`;
}

function downsampleIndices(count, maxLabels = MAX_AXIS_LABELS) {
  if (count <= maxLabels) return new Set(Array.from({ length: count }, (_, i) => i));
  // Evenly space maxLabels picks across [0, count-1], including both ends,
  // instead of stepping-then-force-appending-the-last-index -- the old
  // approach could land two picks right next to each other at the tail,
  // causing labels to visually overlap (see docs/graph_issue_log.md).
  const indices = new Set();
  for (let i = 0; i < maxLabels; i++) {
    indices.add(Math.round((i * (count - 1)) / (maxLabels - 1)));
  }
  return indices;
}

function niceMax(value) {
  if (value <= 0) return 1;
  const magnitude = Math.pow(10, Math.floor(Math.log10(value)));
  const residual = value / magnitude;
  let niceResidual = 10;
  if (residual <= 1) niceResidual = 1;
  else if (residual <= 2) niceResidual = 2;
  else if (residual <= 5) niceResidual = 5;
  return niceResidual * magnitude;
}

function formatAxisValue(value) {
  const rounded = Math.round(value * 10) / 10;
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
}

function chartLegend(items) {
  if (items.length < 2) return "";
  return `<div class="chart-legend-row">${items.map((item) => `<span class="legend-item"><span class="legend-dot" style="background:${item.color}"></span>${escapeHtml(item.name)}</span>`).join("")}</div>`;
}

// ---- Wireless (delegated) tooltip system -----------------------------------

let chartTooltipEl = null;
function ensureChartTooltip() {
  if (!chartTooltipEl) {
    chartTooltipEl = document.createElement("div");
    chartTooltipEl.className = "chart-tooltip hidden";
    document.body.appendChild(chartTooltipEl);
  }
  return chartTooltipEl;
}

function positionChartTooltip(evt, el) {
  const tooltip = ensureChartTooltip();
  const pad = 14;
  let x = evt.clientX + pad;
  let y = evt.clientY + pad;
  const rect = tooltip.getBoundingClientRect();
  if (x + rect.width > window.innerWidth) x = evt.clientX - rect.width - pad;
  if (y + rect.height > window.innerHeight) y = evt.clientY - rect.height - pad;
  tooltip.style.left = `${Math.max(x, 4)}px`;
  tooltip.style.top = `${Math.max(y, 4)}px`;
}

function wireChartTooltips() {
  const content = qs("#content");
  if (!content) return;
  content.addEventListener("mousemove", (evt) => {
    const el = evt.target.closest("[data-tooltip]");
    if (!el) {
      ensureChartTooltip().classList.add("hidden");
      return;
    }
    const raw = el.getAttribute("data-tooltip") || "";
    const lines = raw.split("\n");
    const tooltip = ensureChartTooltip();
    tooltip.innerHTML = lines.map((line, i) => (i === 0 ? `<strong>${escapeHtml(line)}</strong>` : `<div>${escapeHtml(line)}</div>`)).join("");
    tooltip.classList.remove("hidden");
    positionChartTooltip(evt, el);
  });
  content.addEventListener("mouseleave", () => ensureChartTooltip().classList.add("hidden"));
}

// ---- Chart card shell -------------------------------------------------------

function chartsGrid(specs) {
  const valid = (specs || []).filter(Boolean);
  if (!valid.length) return "";
  return `<section class="chart-grid">${valid.map((spec) => chartCard(spec)).join("")}</section>`;
}

function chartCard(spec) {
  const badge = spec.status ? pill(spec.status) : "";
  return `
    <div class="panel chart-panel">
      <div class="chart-card-header">
        <h3>${escapeHtml(spec.title || "")}</h3>
        ${badge}
      </div>
      <div class="chart-card-body">${renderChartCard(spec)}</div>
      ${spec.insight ? `<p class="chart-insight">${escapeHtml(spec.insight)}</p>` : ""}
    </div>
  `;
}

function renderChartCard(spec) {
  if (!spec) return emptyState("No data for the selected filters.");
  switch (spec.type) {
    case "donut":
      return donutChart(spec);
    case "gauge":
      return gaugeChart(spec);
    case "heatmap":
      return heatmapChart(spec);
    case "gantt":
      return ganttChart(spec);
    case "hbar":
      return hbarChart(spec);
    default:
      return cartesianChart(spec);
  }
}

// ---- Donut -------------------------------------------------------------

function donutTooltipLines(spec, i) {
  const slice = spec.slices[i];
  const total = spec.slices.reduce((sum, r) => sum + (Number(r.value) || 0), 0) || 1;
  return [String(slice.label), `Value: ${slice.value}`, `Share: ${((Number(slice.value) || 0) / total * 100).toFixed(1)}%`];
}

function donutChart(spec) {
  if (spec.empty) return emptyState("No data for the selected filters.");
  const rows = spec.slices;
  const total = rows.reduce((sum, r) => sum + (Number(r.value) || 0), 0) || 1;
  const radius = 50;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  const segments = rows.map((r, i) => {
    const value = Number(r.value) || 0;
    const dash = (value / total) * circumference;
    const color = STATUS_COLOR_VAR[r.status] || CHART_PALETTE[i % CHART_PALETTE.length];
    const tooltip = tooltipData(donutTooltipLines(spec, i));
    const segment = `<circle data-tooltip="${tooltip}" cx="60" cy="60" r="${radius}" fill="none" stroke="${color}" stroke-width="16" stroke-dasharray="${dash.toFixed(1)} ${(circumference - dash).toFixed(1)}" stroke-dashoffset="${(-offset).toFixed(1)}"></circle>`;
    offset += dash;
    return segment;
  }).join("");
  const legend = rows.map((r, i) => `<li><span class="legend-dot" style="background:${STATUS_COLOR_VAR[r.status] || CHART_PALETTE[i % CHART_PALETTE.length]}"></span>${escapeHtml(String(r.label))} <strong>${r.value}</strong></li>`).join("");
  return `
    <div class="donut-wrap">
      <svg viewBox="0 0 120 120" class="donut-chart" role="img" aria-label="${escapeHtml(spec.title || "Breakdown chart")}"><g transform="rotate(-90 60 60)">${segments}</g></svg>
      <ul class="chart-legend">${legend}</ul>
    </div>
  `;
}

// ---- Horizontal bar (with optional target + status colors) -------------

function hbarTooltipLines(spec, i) {
  const lines = [String(spec.categories[i])];
  (spec.series || []).forEach((s) => lines.push(`${s.name}: ${s.data[i]}${spec.unit || ""}`));
  if (spec.target !== undefined && spec.target !== null) lines.push(`${spec.targetLabel || "Target"}: ${spec.target}${spec.unit || ""}`);
  if (spec.colors && spec.colors[i]) lines.push(`Status: ${spec.colors[i]}`);
  return lines;
}

function hbarChart(spec) {
  if (spec.empty || !spec.categories.length) return emptyState("No data for the selected filters.");
  const data = spec.series[0].data;
  const maxVal = Math.max(...data.map(Number), spec.target || 0, 1);
  const rows = spec.categories.slice(0, 14);
  return `
    <div class="hbar-chart">
      ${rows.map((cat, i) => {
        const value = Number(data[i]) || 0;
        const width = Math.min(100, (value / maxVal) * 100);
        const color = STATUS_COLOR_VAR[spec.colors && spec.colors[i]] || "var(--accent)";
        const tooltip = tooltipData(hbarTooltipLines(spec, i));
        return `
          <div class="hbar-row" data-tooltip="${tooltip}">
            <span class="hbar-label">${escapeHtml(String(cat))}</span>
            <div class="hbar-track">
              <div class="hbar-fill" style="width:${width}%; background:${color}"></div>
              ${spec.target ? `<div class="hbar-target" style="left:${Math.min(100, (spec.target / maxVal) * 100)}%"></div>` : ""}
            </div>
            <span class="hbar-value">${value}${spec.unit || ""}</span>
          </div>
        `;
      }).join("")}
      ${spec.target ? `<div class="hbar-legend"><span class="legend-dot" style="background:var(--red)"></span>${escapeHtml(spec.targetLabel || `Target ${spec.target}${spec.unit || ""}`)}</div>` : ""}
    </div>
  `;
}

// ---- Gauge ---------------------------------------------------------------

function gaugeTooltipLines(spec) {
  const lines = [spec.title, `Value: ${spec.value}${spec.unit}`];
  if (spec.target !== undefined && spec.target !== null) lines.push(`Target: ${spec.target}${spec.unit}`);
  lines.push(`Status: ${spec.status}`);
  return lines;
}

function gaugePoint(fraction, radius, cx, cy) {
  const angle = Math.PI - fraction * Math.PI;
  return [cx + radius * Math.cos(angle), cy - radius * Math.sin(angle)];
}

function gaugeChart(spec) {
  const min = spec.min ?? 0;
  const max = spec.max ?? 100;
  const value = Math.max(min, Math.min(max, Number(spec.value) || 0));
  const pct = (value - min) / (max - min || 1);
  const cx = 90, cy = 92, radius = 68;
  const [x0, y0] = gaugePoint(0, radius, cx, cy);
  const [x1, y1] = gaugePoint(1, radius, cx, cy);
  const [fx, fy] = gaugePoint(pct, radius, cx, cy);
  const largeArc = pct > 0.5 ? 1 : 0;
  const bgPath = `M${x0},${y0} A${radius},${radius} 0 1 1 ${x1},${y1}`;
  const fillPath = `M${x0},${y0} A${radius},${radius} 0 ${largeArc} 1 ${fx},${fy}`;
  const color = STATUS_COLOR_VAR[spec.status] || "var(--accent)";
  let targetMark = "";
  if (spec.target !== undefined && spec.target !== null) {
    const tf = (spec.target - min) / (max - min || 1);
    const [tx1, ty1] = gaugePoint(tf, radius - 10, cx, cy);
    const [tx2, ty2] = gaugePoint(tf, radius + 10, cx, cy);
    targetMark = `<line x1="${tx1}" y1="${ty1}" x2="${tx2}" y2="${ty2}" stroke="var(--ink)" stroke-width="2.5"></line>`;
  }
  const tooltip = tooltipData(gaugeTooltipLines(spec));
  return `
    <div class="gauge-chart" data-tooltip="${tooltip}">
      <svg viewBox="0 0 180 104" class="gauge-svg" role="img" aria-label="${escapeHtml(spec.title || "Gauge")}">
        <path d="${bgPath}" fill="none" stroke="var(--surface-2)" stroke-width="16" stroke-linecap="round"></path>
        <path d="${fillPath}" fill="none" stroke="${color}" stroke-width="16" stroke-linecap="round"></path>
        ${targetMark}
      </svg>
      <div class="gauge-value">${spec.value}${spec.unit || ""}</div>
      ${spec.target !== undefined && spec.target !== null ? `<div class="gauge-target-label">Target ${spec.target}${spec.unit || ""}</div>` : ""}
    </div>
  `;
}

// ---- Heatmap ---------------------------------------------------------------

function heatmapTooltipLines(spec, r, c) {
  const colFull = (spec.colsFull && spec.colsFull[c]) || spec.cols[c];
  return [`${spec.rows[r]} × ${colFull}`, `Value: ${spec.matrix[r][c]}${spec.unit || ""}`];
}

function heatmapChart(spec) {
  if (spec.empty) return emptyState("No data for the selected filters.");
  const maxVal = Math.max(...spec.matrix.flat().map(Number), 1);
  return `
    <div class="heatmap-chart">
      <div class="heatmap-grid" style="grid-template-columns: 130px repeat(${spec.cols.length}, minmax(36px, 1fr));">
        <div class="heatmap-corner"></div>
        ${spec.cols.map((c, ci) => `<div class="heatmap-col-label" data-tooltip="${tooltipData([(spec.colsFull && spec.colsFull[ci]) || c])}">${escapeHtml(String(c))}</div>`).join("")}
        ${spec.rows.map((r, ri) => `
          <div class="heatmap-row-label">${escapeHtml(String(r))}</div>
          ${spec.cols.map((c, ci) => {
            const value = Number(spec.matrix[ri][ci]) || 0;
            const intensity = value / maxVal;
            const tooltip = tooltipData(heatmapTooltipLines(spec, ri, ci));
            return `<div class="heatmap-cell" data-tooltip="${tooltip}" style="background: color-mix(in srgb, var(--accent) ${Math.round(8 + intensity * 82)}%, transparent)">${value ? value : ""}</div>`;
          }).join("")}
        `).join("")}
      </div>
    </div>
  `;
}

// ---- Gantt ---------------------------------------------------------------

function ganttTooltipLines(item) {
  return [String(item.label), `Program: ${item.group}`, `Planned: ${item.start}`, `Actual/Est: ${item.end}`, `Status: ${item.status}`];
}

function ganttChart(spec) {
  if (spec.empty) return emptyState("No milestone data for the selected filters.");
  const items = spec.items;
  const dates = items.flatMap((it) => [it.start, it.end]).filter(Boolean).map((d) => new Date(d)).filter((d) => !Number.isNaN(d.getTime()));
  if (!dates.length) return emptyState("No milestone dates available.");
  const minDate = new Date(Math.min(...dates));
  const maxDate = new Date(Math.max(...dates));
  const span = Math.max(maxDate - minDate, 86400000);
  const groups = [...new Set(items.map((it) => it.group))].slice(0, 10);
  const statusColor = { Completed: "var(--green)", WIP: "var(--blue)", Pending: "var(--amber)", Delayed: "var(--red)" };
  return `
    <div class="gantt-chart">
      ${groups.map((group) => `
        <div class="gantt-row">
          <span class="gantt-row-label">${escapeHtml(group)}</span>
          <div class="gantt-track">
            ${items.filter((it) => it.group === group).map((it) => {
              const start = new Date(it.start);
              const end = new Date(it.end);
              if (Number.isNaN(start.getTime())) return "";
              const left = ((start - minDate) / span) * 100;
              const width = Math.max(((Math.max(end, start) - start) / span) * 100, 1.5);
              const tooltip = tooltipData(ganttTooltipLines(it));
              return `<div class="gantt-bar" data-tooltip="${tooltip}" style="left:${left}%; width:${width}%; background:${statusColor[it.status] || "var(--brand-2)"}"></div>`;
            }).join("")}
          </div>
        </div>
      `).join("")}
      <div class="gantt-axis"><span>${formatDateShort(minDate)}</span><span>${formatDateShort(maxDate)}</span></div>
    </div>
  `;
}

// ---- Cartesian (grouped-bar / stacked-bar / combo / line-target / -------
// ---- multi-line / area / pareto) -- one shared coordinate system --------

function cartesianTooltipLines(spec, i) {
  const lines = [formatPeriodLabel(spec.categories[i], spec.granularity)];
  const series = spec.type === "pareto" ? [{ name: spec.title, data: spec.values }] : (spec.series || []);
  series.forEach((s) => lines.push(`${s.name}: ${s.data[i]}${spec.unit || ""}`));
  if (spec.type === "pareto" && spec.cumulativePct) lines.push(`Cumulative: ${spec.cumulativePct[i]}%`);
  if (spec.target !== undefined && spec.target !== null) lines.push(`${spec.targetLabel || "Target"}: ${spec.target}${spec.unit || ""}`);
  const point = (spec.points || [])[i];
  if (point) Object.entries(point).forEach(([k, v]) => lines.push(`${k}: ${v}`));
  return lines;
}

function cartesianChart(spec) {
  if (spec.empty || !spec.categories || !spec.categories.length) return emptyState("No data for the selected filters.");
  const categories = spec.categories;
  const isPareto = spec.type === "pareto";
  const isStacked = spec.type === "stacked-bar" || spec.stacked === true;
  const isArea = spec.type === "area";
  let series = isPareto ? [{ name: spec.title, data: spec.values, kind: "bar" }] : (spec.series || []);
  const barSeries = series.filter((s) => s.kind !== "line");
  const lineSeries = isArea ? series : series.filter((s) => s.kind === "line");

  const height = 230;
  const marginLeft = 46, marginBottom = 26, marginTop = 14, marginRight = 14;
  const plotHeight = height - marginTop - marginBottom;
  const colWidth = Math.max(56, Math.min(90, 640 / categories.length));
  const width = Math.max(categories.length * colWidth, 240) + marginLeft + marginRight;
  const plotWidth = width - marginLeft - marginRight;
  const stepX = plotWidth / categories.length;

  let allValues = [0];
  if (isStacked) {
    categories.forEach((_, i) => {
      let sum = 0;
      barSeries.forEach((s) => { sum += Number(s.data[i]) || 0; });
      allValues.push(sum);
    });
  } else {
    barSeries.forEach((s) => allValues.push(...s.data.map(Number)));
  }
  lineSeries.forEach((s) => allValues.push(...s.data.map(Number)));
  if (spec.target !== undefined && spec.target !== null && !isPareto) allValues.push(Number(spec.target));
  const maxY = niceMax(Math.max(...allValues, 1));
  const minY = Math.min(0, ...allValues);
  const yScale = (v) => marginTop + plotHeight - ((v - minY) / (maxY - minY || 1)) * plotHeight;

  const tickCount = 4;
  const yTicks = Array.from({ length: tickCount + 1 }, (_, i) => minY + ((maxY - minY) * i) / tickCount);

  const svgParts = [];
  yTicks.forEach((tick) => {
    const y = yScale(tick);
    svgParts.push(`<line x1="${marginLeft}" y1="${y.toFixed(1)}" x2="${width - marginRight}" y2="${y.toFixed(1)}" stroke="var(--line)" stroke-width="1"></line>`);
    svgParts.push(`<text x="${marginLeft - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" class="chart-axis-label">${formatAxisValue(tick)}</text>`);
  });

  const barCount = barSeries.length;
  categories.forEach((cat, i) => {
    const x0 = marginLeft + i * stepX;
    if (isStacked) {
      let cumulative = 0;
      barSeries.forEach((s, si) => {
        const value = Number(s.data[i]) || 0;
        const yTop = yScale(cumulative + value);
        const yBase = yScale(cumulative);
        const barWidth = stepX * 0.62;
        svgParts.push(`<rect x="${(x0 + stepX * 0.19).toFixed(1)}" y="${yTop.toFixed(1)}" width="${barWidth.toFixed(1)}" height="${Math.max(yBase - yTop, 0).toFixed(1)}" fill="${CHART_PALETTE[si % CHART_PALETTE.length]}"></rect>`);
        cumulative += value;
      });
    } else if (barCount) {
      const groupWidth = stepX * 0.72;
      const singleWidth = groupWidth / barCount;
      barSeries.forEach((s, si) => {
        const value = Number(s.data[i]) || 0;
        const yTop = yScale(Math.max(value, 0));
        const yBase = yScale(0);
        const barX = x0 + stepX * 0.14 + si * singleWidth;
        svgParts.push(`<rect x="${barX.toFixed(1)}" y="${Math.min(yTop, yBase).toFixed(1)}" width="${(singleWidth * 0.82).toFixed(1)}" height="${Math.abs(yBase - yTop).toFixed(1)}" fill="${CHART_PALETTE[si % CHART_PALETTE.length]}"></rect>`);
      });
    }
  });

  const lineColor = (si) => (barCount > 0 ? LINE_OVERLAY_COLORS[si % LINE_OVERLAY_COLORS.length] : CHART_PALETTE[si % CHART_PALETTE.length]);

  lineSeries.forEach((s, si) => {
    const points = categories.map((_, i) => {
      const x = marginLeft + i * stepX + stepX / 2;
      const y = yScale(Number(s.data[i]) || 0);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const color = lineColor(si);
    if (isArea) {
      const firstX = marginLeft + stepX / 2;
      const lastX = marginLeft + (categories.length - 1) * stepX + stepX / 2;
      const baseY = yScale(minY).toFixed(1);
      svgParts.push(`<path d="M${firstX.toFixed(1)},${baseY} L${points.join(" L")} L${lastX.toFixed(1)},${baseY} Z" fill="${color}" opacity="0.22"></path>`);
    }
    svgParts.push(`<polyline points="${points.join(" ")}" fill="none" stroke="${color}" stroke-width="2.5"></polyline>`);
    points.forEach((p) => {
      const [x, y] = p.split(",");
      svgParts.push(`<circle cx="${x}" cy="${y}" r="3" fill="${color}"></circle>`);
    });
  });

  if (isPareto && spec.cumulativePct) {
    const paretoScale = (v) => marginTop + plotHeight - (v / 100) * plotHeight;
    const points = categories.map((_, i) => {
      const x = marginLeft + i * stepX + stepX / 2;
      return `${x.toFixed(1)},${paretoScale(spec.cumulativePct[i] || 0).toFixed(1)}`;
    });
    svgParts.push(`<polyline points="${points.join(" ")}" fill="none" stroke="var(--red)" stroke-width="2" stroke-dasharray="4 3"></polyline>`);
  }

  if (spec.target !== undefined && spec.target !== null && !isPareto) {
    const y = yScale(Number(spec.target));
    svgParts.push(`<line x1="${marginLeft}" y1="${y.toFixed(1)}" x2="${width - marginRight}" y2="${y.toFixed(1)}" stroke="var(--red)" stroke-width="1.5" stroke-dasharray="6 4"></line>`);
    svgParts.push(`<text x="${width - marginRight}" y="${(y - 5).toFixed(1)}" text-anchor="end" class="chart-target-label">${escapeHtml(spec.targetLabel || `Target ${spec.target}`)}</text>`);
  }

  categories.forEach((cat, i) => {
    const x0 = marginLeft + i * stepX;
    const tooltip = tooltipData(cartesianTooltipLines(spec, i));
    svgParts.push(`<rect class="chart-hover-col" data-tooltip="${tooltip}" x="${x0.toFixed(1)}" y="${marginTop}" width="${stepX.toFixed(1)}" height="${plotHeight}" fill="transparent"></rect>`);
  });

  const visibleIndices = downsampleIndices(categories.length);
  const formattedLabels = categories.map((cat) => formatPeriodLabel(cat, spec.granularity));
  const visibleLabelTexts = [...visibleIndices].map((i) => formattedLabels[i]);
  // Rotate instead of relying on truncation alone: with N visible labels
  // sharing a card that can be as narrow as ~280px, a long label (e.g. a
  // 9-character program code) simply doesn't have a straight horizontal
  // slot wide enough to read even after ellipsis -- rotating lets it use
  // vertical space instead. See docs/graph_issue_log.md.
  const needsRotation = visibleLabelTexts.length >= 5 && Math.max(0, ...visibleLabelTexts.map((l) => l.length)) > 4;
  const axisHeight = needsRotation ? 58 : 16;
  const axisLabelsHtml = categories.map((cat, i) => {
    if (!visibleIndices.has(i)) return "";
    const label = formattedLabels[i];
    const left = (((i + 0.5) / categories.length) * 100).toFixed(2);
    const style = needsRotation
      ? `left:${left}%; transform: translateX(-100%) rotate(-45deg); transform-origin: 100% 0;`
      : `left:${left}%; transform: translateX(-50%);`;
    return `<span style="${style}" data-tooltip="${tooltipData([label])}">${escapeHtml(label)}</span>`;
  }).join("");

  const legendSeries = isPareto
    ? [{ name: spec.title, color: CHART_PALETTE[0] }]
    : series.map((s, i) => {
        const isLine = s.kind === "line" || isArea;
        const lineIndex = isLine ? lineSeries.indexOf(s) : -1;
        return { name: s.name, color: isLine ? lineColor(lineIndex) : CHART_PALETTE[i % CHART_PALETTE.length] };
      });
  if (isPareto) legendSeries.push({ name: "Cumulative %", color: "var(--red)" });
  const legendHtml = chartLegend(legendSeries);

  // Charts stay fully responsive (SVG stretches to card width, no scroll)
  // up to 14 categories. Beyond that, a fixed-width render + horizontal
  // scroll is a deliberate, rare fallback -- not the default behavior --
  // so bars/labels never get squeezed unreadably thin on a genuinely large
  // dataset. None of the seeded data currently exceeds 14 categories in any
  // one chart, but the capability is real, not just documented.
  const manyCategories = categories.length > 14;
  const svgStyle = manyCategories ? ` style="width:${width}px;"` : "";

  return `
    <div class="cartesian-chart">
      <div class="chart-scroll-inner${manyCategories ? " is-scrollable" : ""}">
        <svg viewBox="0 0 ${width} ${height}" class="cartesian-svg"${svgStyle} preserveAspectRatio="none" role="img" aria-label="${escapeHtml(spec.title || "Chart")}">
          ${svgParts.join("")}
        </svg>
        <div class="chart-x-axis" style="height:${axisHeight}px${manyCategories ? `; width:${width}px` : ""}">${axisLabelsHtml}</div>
      </div>
      ${legendHtml}
    </div>
  `;
}

// Legacy bar chart kept for the one place it's still used directly (FHMS
// command-center panel on the Executive dashboard) -- award vs used, two
// bars sharing an implicit max, matching the original hand-rolled look.
function barChart(rows, valueField, maxField) {
  if (!rows || !rows.length) return emptyState("No data for the selected filters.");
  const max = Math.max(...rows.map((row) => Number(row[maxField] || row[valueField] || 1)), 1);
  return `<div class="bars chart">
    ${rows.map((row) => {
      const value = Number(row[valueField] || 0);
      const width = Math.min(100, Math.round((value / max) * 100));
      return `<div class="bar-row"><strong>${escapeHtml(row.label)}</strong><div class="bar-track"><div class="bar-fill" style="width:${width}%"></div></div><span>${value}h</span></div>`;
    }).join("")}
  </div>`;
}

// ---------------------------------------------------------------------------
// KPI cards, insights, filters
// ---------------------------------------------------------------------------

function kpiGrid(kpis, heading) {
  if (!kpis || !kpis.length) return `${heading ? `<h2>${escapeHtml(heading)}</h2>` : ""}${emptyState("No KPI data available yet.")}`;
  return `
    ${heading ? `<h2>${escapeHtml(heading)}</h2>` : ""}
    <section class="metric-grid">
      ${kpis.map((kpi) => `
        <article class="metric-card">
          <span>${escapeHtml(kpi.name)}</span>
          <strong>${formatKpiValue(kpi)}</strong>
          ${kpiMetaLine(kpi)}
          ${pill(kpi.status)}
        </article>
      `).join("")}
    </section>
  `;
}

function kpiMetaLine(kpi) {
  const parts = [];
  if (kpi.target !== undefined && kpi.target !== null && kpi.target !== "") {
    const gapText = kpi.gap !== undefined && kpi.gap !== null ? ` &middot; Gap ${kpi.gap > 0 ? "+" : ""}${kpi.gap}${kpi.unit || ""}` : "";
    parts.push(`<small>Target ${escapeHtml(String(kpi.target))}${kpi.unit || ""}${gapText}</small>`);
  }
  if (typeof kpi.trend === "number") {
    const arrow = kpi.trend > 0 ? "▲" : kpi.trend < 0 ? "▼" : "▬";
    const trendClass = kpi.trend > 0 ? "trend-up" : kpi.trend < 0 ? "trend-down" : "trend-flat";
    parts.push(`<small class="${trendClass}">${arrow} ${kpi.trend > 0 ? "+" : ""}${kpi.trend}${kpi.unit || ""} vs previous period</small>`);
  } else if (kpi.trend !== undefined && kpi.trend !== null && kpi.trend !== "") {
    parts.push(`<small>Trend ${escapeHtml(String(kpi.trend))}</small>`);
  }
  return parts.join("");
}

function formatKpiValue(kpi) {
  if (kpi.value === null || kpi.value === undefined || kpi.value === "") return "Auto-computed";
  return `${kpi.value}${kpi.unit || ""}`;
}

function insightsPanel(insights) {
  if (!insights || !insights.length) return "";
  return `
    <section class="panel insights-panel">
      <h2>Insights & Alerts</h2>
      <ul class="insight-list">
        ${insights.slice(0, 8).map((item) => `<li>${pill(item.severity)} <span>${escapeHtml(item.message)}</span></li>`).join("")}
      </ul>
    </section>
  `;
}

function renderFilterBar(view, fields) {
  const current = state.filters[view] || {};
  const controls = fields.map(({ field, label, type, options }) => {
    if (type === "date") {
      return `<label class="filter-field"><span>${escapeHtml(label)}</span><input type="date" data-filter="${field}" value="${current[field] || ""}"></label>`;
    }
    const opts = [`<option value="">All</option>`, ...(options || []).map((option) => `<option value="${escapeHtml(option)}" ${current[field] === option ? "selected" : ""}>${escapeHtml(option)}</option>`)];
    return `<label class="filter-field"><span>${escapeHtml(label)}</span><select data-filter="${field}">${opts.join("")}</select></label>`;
  }).join("");
  return `
    <section class="panel">
      <div class="filter-row" data-filter-panel="${view}">
        ${controls}
        <button type="button" class="btn btn-secondary" data-clear-filters="${view}">Clear filters</button>
      </div>
    </section>
  `;
}

function deleteButton(module, id) {
  return can("admin:delete") ? `<button class="btn btn-danger btn-sm" data-delete="${module}:${id}">Delete</button>` : "";
}

function miniTable(columns, rows, fields) {
  if (!rows || !rows.length) return emptyState("No records for the selected filters.");
  return table(columns, rows.slice(0, 10).map((row) => fields.map((field) => (typeof field === "function" ? field(row) : row[field]))));
}

// ---------------------------------------------------------------------------
// Dashboard 1 — Executive
// ---------------------------------------------------------------------------

function renderDashboard() {
  const data = state.dashboard;
  const filters = [
    { field: "from", label: "From", type: "date" },
    { field: "to", label: "To", type: "date" },
    { field: "oem", label: "OEM", type: "select", options: state.bootstrap.dropdowns.oems },
    { field: "commodity", label: "Commodity", type: "select", options: state.bootstrap.dropdowns.commodities },
    { field: "status", label: "Program Status", type: "select", options: ["On Track", "WIP", "At Risk", "Delayed", "Closed"] },
  ];
  return `
    <div class="view-stack">
      ${renderFilterBar("dashboard", filters)}
      ${insightsPanel(data.insights)}
      ${kpiGrid(data.kpis, "Design Department KPI Cockpit")}
      ${kpiGrid(data.formulaKpis, "Executive Analytics")}
      <section class="hero-dashboard">
        <div class="panel">
          <h2>FHMS command center</h2>
          ${barChart(data.programs.map((p) => ({ label: p.code, used: p.utilized_hours, award: p.award_hours })), "used", "award")}
        </div>
        <div class="panel chart-panel">
          <div class="chart-card-header"><h3>Department Health Score</h3></div>
          <div class="chart-card-body">${renderChartCard(data.charts.departmentHealthGauge)}</div>
          ${data.charts.departmentHealthGauge.insight ? `<p class="chart-insight">${escapeHtml(data.charts.departmentHealthGauge.insight)}</p>` : ""}
        </div>
      </section>
      ${chartsGrid([
        data.charts.monthlyTargetVsAchievement,
        data.charts.weeklyTrend,
        data.charts.programStatus,
        data.charts.resourceUtilization,
        data.charts.issuePriority,
        data.charts.designMaturityProgress,
        data.charts.timesheetComplianceTrend,
        data.charts.nvaBreakdown,
        data.charts.oemProgramCount,
        data.charts.commodityWorkload,
      ])}
      <section class="split-grid">
        <div class="panel">
          <h2>Programs requiring attention</h2>
          ${programTable(filterRows(data.programs, ["code", "name", "oem", "commodity", "status", "health"]))}
        </div>
        <div class="panel">
          <h2>Open design risks</h2>
          ${data.issues.slice(0, 5).map(issueCard).join("") || emptyState("No open issues for the selected filters.")}
        </div>
      </section>
    </div>
  `;
}

// ---------------------------------------------------------------------------
// Dashboard 2 — Program Management / FHMS
// ---------------------------------------------------------------------------

function programTable(rows) {
  return table(
    ["Code", "Program", "OEM", "Commodity", "Milestone", "Award", "Used", "Remaining", "Progress", "Due", "Health", ""],
    rows.map((row) => [
      row.code,
      row.name,
      row.oem,
      row.commodity,
      row.milestone,
      row.award_hours,
      row.utilized_hours,
      row.remainingHours ?? "-",
      row.progressPct !== undefined ? `${row.progressPct}%` : `${row.completion}%`,
      row.due_date,
      pill(row.health),
      deleteButton("programs", row.id),
    ])
  );
}

function renderPrograms() {
  const analyticsData = state.analytics.programs || { kpis: [], insights: [], charts: {}, programs: [], milestones: [] };
  const rows = filterRows(state.cache.programs.items, ["code", "name", "oem", "commodity", "owner", "status", "health"]);
  const filters = [
    { field: "from", label: "From", type: "date" },
    { field: "to", label: "To", type: "date" },
    { field: "oem", label: "OEM", type: "select", options: state.bootstrap.dropdowns.oems },
    { field: "commodity", label: "Commodity", type: "select", options: state.bootstrap.dropdowns.commodities },
    { field: "status", label: "Status", type: "select", options: ["On Track", "WIP", "At Risk", "Delayed", "Closed"] },
  ];
  return `
    <div class="view-stack">
      ${renderFilterBar("programs", filters)}
      ${insightsPanel(analyticsData.insights)}
      ${kpiGrid(analyticsData.kpis)}
      ${chartsGrid([
        analyticsData.charts.awardVsUtilized,
        analyticsData.charts.programProgress,
        analyticsData.charts.oemProgress,
        analyticsData.charts.commodityHours,
        analyticsData.charts.billableVsNonBillable,
        analyticsData.charts.milestoneStatus,
        analyticsData.charts.statusSplit,
        analyticsData.charts.monthlyUtilizationTrend,
        analyticsData.charts.programHealthGauge,
        analyticsData.charts.plannedVsActual,
      ])}
      <section class="panel">
        <div class="tool-row">
          <button class="btn btn-primary" data-export="program-health" data-format="pdf">Export program PDF</button>
          <button class="btn btn-secondary" data-export="program-health" data-format="csv">Export CSV</button>
          <button class="btn btn-secondary" data-export="program-health" data-format="xlsx">Export Excel</button>
        </div>
      </section>
      <section class="panel">
        <h2>Program creation</h2>
        ${programForm()}
      </section>
      <section class="panel">
        <h2>FHMS program health</h2>
        ${programTable(rows)}
      </section>
      <section class="panel">
        <h2>Timeline tracking</h2>
        <div class="timeline">
          ${rows.map((row) => `<div class="timeline-row"><strong>${row.code}</strong><div><span>${row.milestone}</span><div class="progress-track"><div class="progress-fill" style="width:${row.completion}%"></div></div></div>${pill(row.status)}</div>`).join("")}
        </div>
      </section>
    </div>
  `;
}

function programForm() {
  return `
    <form class="form-grid" data-create="programs">
      <input name="code" placeholder="Program code" required>
      <input name="name" placeholder="Program name" required>
      <input name="oem" placeholder="OEM" required>
      <select name="commodity">${state.bootstrap.dropdowns.commodities.map((c) => `<option>${escapeHtml(c)}</option>`).join("")}</select>
      <input name="department" value="Design" placeholder="Department">
      <input name="milestone" placeholder="Milestone" value="Design Review">
      <input name="start_date" type="date" required>
      <input name="due_date" type="date" required>
      <input name="award_hours" type="number" placeholder="Award hours" value="1000">
      <input name="utilized_hours" type="number" placeholder="Utilized hours" value="0">
      <input name="billable_hours" type="number" placeholder="Billable hours" value="0">
      <input name="non_billable_hours" type="number" placeholder="Non-billable hours" value="0">
      <input name="plant_support_hours" type="number" placeholder="Plant support hours" value="0">
      <input name="outsourced_hours" type="number" placeholder="Outsourced hours" value="0">
      <input name="weekly_hours" type="number" placeholder="Weekly hours" value="0">
      <input name="leave_hours" type="number" placeholder="Leave hours" value="0">
      <input name="nva_hours" type="number" placeholder="NVA hours" value="0">
      <select name="status"><option>On Track</option><option>WIP</option><option>At Risk</option><option>Delayed</option><option>Closed</option></select>
      <select name="health"><option>Green</option><option>Amber</option><option>Red</option></select>
      <input name="owner" placeholder="Owner" value="${escapeHtml(state.user.name)}">
      <input name="completion" type="number" min="0" max="100" value="0" placeholder="Completion">
      <button class="btn btn-primary" type="submit">Create program</button>
    </form>
  `;
}

// ---------------------------------------------------------------------------
// Dashboard 4 — Resource / Software / Hardware / Seating
// ---------------------------------------------------------------------------

function renderResources() {
  const analyticsData = state.analytics.resources || { kpis: [], insights: [], charts: {}, licenses: [], hardware: [], seating: [], vendors: [] };
  const rows = filterRows(state.cache.resources.items, ["name", "role", "shift", "competency", "availability", "license_status"]);
  const filters = [
    { field: "status", label: "Availability", type: "select", options: ["Available", "Allocated", "Unavailable"] },
  ];
  return `
    <div class="view-stack">
      ${renderFilterBar("resources", filters)}
      ${insightsPanel(analyticsData.insights)}
      ${kpiGrid(analyticsData.kpis)}
      ${chartsGrid([
        analyticsData.charts.resourceLoading,
        analyticsData.charts.allocationByProgram,
        analyticsData.charts.skillMatrix,
        analyticsData.charts.skillHeatmap,
        analyticsData.charts.licenseUsage,
        analyticsData.charts.hardwareAllocation,
        analyticsData.charts.seatingOccupancy,
        analyticsData.charts.contractHouseUsage,
        analyticsData.charts.resourceShortage,
      ])}
      <section class="panel">
        <h2>License expiry timeline</h2>
        ${miniTable(["License", "Vendor", "Seats Used / Total", "Expiry", "Status"], analyticsData.licenses, ["name", "vendor", (r) => `${r.used_seats}/${r.total_seats}`, "expiry_date", (r) => pill(r.status)])}
      </section>
      <section class="panel">
        <h2>Hardware & seating snapshot</h2>
        <div class="split-grid">
          ${miniTable(["Asset", "Type", "Status", "Assigned To"], analyticsData.hardware, ["asset_tag", "type", (r) => pill(r.status), (r) => r.assigned_to || "-"])}
          ${miniTable(["Seat", "Zone", "Status", "Occupant"], analyticsData.seating, ["seat_code", "zone", (r) => pill(r.status), (r) => r.occupant || "-"])}
        </div>
      </section>
      <section class="panel">
        <h2>Resource setup</h2>
        ${resourceForm()}
      </section>
      <section class="panel">
        <h2>Headcount, shifts, competency, software, hardware, seating</h2>
        ${table(["Name", "Role", "Shift", "Competency", "KRA", "License", "Software", "Hardware", "Seating", "Availability", "Utilization", ""], rows.map((r) => [
          r.name, r.role, r.shift, r.competency, r.kra, pill(r.license_status), pill(r.software_status), r.hardware_asset, r.seating, pill(r.availability), `${r.utilization}%`, deleteButton("resources", r.id)
        ]))}
      </section>
    </div>
  `;
}

function resourceForm() {
  return `
    <form class="form-grid" data-create="resources">
      <input name="name" placeholder="Designer name" required>
      <input name="role" placeholder="Role" value="Designer">
      <select name="shift"><option>General</option><option>First</option><option>Second</option><option>Night</option></select>
      <input name="competency" placeholder="Competency map">
      <input name="kra" placeholder="KRA / Goals">
      <input name="contract_house" placeholder="Contract house">
      <input name="rate" type="number" value="0" placeholder="Rate">
      <select name="license_status"><option>Available</option><option>Expiring 12 days</option><option>Blocked</option></select>
      <select name="software_status"><option>Healthy</option><option>Workstation refresh</option><option>Server down</option></select>
      <input name="hardware_asset" placeholder="Hardware asset">
      <input name="seating" placeholder="Seating allocation">
      <select name="availability"><option>Available</option><option>Allocated</option><option>Unavailable</option></select>
      <input name="utilization" type="number" value="0" min="0" max="100" placeholder="Utilization">
      <button class="btn btn-primary" type="submit">Create resource</button>
    </form>
  `;
}

// ---------------------------------------------------------------------------
// Dashboard 3 — Timesheet Tracking
// ---------------------------------------------------------------------------

function renderTimesheets() {
  const analyticsData = state.analytics.timesheets || { kpis: [], insights: [], charts: {} };
  const rows = filterRows(state.cache.timesheets.items, ["designer", "task_type", "program_code", "status", "nva_activity"]);
  const designerOptions = (state.cache.resources?.items || []).map((r) => r.name);
  const filters = [
    { field: "from", label: "From", type: "date" },
    { field: "to", label: "To", type: "date" },
    { field: "designer", label: "Designer", type: "select", options: designerOptions },
  ];
  return `
    <div class="view-stack">
      ${renderFilterBar("timesheets", filters)}
      ${insightsPanel(analyticsData.insights)}
      ${kpiGrid(analyticsData.kpis)}
      ${chartsGrid([
        analyticsData.charts.dailySubmissionTrend,
        analyticsData.charts.weeklyHours,
        analyticsData.charts.monthlyHours,
        analyticsData.charts.yearlyTrend,
        analyticsData.charts.designerHours,
        analyticsData.charts.productiveVsNva,
        analyticsData.charts.approvedVsRejected,
        analyticsData.charts.nvaActivityBreakdown,
        analyticsData.charts.categoryBreakdown,
        analyticsData.charts.productivityRanking,
      ])}
      <section class="panel">
        <h2>Daily timesheet entry</h2>
        ${timesheetForm()}
      </section>
      <section class="panel">
        <div class="tool-row">
          <button class="btn btn-primary" data-export="timesheets" data-format="pdf">Export timesheet PDF</button>
          <button class="btn btn-secondary" data-export="timesheets" data-format="csv">Export CSV</button>
          <button class="btn btn-secondary" data-export="timesheets" data-format="xlsx">Export Excel</button>
        </div>
      </section>
      <section class="panel">
        <h2>Approval workflow: Designer submits, Lead approves, Head reviews, Admin reports</h2>
        ${table(["Designer", "Date", "Task", "Program", "Hours", "NVA", "Leave", "Plant", "Status", "Lead", "Head", "Actions"], rows.map((r) => [
          r.designer, r.work_date, r.task_type, r.program_code, r.working_hours, `${r.nva_activity || "-"} / ${r.nva_hours}h`, r.leave_type || "-", r.plant_support_hours, pill(r.status), pill(r.lead_approval), pill(r.head_review), `${timesheetActions(r)} ${deleteButton("timesheets", r.id)}`
        ]))}
      </section>
    </div>
  `;
}

function timesheetForm() {
  const tasks = state.bootstrap.dropdowns.timesheetTasks.map((task) => `<option>${task}</option>`).join("");
  return `
    <form class="form-grid" data-create="timesheets">
      <input name="work_date" type="date" value="${new Date().toISOString().slice(0, 10)}" required>
      <select name="task_type">${tasks}</select>
      <input name="program_code" placeholder="Program code" value="FHMS-2401">
      <input name="working_hours" type="number" step="0.25" value="8">
      <select name="nva_activity">${tasks}</select>
      <input name="nva_hours" type="number" step="0.25" value="0">
      <select name="leave_type"><option></option><option>Sick leave</option><option>EL</option><option>Half day</option><option>Short leave</option><option>Paternity</option><option>Maternity</option><option>Leave without pay</option></select>
      <input name="meeting_purpose" placeholder="Meeting purpose">
      <input name="training" placeholder="Training">
      <input name="plant_support_hours" type="number" step="0.25" value="0">
      <textarea name="comments" placeholder="Comments"></textarea>
      <button class="btn btn-primary" type="submit">Submit timesheet</button>
    </form>
  `;
}

function timesheetActions(row) {
  const actions = [];
  if (can("timesheets:approve") && row.lead_approval !== "Approved") actions.push(`<button class="btn btn-secondary" data-approve="${row.id}">Lead approve</button>`);
  if (can("timesheets:review") && row.head_review !== "Approved") actions.push(`<button class="btn btn-secondary" data-review="${row.id}">Head review</button>`);
  return actions.join(" ");
}

// ---------------------------------------------------------------------------
// Dashboard 5 — Design Status Tracking
// ---------------------------------------------------------------------------

function renderDesignStatus() {
  const analyticsData = state.analytics["design-status"] || { kpis: [], insights: [], charts: {} };
  const rows = filterRows(state.cache["design-status"].items, ["name", "cadence", "program_code", "commodity", "status", "owner"]);
  const filters = [
    { field: "commodity", label: "Commodity", type: "select", options: state.bootstrap.dropdowns.commodities },
    { field: "status", label: "Status", type: "select", options: state.bootstrap.dropdowns.designStatuses },
  ];
  return `
    <div class="view-stack">
      ${renderFilterBar("design-status", filters)}
      ${insightsPanel(analyticsData.insights)}
      ${kpiGrid(analyticsData.kpis)}
      ${chartsGrid([
        analyticsData.charts.designMaturityGauge,
        analyticsData.charts.statusSplit,
        analyticsData.charts.maturityProgress,
        analyticsData.charts.weeklyProgress,
        analyticsData.charts.monthlyHealth,
        analyticsData.charts.byProgram,
        analyticsData.charts.byCommodity,
        analyticsData.charts.byOwner,
        analyticsData.charts.delayedAging,
        analyticsData.charts.checklistCompletion,
      ])}
      <section class="panel">
        <h2>Add design status record</h2>
        ${designStatusForm()}
      </section>
      <section class="panel">
        <h2>Weekly, monthly, quarterly, and yearly status</h2>
        ${table(["Status", "Cadence", "Program", "Commodity", "Owner", "Progress", "State", ""], rows.map((r) => [
          r.name, r.cadence, r.program_code, r.commodity, r.owner, progress(r.progress), pill(r.status), deleteButton("design-status", r.id)
        ]))}
      </section>
    </div>
  `;
}

function designStatusForm() {
  return `
    <form class="form-grid" data-create="design-status">
      <input name="name" placeholder="Status item name" required>
      <select name="cadence">${state.bootstrap.dropdowns.cadences.map((c) => `<option>${c}</option>`).join("")}</select>
      <input name="program_code" placeholder="Program code" value="FHMS-2401">
      <select name="commodity">${state.bootstrap.dropdowns.commodities.map((c) => `<option>${escapeHtml(c)}</option>`).join("")}</select>
      <select name="status">${state.bootstrap.dropdowns.designStatuses.map((s) => `<option>${s}</option>`).join("")}</select>
      <input name="owner" placeholder="Owner" value="${escapeHtml(state.user.name)}">
      <input name="progress" type="number" min="0" max="100" value="0" placeholder="Progress %">
      <button class="btn btn-primary" type="submit">Add status record</button>
    </form>
  `;
}

// ---------------------------------------------------------------------------
// Dashboard 6 — Issue Tracker
// ---------------------------------------------------------------------------

function renderIssues() {
  const analyticsData = state.analytics.issues || { kpis: [], insights: [], charts: {}, issues: [] };
  const rows = filterRows(analyticsData.issues.length ? analyticsData.issues : state.cache.issues.items, ["title", "program_code", "owner", "priority", "status", "category"]);
  const statuses = ["Open", "WIP", "Hold", "Closed"];
  const filters = [
    { field: "priority", label: "Priority", type: "select", options: state.bootstrap.dropdowns.priorities },
    { field: "status", label: "Status", type: "select", options: state.bootstrap.dropdowns.issueStatuses },
  ];
  return `
    <div class="view-stack">
      ${renderFilterBar("issues", filters)}
      ${insightsPanel(analyticsData.insights)}
      ${kpiGrid(analyticsData.kpis)}
      ${chartsGrid([
        analyticsData.charts.closureGauge,
        analyticsData.charts.closureTrend,
        analyticsData.charts.openVsClosedTrend,
        analyticsData.charts.ownerWiseCount,
        analyticsData.charts.priorityWise,
        analyticsData.charts.agingReport,
        analyticsData.charts.escalationChart,
        analyticsData.charts.programWise,
        analyticsData.charts.oemWise,
        analyticsData.charts.commodityWise,
        analyticsData.charts.categoryWise,
        analyticsData.charts.designReviewPoints,
      ])}
      <section class="panel">
        <h2>Create issue or design review point</h2>
        ${issueForm()}
      </section>
      <section class="kanban-grid">
        ${statuses.map((status) => `
          <div class="kanban-col">
            <h3>${status}</h3>
            ${rows.filter((issue) => issue.status === status).map(issueCard).join("") || "<p>No items</p>"}
          </div>
        `).join("")}
      </section>
    </div>
  `;
}

function issueForm() {
  return `
    <form class="form-grid" data-create="issues">
      <input name="title" placeholder="Issue title" required>
      <input name="program_code" placeholder="Program code" value="FHMS-2401">
      <input name="owner" placeholder="Owner" value="${escapeHtml(state.user.name)}">
      <select name="priority"><option>Critical</option><option>High</option><option>Medium</option><option>Low</option></select>
      <select name="status"><option>Open</option><option>WIP</option><option>Closed</option><option>Hold</option></select>
      <select name="category"><option>Single Issue</option><option>Critical Point</option><option>Design Review Point</option><option>Design Review Schedule</option></select>
      <input name="due_date" type="date" required>
      <input name="review_hours" type="number" step="0.25" value="0" placeholder="Review hours">
      <input name="schedule_date" type="date">
      <select name="escalation"><option>None</option><option>Lead</option><option>Head</option><option>Admin</option></select>
      <textarea name="comments" placeholder="Comments"></textarea>
      <button class="btn btn-primary" type="submit">Create issue</button>
    </form>
  `;
}

function issueCard(issue) {
  const aging = issue.agingDays !== undefined ? issue.agingDays : "-";
  const escalationState = issue.escalationState || "None";
  return `
    <article class="issue-card">
      <h4>${escapeHtml(issue.title)}</h4>
      <p>${escapeHtml(issue.program_code)} / ${escapeHtml(issue.category)}</p>
      <p>Owner ${escapeHtml(issue.owner)} / Due ${escapeHtml(issue.due_date)} / Aging ${aging}d</p>
      <p>${pill(issue.priority)} ${escalationState !== "None" ? pill(escalationState) : ""}</p>
      <div class="tool-row">
        ${can("issues:write") ? `<button class="btn btn-secondary" data-comment-issue="${issue.id}">Comment</button>` : ""}
        ${deleteButton("issues", issue.id)}
      </div>
    </article>
  `;
}

// ---------------------------------------------------------------------------
// Dashboard 7 — Knowledge Bank
// ---------------------------------------------------------------------------

function renderKnowledge() {
  const analyticsData = state.analytics.knowledge || { kpis: [], insights: [], charts: {} };
  const rows = filterRows(state.cache.knowledge.items, ["title", "category", "oem", "program", "commodity", "department", "tags", "summary"]);
  const filters = [
    { field: "category", label: "Category", type: "select", options: ["Design Guidelines", "Best Practices", "Standards and Regulations", "Design Mistakes to Avoid", "Internal Training Material", "Manufacturing Process Videos", "CAD Standards and Guidelines", "Lessons Learnt"] },
    { field: "status", label: "Status", type: "select", options: state.bootstrap.dropdowns.knowledgeStatuses },
  ];
  return `
    <div class="view-stack">
      ${renderFilterBar("knowledge", filters)}
      ${kpiGrid(analyticsData.kpis)}
      ${chartsGrid([
        analyticsData.charts.completionProgress,
        analyticsData.charts.uploadTrend,
        analyticsData.charts.monthlyGrowth,
        analyticsData.charts.approvedVsPending,
        analyticsData.charts.departmentUsage,
        analyticsData.charts.categoryChart,
        analyticsData.charts.mostViewed,
      ])}
      <section class="panel">
        <h2>Upload-ready knowledge item</h2>
        ${knowledgeForm()}
      </section>
      <section class="doc-grid">
        ${rows.map((doc) => `
          <article class="doc-card" data-doc-id="${doc.id}">
            <h4>${escapeHtml(doc.title)}</h4>
            <p>${pill(doc.category)} ${pill(doc.file_type)} ${pill(doc.status)}</p>
            <p>${escapeHtml(doc.summary)}</p>
            <p>Tags: ${escapeHtml(doc.tags)} &middot; Views: ${doc.views || 0}</p>
            <div class="tool-row">
              <button class="btn btn-secondary" data-view-doc="${doc.id}">Open</button>
              ${can("knowledge:write") && doc.status !== "Approved" ? `<button class="btn btn-secondary" data-review-doc="${doc.id}" data-review-status="Approved">Approve</button>` : ""}
              ${can("knowledge:write") && doc.status !== "Rejected" ? `<button class="btn btn-secondary" data-review-doc="${doc.id}" data-review-status="Rejected">Reject</button>` : ""}
              ${deleteButton("knowledge", doc.id)}
            </div>
          </article>
        `).join("") || emptyState("No knowledge documents for the selected filters.")}
      </section>
    </div>
  `;
}

function knowledgeForm() {
  return `
    <form class="form-grid" data-create="knowledge">
      <input name="title" placeholder="Document title" required>
      <select name="category"><option>Design Guidelines</option><option>Best Practices</option><option>Standards and Regulations</option><option>Design Mistakes to Avoid</option><option>Internal Training Material</option><option>Manufacturing Process Videos</option><option>CAD Standards and Guidelines</option></select>
      <input name="oem" placeholder="OEM">
      <input name="program" placeholder="Program">
      <input name="commodity" placeholder="Commodity">
      <input name="department" placeholder="Department" value="Design">
      <input name="tags" placeholder="Tags">
      <select name="file_type"><option>PDF</option><option>PPT</option><option>Excel</option><option>Word</option><option>Image</option><option>Video</option></select>
      <input name="url" placeholder="File URL or storage key">
      <textarea name="summary" placeholder="Summary"></textarea>
      <button class="btn btn-primary" type="submit">Add knowledge item</button>
    </form>
  `;
}

// ---------------------------------------------------------------------------
// Reports & Exports
// ---------------------------------------------------------------------------

function renderReports() {
  const reportTypes = ["program-health", "timesheets", "resources", "issues", "design-status", "knowledge", "licenses"];
  return `
    <div class="view-stack">
      <section class="panel">
        <h2>Report exports</h2>
        <div class="tool-row">
          ${reportTypes.map((type) => `
            <button class="btn btn-primary" data-export="${type}" data-format="pdf">${type} PDF</button>
            <button class="btn btn-secondary" data-export="${type}" data-format="csv">${type} CSV</button>
            <button class="btn btn-secondary" data-export="${type}" data-format="xlsx">${type} Excel</button>
          `).join("")}
        </div>
      </section>
      <section class="split-grid">
        <div class="panel">
          <h2>Program health report preview</h2>
          ${programTable(state.dashboard.programs)}
        </div>
        <div class="panel">
          <h2>Report catalog</h2>
          ${["Excel reports", "PDF reports", "CSV reports", "Program health reports", "Timesheet reports", "Resource reports", "License reports", "NVA reports", "Efficiency reports", "Delayed task reports", "Design status reports", "Knowledge bank reports"].map((item) => `<div class="timeline-row"><strong>${item}</strong><span>${pill("Ready")}</span></div>`).join("")}
        </div>
      </section>
    </div>
  `;
}

// ---------------------------------------------------------------------------
// Dashboard 8 — Admin Control
// ---------------------------------------------------------------------------

function renderAdmin() {
  const analyticsData = state.analytics.admin || { kpis: [], charts: {} };
  const users = filterRows(state.cache.admin.items, ["name", "email", "role", "department"]);
  const masters = filterRows(state.cache.masters.items, ["type", "code", "name", "owner", "status"]);
  return `
    <div class="view-stack">
      ${kpiGrid(analyticsData.kpis)}
      ${chartsGrid([
        analyticsData.charts.roleWiseUsers,
        analyticsData.charts.loginActivityTrend,
        analyticsData.charts.userActivityHeatmap,
        analyticsData.charts.activeVsInactive,
        analyticsData.charts.moduleUsage,
      ])}
      <section class="panel">
        <h2>Audit log timeline</h2>
        ${miniTable(["Actor", "Action", "Entity", "Detail", "When"], analyticsData.charts.auditTimeline || [], ["actor", "action", "entity", "detail", "created_at"])}
      </section>
      <section class="panel">
        <h2>Data change history</h2>
        ${miniTable(["Actor", "Action", "Entity", "Record", "When"], analyticsData.charts.dataChangeHistory || [], ["actor", "action", "entity", "entity_id", "created_at"])}
      </section>
      <section class="panel">
        <h2>User creation and role assignment</h2>
        ${userForm()}
      </section>
      <section class="panel">
        <h2>Users</h2>
        ${table(["Name", "Email", "Role", "Department", "Status", ""], users.map((u) => [u.name, u.email, pill(u.role), u.department, pill(u.status), deleteButton("admin/users", u.id)]))}
      </section>
      <section class="panel">
        <h2>Masters: department, OEM, program, commodity, vendor, software, hardware, seating</h2>
        ${masterForm()}
        ${table(["Type", "Code", "Name", "Owner", "Status", ""], masters.map((m) => [m.type, m.code, m.name, m.owner, pill(m.status), deleteButton("admin/masters", m.id)]))}
      </section>
      <section class="panel">
        <h2>Role and permission matrix</h2>
        <div class="role-matrix">
          ${Object.entries(state.bootstrap.roles).map(([role, permissions]) => `<article><h4>${role}</h4><ul>${permissions.map((p) => `<li>${p}</li>`).join("")}</ul></article>`).join("")}
        </div>
      </section>
    </div>
  `;
}

function userForm() {
  return `
    <form class="form-grid" data-create="admin/users">
      <input name="name" placeholder="Name" required>
      <input name="email" type="email" placeholder="Email" required>
      <select name="role"><option>Admin</option><option>Head</option><option>Lead</option><option>Designer</option><option>HR</option><option>Viewer</option></select>
      <input name="department" placeholder="Department" value="Design">
      <input name="password" placeholder="Temporary password" value="Welcome123">
      <select name="status"><option>Active</option><option>Inactive</option></select>
      <button class="btn btn-primary" type="submit">Create user</button>
    </form>
  `;
}

function masterForm() {
  return `
    <form class="form-grid" data-create="admin/masters">
      <select name="type"><option>department</option><option>oem</option><option>program</option><option>commodity</option><option>resource</option><option>vendor</option><option>software</option><option>hardware</option><option>seating</option></select>
      <input name="code" placeholder="Code" required>
      <input name="name" placeholder="Name" required>
      <input name="owner" placeholder="Owner">
      <select name="status"><option>Active</option><option>Inactive</option></select>
      <button class="btn btn-primary" type="submit">Create master</button>
    </form>
  `;
}

function renderPlugins() {
  const rows = filterRows(state.cache.plugins.items, ["category", "name", "status", "capability", "owner"]);
  return `
    <div class="view-stack">
      <section class="panel">
        <h2>Plugin-ready enterprise ecosystem</h2>
        <p>The scaffold exposes connector inventory and telemetry hooks. Production connectors can bind SSO, CAD, PLM, AI models, Teams, SharePoint, Jira, BI tools, and workflow engines without rewriting core modules.</p>
      </section>
      <section class="plugin-grid">
        ${rows.map((plugin) => `
          <article class="data-card panel">
            <p class="system-label">${escapeHtml(plugin.category)}</p>
            <h3>${escapeHtml(plugin.name)}</h3>
            <p>${escapeHtml(plugin.capability)}</p>
            <p>Owner: ${escapeHtml(plugin.owner)}</p>
            ${pill(plugin.status)}
          </article>
        `).join("")}
      </section>
    </div>
  `;
}

function table(headers, rows) {
  return `
    <div class="table-wrap">
      <table>
        <thead><tr>${headers.map((header) => `<th>${escapeHtml(header)}</th>`).join("")}</tr></thead>
        <tbody>
          ${rows.map((row) => `<tr>${row.map((cell) => `<td>${String(cell).startsWith("<") ? cell : escapeHtml(cell)}</td>`).join("")}</tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function progress(value) {
  const clean = Math.max(0, Math.min(100, Number(value) || 0));
  return `<div class="progress-track"><div class="progress-fill" style="width:${clean}%"></div></div><small>${clean}%</small>`;
}

function formData(form) {
  const data = Object.fromEntries(new FormData(form).entries());
  Object.keys(data).forEach((key) => {
    if (data[key] !== "" && !Number.isNaN(Number(data[key])) && ["hours", "rate", "completion", "utilization", "progress"].some((hint) => key.includes(hint) || key === hint)) {
      data[key] = Number(data[key]);
    }
  });
  return data;
}

function bindViewActions(view) {
  qsa("[data-create]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const route = form.dataset.create;
      try {
        await api(`/api/${route}`, { method: "POST", body: JSON.stringify(formData(form)) });
        toast("Record created");
        trackEvent("record_created", { route });
        await renderView(view);
      } catch (error) {
        toast(error.message);
      }
    });
  });

  qsa("[data-export]").forEach((button) => {
    button.addEventListener("click", async () => {
      const type = button.dataset.export;
      const format = button.dataset.format;
      try {
        const blob = await api(`/api/reports/${type}?format=${format}`, { headers: {} });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `${type}.${format}`;
        link.click();
        URL.revokeObjectURL(url);
        trackEvent("report_exported", { type, format });
      } catch (error) {
        toast(error.message);
      }
    });
  });

  qsa("[data-approve]").forEach((button) => {
    button.addEventListener("click", async () => {
      await api(`/api/timesheets/${button.dataset.approve}/approve`, { method: "POST", body: JSON.stringify({}) });
      toast("Timesheet approved by lead");
      await renderView(view);
    });
  });

  qsa("[data-review]").forEach((button) => {
    button.addEventListener("click", async () => {
      await api(`/api/timesheets/${button.dataset.review}/review`, { method: "POST", body: JSON.stringify({}) });
      toast("Timesheet reviewed by head");
      await renderView(view);
    });
  });

  qsa("[data-comment-issue]").forEach((button) => {
    button.addEventListener("click", async () => {
      const comment = prompt("Issue comment", "Reviewed in design meeting");
      if (!comment) return;
      await api(`/api/issues/${button.dataset.commentIssue}/comment`, {
        method: "POST",
        body: JSON.stringify({ comment }),
      });
      toast("Issue comment added");
      await renderView(view);
    });
  });

  qsa("[data-review-doc]").forEach((button) => {
    button.addEventListener("click", async () => {
      await api(`/api/knowledge/${button.dataset.reviewDoc}/review`, {
        method: "POST",
        body: JSON.stringify({ status: button.dataset.reviewStatus }),
      });
      toast(`Document marked ${button.dataset.reviewStatus}`);
      await renderView(view);
    });
  });

  qsa("[data-view-doc]").forEach((button) => {
    button.addEventListener("click", async () => {
      try {
        await api(`/api/knowledge/${button.dataset.viewDoc}/view`, { method: "POST", body: JSON.stringify({}) });
      } catch {
        // View counter is best-effort; ignore failures.
      }
      await renderView(view);
    });
  });

  qsa("[data-delete]").forEach((button) => {
    button.addEventListener("click", async () => {
      const [module, id] = button.dataset.delete.split(":");
      if (!confirm("Delete this record? This cannot be undone.")) return;
      try {
        await api(`/api/${module}/${id}/delete`, { method: "POST", body: JSON.stringify({}) });
        toast("Record deleted");
        trackEvent("record_deleted", { module });
        await renderView(view);
      } catch (error) {
        toast(error.message);
      }
    });
  });

  qsa("[data-filter-panel]").forEach((panel) => {
    const filterView = panel.dataset.filterPanel;
    qsa("[data-filter]", panel).forEach((input) => {
      input.addEventListener("change", async () => {
        state.filters[filterView] = state.filters[filterView] || {};
        if (input.value) state.filters[filterView][input.dataset.filter] = input.value;
        else delete state.filters[filterView][input.dataset.filter];
        await renderView(filterView);
      });
    });
  });

  qsa("[data-clear-filters]").forEach((button) => {
    button.addEventListener("click", async () => {
      state.filters[button.dataset.clearFilters] = {};
      await renderView(button.dataset.clearFilters);
    });
  });
}

init().catch((error) => {
  document.body.innerHTML = `<pre style="padding:24px;color:#c9362c">${escapeHtml(error.stack || error.message)}</pre>`;
});
