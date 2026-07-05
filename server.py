import base64
import csv
import hashlib
import hmac
import json
import os
import secrets
import shutil
import sqlite3
import time
import zipfile
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO, StringIO
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import analytics
import seed_data


ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"
DATA_DIR = Path(os.environ["DDMS_DATA_DIR"]) if os.environ.get("DDMS_DATA_DIR") else ROOT / "data"
DB_PATH = DATA_DIR / "iac_platform.db"
SECRET = os.environ.get("DDMS_SECRET", "change-this-secret-before-production")
HOST = os.environ.get("DDMS_HOST", "0.0.0.0")
PORT = int(os.environ.get("DDMS_PORT", "8765"))

# Bump whenever create_schema() changes shape OR seed_data.py's generation
# logic changes meaningfully (e.g. timesheet density/date-window changes) --
# a stale seeded database won't reflect the new generator otherwise, since
# seed_if_needed() only ever tops up an empty `users` table. init_database()
# backs up and recreates the database when the stored version doesn't match
# (see docs/issue_log.md ISS-026) rather than trying to ALTER an existing
# table or guess whether seed data needs refreshing.
SCHEMA_VERSION = 3


ROLE_PERMISSIONS = {
    "Admin": {"*"},
    "Head": {
        "dashboard:read",
        "programs:write",
        "resources:write",
        "timesheets:read",
        "timesheets:review",
        "issues:read",
        "issues:write",
        "knowledge:write",
        "reports:read",
        "admin:read",
        "plugins:read",
    },
    "Lead": {
        "dashboard:read",
        "programs:write",
        "resources:read",
        "timesheets:read",
        "timesheets:approve",
        "issues:read",
        "issues:write",
        "knowledge:write",
        "reports:read",
        "plugins:read",
    },
    "Designer": {
        "dashboard:read",
        "programs:read",
        "resources:read",
        "timesheets:read",
        "timesheets:write",
        "issues:read",
        "issues:write",
        "knowledge:read",
        "reports:read",
    },
    "HR": {
        "dashboard:read",
        "resources:write",
        "timesheets:read",
        "reports:read",
        "admin:read",
    },
    "Viewer": {
        "dashboard:read",
        "programs:read",
        "resources:read",
        "timesheets:read",
        "issues:read",
        "knowledge:read",
        "reports:read",
        "plugins:read",
    },
}


IMAGE_ASSETS = {
    "logo": "https://a.storyblok.com/f/286735934510043/749x123/25ac9d9b03/iac-group-logo.png",
    "hero": "https://a.storyblok.com/f/286735934510043/1500x843/eb79e0d946/road_photo_iacgroup_sustainability_opt.webp",
    "technology": "https://a.storyblok.com/f/286735934510043/1500x1500/8a9b06fb8d/ecomat-tech.webp",
    "solutions": "https://a.storyblok.com/f/286735934510043/1200x800/1dc97fb96c/ip_assembly_photo__1_.jpg",
    "ev": "https://a.storyblok.com/f/286735934510043/987x1481/8432169c80/ev_systems_987x1481.png",
    "door": "https://a.storyblok.com/f/286735934510043/330x250/a75ee3335e/door_trim.webp",
    "console": "https://a.storyblok.com/f/286735934510043/330x250/54c2208c80/consoles.webp",
    "cockpit": "https://a.storyblok.com/f/286735934510043/330x250/bf66ec1652/ip.webp",
    "overhead": "https://a.storyblok.com/f/286735934510043/330x250/45625f3407/overhead.webp",
}


PPT_TRACE = [
    {"slide": 1, "requirement": "Digitisation landing, design dashboard, FHMS, resource, timesheet, knowledge bank", "implemented": "Landing website, app shell, dashboard, FHMS, resources, timesheets, knowledge bank"},
    {"slide": 2, "requirement": "Design department portal module list", "implemented": "Sidebar navigation and module registry"},
    {"slide": 3, "requirement": "Resource, contract house, software, hardware, seating status", "implemented": "Resource Management analytics, Admin masters, resource reports"},
    {"slide": 4, "requirement": "Award vs utilized hours, billable/non-billable, plant support, outsourced work", "implemented": "FHMS program model, health charts, program reports, analytics"},
    {"slide": 5, "requirement": "Program hours status", "implemented": "Program Management/FHMS analytics screens and APIs"},
    {"slide": 6, "requirement": "Issue tracker, critical points, design reviews, hours, calendar", "implemented": "Issue Tracker analytics, aging, auto-escalation"},
    {"slide": 7, "requirement": "Weekly/monthly/quarterly/yearly design status for all commodities/programs", "implemented": "Design Status analytics with cadence filters and maturity %"},
    {"slide": 8, "requirement": "FHMS timeline tracking, delayed program reports, team org chart", "implemented": "Timeline, delayed report API, milestone tracking"},
    {"slide": 9, "requirement": "Timesheet, NVA, efficiency by designer/team/program/department/OEM", "implemented": "Timesheets with NVA fields, efficiency/compliance formulas"},
    {"slide": 10, "requirement": "Design dashboard KPI status list", "implemented": "16 KPI tiles (DB-backed) plus formula-driven executive KPIs"},
    {"slide": 11, "requirement": "Knowledge bank categories", "implemented": "Searchable document library with approval workflow and completion %"},
    {"slide": 12, "requirement": "Closing slide", "implemented": "Roadmap, issue log, QA completion workflow"},
]


def now_iso():
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def b64url_encode(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64url_decode(value):
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode((value + padding).encode("ascii"))


def json_dumps(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=True)


def make_password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120000)
    return f"{b64url_encode(salt)}${b64url_encode(digest)}"


def verify_password(password, stored):
    try:
        salt_text, digest_text = stored.split("$", 1)
        salt = b64url_decode(salt_text)
        expected = b64url_decode(digest_text)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120000)
    return hmac.compare_digest(candidate, expected)


def make_token(user):
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "name": user["name"],
        "exp": int(time.time()) + 8 * 60 * 60,
    }
    signing_input = f"{b64url_encode(json_dumps(header).encode())}.{b64url_encode(json_dumps(payload).encode())}"
    signature = hmac.new(SECRET.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{b64url_encode(signature)}"


def verify_token(token):
    try:
        header_part, payload_part, signature_part = token.split(".")
        signing_input = f"{header_part}.{payload_part}"
        expected = hmac.new(SECRET.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, b64url_decode(signature_part)):
            return None
        payload = json.loads(b64url_decode(payload_part))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def rows_to_dicts(rows):
    result = []
    for row in rows:
        item = dict(row)
        for key in ("metadata", "attachments"):
            if key in item and item[key]:
                try:
                    item[key] = json.loads(item[key])
                except json.JSONDecodeError:
                    pass
        result.append(item)
    return result


def create_schema(conn):
    conn.executescript(
        """
        create table if not exists meta (
            id integer primary key check (id = 1),
            schema_version integer not null
        );

        create table if not exists users (
            id integer primary key autoincrement,
            name text not null,
            email text unique not null,
            password_hash text not null,
            role text not null,
            department text not null default 'Design',
            status text not null default 'Active',
            created_at text not null
        );

        create table if not exists master_records (
            id integer primary key autoincrement,
            type text not null,
            code text not null,
            name text not null,
            owner text,
            status text not null default 'Active',
            metadata text default '{}',
            unique(type, code)
        );

        create table if not exists programs (
            id integer primary key autoincrement,
            code text unique not null,
            name text not null,
            oem text not null,
            commodity text not null,
            department text not null,
            milestone text not null,
            start_date text not null,
            due_date text not null,
            award_hours real not null,
            utilized_hours real not null,
            billable_hours real not null,
            non_billable_hours real not null,
            plant_support_hours real not null,
            outsourced_hours real not null,
            weekly_hours real not null,
            leave_hours real not null,
            nva_hours real not null,
            status text not null,
            health text not null,
            owner text not null,
            completion integer not null default 0
        );

        create table if not exists program_milestones (
            id integer primary key autoincrement,
            program_code text not null,
            name text not null,
            planned_date text not null,
            actual_date text,
            status text not null default 'Pending',
            sequence integer not null default 0
        );

        create table if not exists resources (
            id integer primary key autoincrement,
            name text not null,
            role text not null,
            shift text not null,
            competency text not null,
            kra text not null,
            contract_house text,
            rate real not null default 0,
            license_status text not null,
            software_status text not null,
            hardware_asset text not null,
            seating text not null,
            availability text not null,
            utilization integer not null default 0
        );

        create table if not exists software_licenses (
            id integer primary key autoincrement,
            name text not null,
            vendor text,
            total_seats integer not null default 0,
            used_seats integer not null default 0,
            expiry_date text not null,
            status text not null default 'Active'
        );

        create table if not exists hardware_assets (
            id integer primary key autoincrement,
            asset_tag text unique not null,
            type text not null,
            status text not null default 'Available',
            assigned_to text,
            program_code text
        );

        create table if not exists seating_allocations (
            id integer primary key autoincrement,
            seat_code text unique not null,
            zone text not null,
            status text not null default 'Vacant',
            occupant text
        );

        create table if not exists contract_house_vendors (
            id integer primary key autoincrement,
            name text not null,
            headcount integer not null default 0,
            rate_card text,
            status text not null default 'Active'
        );

        create table if not exists kpi_targets (
            id integer primary key autoincrement,
            metric_key text unique not null,
            label text not null,
            category text not null,
            dashboard text not null,
            target_value real,
            manual_current_value text,
            unit text,
            trend_direction text,
            period text,
            status text default 'Blue'
        );

        create table if not exists design_status (
            id integer primary key autoincrement,
            name text not null,
            cadence text not null,
            program_code text not null,
            commodity text not null,
            status text not null,
            owner text not null,
            progress integer not null,
            updated_at text not null
        );

        create table if not exists timesheets (
            id integer primary key autoincrement,
            user_id integer not null,
            designer text not null,
            work_date text not null,
            task_type text not null,
            program_code text not null,
            working_hours real not null,
            nva_activity text,
            nva_hours real not null default 0,
            leave_type text,
            meeting_purpose text,
            training text,
            plant_support_hours real not null default 0,
            status text not null,
            lead_approval text not null default 'Pending',
            head_review text not null default 'Pending',
            comments text,
            created_at text not null
        );

        create table if not exists issues (
            id integer primary key autoincrement,
            title text not null,
            program_code text not null,
            owner text not null,
            priority text not null,
            status text not null,
            category text not null,
            due_date text not null,
            escalation text not null default 'None',
            review_hours real not null default 0,
            schedule_date text,
            attachments text default '[]',
            comments text,
            created_at text not null
        );

        create table if not exists knowledge_docs (
            id integer primary key autoincrement,
            title text not null,
            category text not null,
            oem text,
            program text,
            commodity text,
            department text,
            tags text,
            file_type text not null,
            url text,
            summary text not null,
            created_at text not null,
            status text not null default 'Pending Review',
            views integer not null default 0
        );

        create table if not exists plugin_connectors (
            id integer primary key autoincrement,
            category text not null,
            name text not null,
            status text not null,
            capability text not null,
            owner text not null
        );

        create table if not exists audit_logs (
            id integer primary key autoincrement,
            actor text not null,
            action text not null,
            entity text not null,
            entity_id text,
            detail text,
            created_at text not null
        );
        """
    )

    plugins = [
        ("Authentication & Security", "Azure AD / Okta / LDAP", "Planned", "SSO, MFA, RBAC, audit logs, user activity tracking", "Cyber Security Agent"),
        ("Engineering Software", "CATIA / NX / Creo / SolidWorks", "Planned", "CAD metadata, file references, design automation handoff", "CAD Standards Agent"),
        ("PLM", "Teamcenter / Windchill / ENOVIA / SAP PLM", "Planned", "Program, part, drawing, milestone synchronization", "Program Manager Agent"),
        ("AI Services", "OpenAI / Claude / Gemini / Ollama", "Ready for key", "Copilot, document reader, report generator, risk prediction", "AI Analytics Agent"),
        ("Communication", "Teams / Slack / Outlook", "Planned", "Escalations, approval reminders, meeting summaries", "Documentation Agent"),
        ("File Management", "SharePoint / OneDrive / S3 / NAS", "Planned", "Document versioning, check-in/check-out, approvals", "Knowledge Bank Agent"),
        ("Project Management", "Jira / Azure DevOps", "Planned", "Task sync, issue sync, sprint and program tracking", "Issue Tracker Agent"),
        ("Reporting & BI", "Power BI / Tableau / Grafana", "Planned", "Executive dashboards and KPI federation", "CEO Dashboard Agent"),
        ("Workflow Engine", "Camunda / Temporal / Airflow", "Planned", "Approval workflows, SLA tracking, reminders", "Workflow Agent"),
        ("Product Analytics", "Amplitude", "Interface stub", "Usage telemetry events from every major module", "Continuous Improvement Agent"),
    ]
    existing_plugins = conn.execute("select count(*) as count from plugin_connectors").fetchone()["count"]
    if not existing_plugins:
        conn.executemany(
            "insert into plugin_connectors (category, name, status, capability, owner) values (?, ?, ?, ?, ?)",
            plugins,
        )
    conn.commit()


def seed_if_needed(conn):
    existing = conn.execute("select count(*) as count from users").fetchone()["count"]
    if existing:
        return
    seed_data.seed_all(conn)
    conn.commit()


def audit(conn, actor, action, entity, entity_id="", detail=""):
    conn.execute(
        "insert into audit_logs (actor, action, entity, entity_id, detail, created_at) values (?, ?, ?, ?, ?, ?)",
        (actor, action, entity, str(entity_id), detail, now_iso()),
    )


# ---------------------------------------------------------------------------
# Schema migration — see docs/issue_log.md ISS-026. create table if not
# exists cannot retrofit columns onto an existing table, and seed_if_needed
# only tops up an empty database, so a version bump backs up the old file
# (never deletes it) and reseeds fresh on a new one.
# ---------------------------------------------------------------------------


def current_db_version():
    if not DB_PATH.exists():
        return 0
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        row = conn.execute("select schema_version from meta where id = 1").fetchone()
        return row["schema_version"] if row else 0
    except sqlite3.OperationalError:
        return 0
    finally:
        conn.close()


def _retry_on_lock(action, attempts=6, delay=0.25):
    """Windows (and network-share/AV-scanned) files can stay briefly locked
    right after being closed. Retry with backoff instead of crashing startup
    on a transient PermissionError (see docs/issue_log.md ISS-026)."""
    last_error = None
    for attempt in range(attempts):
        try:
            action()
            return
        except OSError as exc:
            last_error = exc
            time.sleep(delay * (attempt + 1))
    raise last_error


def backup_stale_db():
    if not DB_PATH.exists():
        return
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    backup_path = DATA_DIR / f"iac_platform.db.bak-{timestamp}"
    suffix = 0
    while backup_path.exists():
        suffix += 1
        backup_path = DATA_DIR / f"iac_platform.db.bak-{timestamp}-{suffix}"
    try:
        _retry_on_lock(lambda: DB_PATH.rename(backup_path))
    except OSError:
        _retry_on_lock(lambda: shutil.copy2(DB_PATH, backup_path))
        _retry_on_lock(lambda: DB_PATH.unlink(missing_ok=True))
    print(f"DDMS schema upgraded to v{SCHEMA_VERSION}: previous database preserved at {backup_path.name}")


def init_database():
    if current_db_version() < SCHEMA_VERSION:
        backup_stale_db()
    with connect() as conn:
        create_schema(conn)
        conn.execute("insert or replace into meta (id, schema_version) values (1, ?)", (SCHEMA_VERSION,))
        conn.commit()
        seed_if_needed(conn)


# ---------------------------------------------------------------------------
# Analytics payload assembly — fetches raw rows, then delegates every
# formula/filter/insight computation to analytics.py (pure functions).
# ---------------------------------------------------------------------------


def fetch_all(conn):
    return {
        "programs": rows_to_dicts(conn.execute("select * from programs order by due_date").fetchall()),
        "milestones": rows_to_dicts(conn.execute("select * from program_milestones order by program_code, sequence").fetchall()),
        "resources": rows_to_dicts(conn.execute("select * from resources order by utilization desc").fetchall()),
        "timesheets": rows_to_dicts(conn.execute("select * from timesheets order by work_date desc, id desc").fetchall()),
        "issues": rows_to_dicts(conn.execute("select * from issues order by created_at desc").fetchall()),
        "designStatus": rows_to_dicts(conn.execute("select * from design_status order by name").fetchall()),
        "knowledge": rows_to_dicts(conn.execute("select * from knowledge_docs order by created_at desc").fetchall()),
        "licenses": rows_to_dicts(conn.execute("select * from software_licenses order by name").fetchall()),
        "hardware": rows_to_dicts(conn.execute("select * from hardware_assets order by asset_tag").fetchall()),
        "seating": rows_to_dicts(conn.execute("select * from seating_allocations order by seat_code").fetchall()),
        "vendors": rows_to_dicts(conn.execute("select * from contract_house_vendors order by name").fetchall()),
        "kpiTargets": rows_to_dicts(conn.execute("select * from kpi_targets order by id").fetchall()),
        "users": rows_to_dicts(conn.execute("select id, name, email, role, department, status, created_at from users order by name").fetchall()),
        "auditLogs": rows_to_dicts(conn.execute("select * from audit_logs order by created_at desc").fetchall()),
    }


def dashboard_payload(conn, query=None):
    return analytics.executive_analytics(fetch_all(conn), query or {})


def bootstrap_payload(user=None):
    nav = [
        {"id": "dashboard", "label": "Design Dashboard", "permission": "dashboard:read"},
        {"id": "programs", "label": "Program Management / FHMS", "permission": "programs:read"},
        {"id": "resources", "label": "Resource Management", "permission": "resources:read"},
        {"id": "timesheets", "label": "Timesheet Tracking", "permission": "timesheets:read"},
        {"id": "design-status", "label": "Design Status Tracking", "permission": "programs:read"},
        {"id": "issues", "label": "Issue Tracker", "permission": "issues:read"},
        {"id": "knowledge", "label": "Knowledge Bank", "permission": "knowledge:read"},
        {"id": "reports", "label": "Reports & Exports", "permission": "reports:read"},
        {"id": "admin", "label": "Admin Control", "permission": "admin:read"},
        {"id": "plugins", "label": "Plugins & AI Services", "permission": "plugins:read"},
    ]
    return {
        "platform": {
            "name": "Design Department Digitisation Portal",
            "shortName": "DDMS",
            "tagline": "Engineering intelligence for design operations, FHMS, resources, timesheets, knowledge, and controlled delivery.",
            "version": "0.2.0-analytics",
        },
        "landing": {
            "headline": "Building a digitised design department for precise automotive execution",
            "subhead": "Inspired by IAC's global automotive interiors language, the portal connects design KPIs, program health, resource planning, issue control, timesheets, knowledge, AI services, and enterprise integrations.",
            "sections": [
                "Technology",
                "Solutions",
                "EV Systems",
                "Door Trim Systems",
                "Console Systems",
                "Instrument Panels & Cockpit Systems",
                "Overhead Systems",
                "Suppliers",
                "Company",
                "Careers",
            ],
        },
        "assets": IMAGE_ASSETS,
        "navigation": nav,
        "roles": {role: sorted(permissions) for role, permissions in ROLE_PERMISSIONS.items()},
        "traceability": PPT_TRACE,
        "dropdowns": {
            "timesheetTasks": [
                "3D Design",
                "CAS Convergence",
                "2D Drawing",
                "Documentation",
                "Polyworks",
                "Packaging",
                "Lessons Learnt",
                "DFM",
                "Network downtime",
                "License unavailability",
                "Power cut off",
                "Server down",
                "HR activities",
                "FTP down",
                "Workstation unavailable",
                "Sick leave",
                "EL",
                "Half day",
                "Short leave",
                "Paternity",
                "Maternity",
                "Leave without pay",
                "Internal training",
                "HR training",
                "Customer meeting",
                "Internal meeting",
                "Team meeting",
            ],
            "issueStatuses": ["Open", "WIP", "Closed", "Hold"],
            "priorities": ["Critical", "High", "Medium", "Low"],
            "cadences": ["Weekly", "Monthly", "Quarterly", "Yearly"],
            "designStatuses": ["Open", "WIP", "On Track", "At Risk", "Delayed", "Closed"],
            "knowledgeStatuses": ["Pending Review", "Approved", "Rejected"],
            "oems": [name for _, name, _ in seed_data.OEMS],
            "commodities": [name for _, name in seed_data.COMMODITIES],
        },
        "user": user,
    }


def csv_bytes(rows):
    if not rows:
        return b""
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def pdf_report_bytes(title, rows, summary):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), rightMargin=28, leftMargin=28, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Paragraph(summary, styles["BodyText"]), Spacer(1, 12)]
    if rows:
        columns = list(rows[0].keys())[:8]
        table_data = [columns]
        for row in rows[:20]:
            table_data.append([str(row.get(col, ""))[:42] for col in columns])
        table = Table(table_data, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d2a32")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#b6c0c7")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f6")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(table)
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"Generated {now_iso()} by DDMS report service.", styles["Italic"]))
    doc.build(story)
    return buffer.getvalue()


def _xlsx_xml_escape(value):
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def xlsx_report_bytes(title, rows):
    """Minimal stdlib-only .xlsx writer (zipfile + hand-rolled OOXML XML).

    Chosen over an optional dependency (the pattern used for PDF) because
    Excel export is a required deliverable on nearly every dashboard, not an
    optional one — see docs/issue_log.md ISS-018. Produces one worksheet with
    a bold header row; every cell is written as an inline string, which is
    valid OOXML and avoids needing a shared-strings table.
    """
    columns = list(rows[0].keys()) if rows else ["No data"]
    sheet_rows = [columns] + [[row.get(col, "") for col in columns] for row in rows]

    def cell_xml(col_index, row_index, value):
        ref = f"{_col_letter(col_index)}{row_index}"
        style = ' s="1"' if row_index == 1 else ""
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return f'<c r="{ref}"{style}><v>{value}</v></c>'
        text = _xlsx_xml_escape(value)
        return f'<c r="{ref}"{style} t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'

    def _col_letter(index):
        letters = ""
        index += 1
        while index:
            index, remainder = divmod(index - 1, 26)
            letters = chr(65 + remainder) + letters
        return letters

    rows_xml = []
    for r_idx, row in enumerate(sheet_rows, start=1):
        cells = "".join(cell_xml(c_idx, r_idx, value) for c_idx, value in enumerate(row))
        rows_xml.append(f'<row r="{r_idx}">{cells}</row>')
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(rows_xml)}</sheetData></worksheet>'
    )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{_xlsx_xml_escape(title[:28] or "Report")}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
        '<borders count="1"><border/></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0"/></cellStyleXfs>'
        '<cellXfs count="2"><xf numFmtId="0" fontId="0" xfId="0"/><xf numFmtId="0" fontId="1" xfId="0" applyFont="1"/></cellXfs>'
        "</styleSheet>"
    )

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", workbook_xml)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/styles.xml", styles_xml)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buffer.getvalue()


class DDMSHandler(SimpleHTTPRequestHandler):
    server_version = "DDMS/0.2"

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.handle_api("GET", parsed)
            return
        self.serve_static(parsed.path)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self.handle_api("POST", parsed)
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Unknown route")

    def serve_static(self, path):
        target = STATIC_DIR / "index.html" if path in ("", "/") else STATIC_DIR / path.lstrip("/")
        try:
            resolved = target.resolve()
            if STATIC_DIR.resolve() not in resolved.parents and resolved != STATIC_DIR.resolve():
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            if not resolved.exists() or not resolved.is_file():
                resolved = STATIC_DIR / "index.html"
            content_types = {
                ".html": "text/html; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".json": "application/json; charset=utf-8",
                ".svg": "image/svg+xml",
            }
            data = resolved.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_types.get(resolved.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            # HTML/JS/CSS change frequently during active development; force
            # the browser to always revalidate rather than silently serving
            # a stale cached copy after a fix ships (a real source of
            # confusion during the graph-engine iteration -- see
            # docs/graph_issue_log.md).
            self.send_header("Cache-Control", "no-cache, must-revalidate")
            self.end_headers()
            self.wfile.write(data)
        except OSError as exc:
            self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def send_json(self, payload, status=HTTPStatus.OK):
        raw = json.dumps(payload, indent=2, ensure_ascii=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def send_bytes(self, raw, content_type, filename=None):
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(raw)

    def auth_user(self, conn):
        header = self.headers.get("Authorization", "")
        token = ""
        if header.startswith("Bearer "):
            token = header.split(" ", 1)[1].strip()
        if not token:
            return None
        payload = verify_token(token)
        if not payload:
            return None
        row = conn.execute("select * from users where id = ? and status = 'Active'", (payload["sub"],)).fetchone()
        return dict(row) if row else None

    def has_permission(self, user, permission):
        if not permission:
            return True
        permissions = ROLE_PERMISSIONS.get(user["role"], set())
        if "*" in permissions or permission in permissions:
            return True
        if permission.endswith(":read"):
            domain = permission.split(":", 1)[0]
            return any(item.startswith(f"{domain}:") for item in permissions)
        return False

    def require_user(self, conn, permission=None):
        user = self.auth_user(conn)
        if not user:
            self.send_json({"error": "Authentication required"}, HTTPStatus.UNAUTHORIZED)
            return None
        if not self.has_permission(user, permission):
            self.send_json({"error": "Forbidden", "requiredPermission": permission}, HTTPStatus.FORBIDDEN)
            return None
        return user

    def handle_api(self, method, parsed):
        path = parsed.path
        parts = [part for part in path.split("/") if part]
        query = parse_qs(parsed.query)
        try:
            with connect() as conn:
                if method == "POST" and path == "/api/auth/login":
                    self.login(conn)
                    return
                if method == "POST" and path == "/api/auth/forgot-password":
                    body = self.read_json()
                    self.send_json({"ok": True, "message": "Password reset workflow queued", "resetTicket": f"RESET-{secrets.token_hex(4).upper()}", "email": body.get("email", "")})
                    return
                if method == "GET" and path == "/api/bootstrap":
                    user = self.auth_user(conn)
                    self.send_json(bootstrap_payload(public_user(user)))
                    return

                if method == "POST" and path == "/api/auth/change-password":
                    self.change_password(conn)
                    return
                if method == "POST" and path == "/api/auth/logout":
                    user = self.require_user(conn)
                    if not user:
                        return
                    audit(conn, user["email"], "logout", "session", "", "User logged out")
                    conn.commit()
                    self.send_json({"ok": True})
                    return
                if method == "GET" and path == "/api/me":
                    user = self.require_user(conn)
                    if user:
                        self.send_json({"user": public_user(user), "permissions": sorted(ROLE_PERMISSIONS.get(user["role"], []))})
                    return
                if method == "GET" and path == "/api/dashboard":
                    user = self.require_user(conn, "dashboard:read")
                    if user:
                        self.send_json(dashboard_payload(conn, query))
                    return

                if len(parts) >= 2 and parts[1] == "reports":
                    user = self.require_user(conn, "reports:read")
                    if not user:
                        return
                    self.handle_reports(conn, parts, query)
                    return

                # module -> (table, read_perm, write_perm, delete_perm)
                table_routes = {
                    "programs": ("programs", "programs:read", "programs:write", "admin:delete"),
                    "resources": ("resources", "resources:read", "resources:write", "admin:delete"),
                    "timesheets": ("timesheets", "timesheets:read", "timesheets:write", "admin:delete"),
                    "issues": ("issues", "issues:read", "issues:write", "admin:delete"),
                    "knowledge": ("knowledge_docs", "knowledge:read", "knowledge:write", "admin:delete"),
                    "design-status": ("design_status", "programs:read", "programs:write", "admin:delete"),
                    "plugins": ("plugin_connectors", "plugins:read", None, None),
                }
                analytics_fns = {
                    "programs": analytics.programs_analytics,
                    "timesheets": analytics.timesheets_analytics,
                    "resources": analytics.resources_analytics,
                    "design-status": analytics.design_status_analytics,
                    "issues": analytics.issues_analytics,
                    "knowledge": analytics.knowledge_analytics,
                }

                if len(parts) == 3 and parts[1] in analytics_fns and parts[2] == "analytics":
                    module = parts[1]
                    read_perm = table_routes[module][1]
                    user = self.require_user(conn, read_perm)
                    if user:
                        self.send_json(analytics_fns[module](fetch_all(conn), query))
                    return

                if len(parts) == 3 and parts[1] == "admin" and parts[2] == "analytics":
                    user = self.require_user(conn, "admin:read")
                    if user:
                        self.send_json(analytics.admin_analytics(fetch_all(conn), query))
                    return

                if len(parts) == 4 and parts[1] in table_routes and parts[3] == "delete" and method == "POST":
                    table, _, _, delete_perm = table_routes[parts[1]]
                    if not delete_perm:
                        self.send_json({"error": "Delete not supported for this module"}, HTTPStatus.NOT_FOUND)
                        return
                    user = self.require_user(conn, delete_perm)
                    if user:
                        self.delete_record(conn, table, parts[2], user)
                    return

                if len(parts) == 2 and parts[1] in table_routes:
                    table, read_perm, write_perm, _ = table_routes[parts[1]]
                    if method == "GET":
                        user = self.require_user(conn, read_perm)
                        if user:
                            self.list_table(conn, table, query=query)
                        return
                    if method == "POST" and write_perm:
                        user = self.require_user(conn, write_perm)
                        if user:
                            self.create_record(conn, table, user)
                        return

                if len(parts) == 4 and parts[1] == "knowledge" and parts[3] == "review" and method == "POST":
                    user = self.require_user(conn, "knowledge:write")
                    if user:
                        self.review_knowledge(conn, parts[2], user)
                    return

                if len(parts) == 4 and parts[1] == "knowledge" and parts[3] == "view" and method == "POST":
                    user = self.require_user(conn, "knowledge:read")
                    if user:
                        conn.execute("update knowledge_docs set views = views + 1 where id = ?", (parts[2],))
                        conn.commit()
                        self.send_json({"ok": True})
                    return

                if path == "/api/admin/users":
                    if method == "GET":
                        user = self.require_user(conn, "admin:read")
                        if user:
                            self.list_table(conn, "users", hide_password=True)
                        return
                    if method == "POST":
                        user = self.require_user(conn, "admin:write")
                        if user:
                            self.create_user(conn, user)
                        return

                if len(parts) == 5 and parts[1] == "admin" and parts[2] == "users" and parts[4] == "delete" and method == "POST":
                    user = self.require_user(conn, "admin:delete")
                    if user:
                        self.delete_record(conn, "users", parts[3], user)
                    return

                if path == "/api/admin/masters":
                    if method == "GET":
                        user = self.require_user(conn, "admin:read")
                        if user:
                            self.list_table(conn, "master_records")
                        return
                    if method == "POST":
                        user = self.require_user(conn, "admin:write")
                        if user:
                            self.create_record(conn, "master_records", user)
                        return

                if len(parts) == 5 and parts[1] == "admin" and parts[2] == "masters" and parts[4] == "delete" and method == "POST":
                    user = self.require_user(conn, "admin:delete")
                    if user:
                        self.delete_record(conn, "master_records", parts[3], user)
                    return

                if len(parts) == 4 and parts[1] == "timesheets" and parts[3] == "approve" and method == "POST":
                    user = self.require_user(conn, "timesheets:approve")
                    if user:
                        self.approve_timesheet(conn, parts[2], user)
                    return

                if len(parts) == 4 and parts[1] == "timesheets" and parts[3] == "review" and method == "POST":
                    user = self.require_user(conn, "timesheets:review")
                    if user:
                        self.review_timesheet(conn, parts[2], user)
                    return

                if len(parts) == 4 and parts[1] == "issues" and parts[3] == "comment" and method == "POST":
                    user = self.require_user(conn, "issues:write")
                    if user:
                        self.comment_issue(conn, parts[2], user)
                    return

                self.send_json({"error": "Unknown API route", "path": path}, HTTPStatus.NOT_FOUND)
        except json.JSONDecodeError:
            self.send_json({"error": "Invalid JSON body"}, HTTPStatus.BAD_REQUEST)
        except sqlite3.IntegrityError as exc:
            self.send_json({"error": "Database constraint failed", "detail": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self.send_json({"error": "Unhandled server error", "detail": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def login(self, conn):
        body = self.read_json()
        email = body.get("email", "").strip().lower()
        password = body.get("password", "")
        row = conn.execute("select * from users where lower(email) = ? and status = 'Active'", (email,)).fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            audit(conn, email or "unknown", "login_failed", "session", "", "Invalid email or password")
            conn.commit()
            self.send_json({"error": "Invalid email or password"}, HTTPStatus.UNAUTHORIZED)
            return
        user = dict(row)
        token = make_token(user)
        audit(conn, user["email"], "login", "session", user["id"], "User logged in")
        conn.commit()
        self.send_json({"token": token, "user": public_user(user), "permissions": sorted(ROLE_PERMISSIONS.get(user["role"], []))})

    def change_password(self, conn):
        user = self.require_user(conn)
        if not user:
            return
        body = self.read_json()
        if not verify_password(body.get("oldPassword", ""), user["password_hash"]):
            self.send_json({"error": "Current password is incorrect"}, HTTPStatus.BAD_REQUEST)
            return
        new_password = body.get("newPassword", "")
        if len(new_password) < 8:
            self.send_json({"error": "New password must be at least 8 characters"}, HTTPStatus.BAD_REQUEST)
            return
        conn.execute("update users set password_hash = ? where id = ?", (make_password_hash(new_password), user["id"]))
        audit(conn, user["email"], "change-password", "user", user["id"], "Password changed")
        conn.commit()
        self.send_json({"ok": True})

    def list_table(self, conn, table, hide_password=False, query=None):
        rows = rows_to_dicts(conn.execute(f"select * from {table} order by id desc").fetchall())
        if query:
            rows = analytics.apply_filters(rows, query)
        if hide_password:
            for row in rows:
                row.pop("password_hash", None)
        self.send_json({"items": rows, "count": len(rows)})

    def create_user(self, conn, actor):
        body = self.read_json()
        required = ["name", "email", "role"]
        missing = [field for field in required if not body.get(field)]
        if missing:
            self.send_json({"error": "Missing required fields", "fields": missing}, HTTPStatus.BAD_REQUEST)
            return
        password = body.get("password") or "Welcome123"
        conn.execute(
            "insert into users (name, email, password_hash, role, department, status, created_at) values (?, ?, ?, ?, ?, ?, ?)",
            (body["name"], body["email"].lower(), make_password_hash(password), body["role"], body.get("department", "Design"), body.get("status", "Active"), now_iso()),
        )
        audit(conn, actor["email"], "create", "user", body["email"], f"Role {body['role']}")
        conn.commit()
        self.send_json({"ok": True})

    def create_record(self, conn, table, actor):
        body = self.read_json()
        allowed = {
            "programs": ["code", "name", "oem", "commodity", "department", "milestone", "start_date", "due_date", "award_hours", "utilized_hours", "billable_hours", "non_billable_hours", "plant_support_hours", "outsourced_hours", "weekly_hours", "leave_hours", "nva_hours", "status", "health", "owner", "completion"],
            "resources": ["name", "role", "shift", "competency", "kra", "contract_house", "rate", "license_status", "software_status", "hardware_asset", "seating", "availability", "utilization"],
            "timesheets": ["user_id", "designer", "work_date", "task_type", "program_code", "working_hours", "nva_activity", "nva_hours", "leave_type", "meeting_purpose", "training", "plant_support_hours", "status", "lead_approval", "head_review", "comments", "created_at"],
            "issues": ["title", "program_code", "owner", "priority", "status", "category", "due_date", "escalation", "review_hours", "schedule_date", "attachments", "comments", "created_at"],
            "knowledge_docs": ["title", "category", "oem", "program", "commodity", "department", "tags", "file_type", "url", "summary", "created_at", "status", "views"],
            "master_records": ["type", "code", "name", "owner", "status", "metadata"],
            "design_status": ["name", "cadence", "program_code", "commodity", "status", "owner", "progress", "updated_at"],
        }
        fields = allowed[table]
        values = {}
        for field in fields:
            if field in ("created_at", "updated_at"):
                values[field] = body.get(field) or now_iso()
            elif field in ("attachments", "metadata"):
                values[field] = json_dumps(body.get(field, [] if field == "attachments" else {}))
            elif field == "user_id":
                values[field] = body.get(field) or actor["id"]
            elif field == "designer" or field == "owner":
                values[field] = body.get(field) or actor["name"]
            elif field == "status":
                default_status = "Submitted" if table == "timesheets" else ("Pending Review" if table == "knowledge_docs" else "Open")
                values[field] = body.get(field) or default_status
            elif field in ("lead_approval", "head_review"):
                values[field] = body.get(field) or "Pending"
            elif field == "views":
                values[field] = int(body.get(field) or 0)
            else:
                values[field] = body.get(field, "")
        columns = ", ".join(fields)
        placeholders = ", ".join(["?"] * len(fields))
        conn.execute(f"insert into {table} ({columns}) values ({placeholders})", [values[field] for field in fields])
        audit(conn, actor["email"], "create", table, body.get("code") or body.get("task_id") or body.get("title", ""), "Record created")
        conn.commit()
        self.send_json({"ok": True})

    def delete_record(self, conn, table, record_id, actor):
        row = conn.execute(f"select rowid, * from {table} where id = ?", (record_id,)).fetchone()
        if not row:
            self.send_json({"error": "Record not found"}, HTTPStatus.NOT_FOUND)
            return
        label = row["code"] if "code" in row.keys() else (row["title"] if "title" in row.keys() else (row["name"] if "name" in row.keys() else str(record_id)))
        conn.execute(f"delete from {table} where id = ?", (record_id,))
        audit(conn, actor["email"], "delete", table, record_id, f"Deleted {label}")
        conn.commit()
        self.send_json({"ok": True})

    def approve_timesheet(self, conn, timesheet_id, actor):
        conn.execute(
            "update timesheets set lead_approval = 'Approved', status = 'Lead Approved', comments = coalesce(comments, '') || ? where id = ?",
            (f"\nLead approval by {actor['name']} at {now_iso()}", timesheet_id),
        )
        audit(conn, actor["email"], "approve", "timesheet", timesheet_id, "Lead approved timesheet")
        conn.commit()
        self.send_json({"ok": True})

    def review_timesheet(self, conn, timesheet_id, actor):
        conn.execute(
            "update timesheets set head_review = 'Approved', status = 'Head Reviewed', comments = coalesce(comments, '') || ? where id = ?",
            (f"\nHead review by {actor['name']} at {now_iso()}", timesheet_id),
        )
        audit(conn, actor["email"], "review", "timesheet", timesheet_id, "Head reviewed timesheet")
        conn.commit()
        self.send_json({"ok": True})

    def review_knowledge(self, conn, doc_id, actor):
        body = self.read_json()
        status = body.get("status")
        if status not in ("Approved", "Rejected", "Pending Review"):
            self.send_json({"error": "status must be Approved, Rejected, or Pending Review"}, HTTPStatus.BAD_REQUEST)
            return
        conn.execute("update knowledge_docs set status = ? where id = ?", (status, doc_id))
        audit(conn, actor["email"], "review", "knowledge_docs", doc_id, f"Set status to {status}")
        conn.commit()
        self.send_json({"ok": True})

    def comment_issue(self, conn, issue_id, actor):
        body = self.read_json()
        comment = body.get("comment", "").strip()
        if not comment:
            self.send_json({"error": "Comment is required"}, HTTPStatus.BAD_REQUEST)
            return
        conn.execute(
            "update issues set comments = coalesce(comments, '') || ? where id = ?",
            (f"\n{now_iso()} {actor['name']}: {comment}", issue_id),
        )
        audit(conn, actor["email"], "comment", "issue", issue_id, comment)
        conn.commit()
        self.send_json({"ok": True})

    def handle_reports(self, conn, parts, query):
        report_type = parts[2] if len(parts) > 2 else "program-health"
        fmt = query.get("format", ["json"])[0]
        if report_type in ("program-health", "programs"):
            rows = rows_to_dicts(conn.execute("select * from programs order by due_date").fetchall())
            title = "Program Health Report"
            summary = "FHMS award hours, utilization, NVA, delay, and health report."
        elif report_type in ("timesheets", "timesheet"):
            rows = rows_to_dicts(conn.execute("select * from timesheets order by work_date desc").fetchall())
            title = "Timesheet Report"
            summary = "Designer daily work, NVA, leave, meeting, training, and approval workflow report."
        elif report_type in ("resources", "resource"):
            rows = rows_to_dicts(conn.execute("select * from resources order by utilization desc").fetchall())
            title = "Resource Report"
            summary = "Headcount, shift, competency, contract house, license, hardware, seating, and availability report."
        elif report_type in ("issues", "delayed"):
            rows = rows_to_dicts(conn.execute("select * from issues where status != 'Closed' order by due_date").fetchall())
            title = "Open Issues and Delayed Task Report"
            summary = "Issue tracker, critical points, design review points, escalations, and delayed actions."
        elif report_type in ("design-status", "design_status"):
            rows = rows_to_dicts(conn.execute("select * from design_status order by name").fetchall())
            title = "Design Status Report"
            summary = "Weekly/monthly/quarterly/yearly design status and maturity report."
        elif report_type == "knowledge":
            rows = rows_to_dicts(conn.execute("select * from knowledge_docs order by created_at desc").fetchall())
            title = "Knowledge Bank Report"
            summary = "Knowledge document approval, category, and usage report."
        elif report_type == "licenses":
            rows = rows_to_dicts(conn.execute("select * from software_licenses order by name").fetchall())
            title = "Software License Report"
            summary = "License seat usage and expiry report."
        else:
            rows = rows_to_dicts(conn.execute("select * from programs order by due_date").fetchall())
            title = "DDMS Report"
            summary = "General enterprise report export."
        if query:
            rows = analytics.apply_filters(rows, query)
        if fmt == "csv":
            self.send_bytes(csv_bytes(rows), "text/csv; charset=utf-8", f"{report_type}.csv")
            return
        if fmt == "xlsx":
            self.send_bytes(
                xlsx_report_bytes(title, rows),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                f"{report_type}.xlsx",
            )
            return
        if fmt == "pdf":
            try:
                self.send_bytes(pdf_report_bytes(title, rows, summary), "application/pdf", f"{report_type}.pdf")
            except ImportError as exc:
                self.send_json({"error": "PDF generation dependency missing", "detail": str(exc)}, HTTPStatus.NOT_IMPLEMENTED)
            return
        self.send_json({"title": title, "summary": summary, "items": rows, "count": len(rows)})


def public_user(user):
    if not user:
        return None
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "department": user["department"],
        "status": user["status"],
    }


def main():
    init_database()
    print(f"DDMS listening on http://{HOST}:{PORT}")
    print("Demo logins: admin@iac.local/admin123, head@iac.local/head123, lead@iac.local/lead123, designer@iac.local/designer123")
    print(f"All other seeded designers share the password: {seed_data.DEMO_DESIGNER_PASSWORD}")
    server = ThreadingHTTPServer((HOST, PORT), DDMSHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping DDMS")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
