"""Customer-demo-ready seed data for DDMS.

Standalone module (no import from server.py, to avoid any import cycle):
duplicates the small set of password/JSON helpers it needs. Called once by
server.py's init_database() whenever the schema version changes or the
database is empty.

Uses a fixed random seed so repeated reseeds during development produce a
stable, spot-checkable dataset (see docs/issue_log.md ISS-002 / ISS-026).
Dates are deliberately spread across a trailing ~15 month window so daily,
weekly, monthly, quarterly, and yearly analytics all have real variation to
show, instead of everything clustering within days of "today" (ISS-002).
"""

import base64
import hashlib
import json
import secrets
from datetime import date, timedelta
from random import Random

SEED = 20260704
DEMO_DESIGNER_PASSWORD = "Designer@123"


def b64url_encode(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def make_password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120000)
    return f"{b64url_encode(salt)}${b64url_encode(digest)}"


def json_dumps(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=True)


def iso(d):
    return d.isoformat()


def iso_dt(d, hour=9, minute=0):
    return f"{d.isoformat()}T{hour:02d}:{minute:02d}:00Z"


# ---------------------------------------------------------------------------
# Reference spine — every table below is built from these shared lists so
# cross-table joins-by-text-key (there are no real foreign keys) line up.
# ---------------------------------------------------------------------------

OEMS = [
    ("OEM-01", "Global EV OEM", "EU"),
    ("OEM-02", "Premium Interior OEM", "NA"),
    ("OEM-03", "Nordic Mobility OEM", "EU"),
    ("OEM-04", "Pacific Motors OEM", "APAC"),
    ("OEM-05", "Atlas Auto OEM", "NA"),
]

COMMODITIES = [
    ("IP", "Instrument Panel & Cockpit Systems"),
    ("DT", "Door Trim Systems"),
    ("CS", "Console Systems"),
    ("EV", "EV Battery & Systems"),
    ("OH", "Overhead Systems"),
    ("SE", "Seating Systems"),
    ("LT", "Lighting Systems"),
    ("FT", "Flooring & Trim Systems"),
]

DESIGNER_NAMES = [
    "Asha Designer", "Ravi Kumar", "Meera Shah", "Vikram S",
    "Priya Nair", "Arjun Mehta", "Sanjay Verma", "Neha Kapoor",
    "Rohit Malhotra", "Kavya Iyer", "Aditya Rao", "Pooja Bhatt",
    "Karan Singh", "Divya Menon", "Siddharth Joshi", "Ananya Reddy",
    "Manish Tiwari", "Ritika Chawla", "Varun Kapoor", "Sneha Pillai",
    "Abhishek Nanda", "Tanvi Desai", "Nikhil Bansal", "Shreya Agarwal",
    "Rahul Chopra",
]

# code, name, oem, commodity, milestone, start_offset_days, due_offset_days,
# award_hours, utilized_hours, status, health, completion
PROGRAM_DEFS = [
    ("FHMS-2401", "EV Cockpit Launch", "Global EV OEM", "Instrument Panel & Cockpit Systems", "DFA/DFM Gate", -410, -18, 4200, 3780, "WIP", "Amber", 68),
    ("FHMS-2402", "Door Trim Refresh", "Premium Interior OEM", "Door Trim Systems", "Design Review", -450, -60, 2900, 3035, "Delayed", "Red", 74),
    ("FHMS-2403", "Console Lightweighting", "Global EV OEM", "Console Systems", "Prototype Release", -300, 42, 1800, 980, "On Track", "Green", 45),
    ("FHMS-2404", "Overhead Systems Cost Down", "Premium Interior OEM", "Overhead Systems", "Stack-up Analysis", -330, 10, 1600, 1325, "At Risk", "Amber", 61),
    ("FHMS-2405", "Battery Enclosure Program", "Nordic Mobility OEM", "EV Battery & Systems", "Concept Freeze", -270, 75, 3600, 1890, "WIP", "Amber", 38),
    ("FHMS-2406", "Premium Seating Rollout", "Pacific Motors OEM", "Seating Systems", "DFA/DFM Gate", -240, 95, 2400, 960, "On Track", "Green", 32),
    ("FHMS-2407", "Ambient Lighting Suite", "Atlas Auto OEM", "Lighting Systems", "Design Review", -180, 120, 1500, 420, "WIP", "Green", 24),
    ("FHMS-2408", "Flooring Acoustic Upgrade", "Global EV OEM", "Flooring & Trim Systems", "Prototype Release", -520, -120, 1400, 1512, "Closed", "Green", 100),
    ("FHMS-2409", "Console HMI Integration", "Nordic Mobility OEM", "Console Systems", "Prototype Release", -150, 150, 2000, 540, "On Track", "Green", 22),
    ("FHMS-2410", "Door Trim Cost Reduction Phase 2", "Pacific Motors OEM", "Door Trim Systems", "Stack-up Analysis", -90, 200, 1750, 210, "WIP", "Amber", 10),
]

OWNER_POOL = ["Program Lead", "Design Head", "Meera Shah", "Asha Designer", "Ravi Kumar"]

MILESTONE_NAMES = ["Concept Freeze", "DFA/DFM Gate", "Design Review", "Prototype Release", "PPAP / Launch Readiness"]

DESIGN_STATUS_NAMES = [
    "LOP Status", "Interface Sign-Off Matrix", "Lessons Learnt Status", "Design Review Status",
    "CAE Status", "DFA / DFM Status", "Drawing Status", "Stack-up Analysis",
    "DQ Check Status", "Grain Mapping Status", "Design Checklist Status", "TKO Status",
]
DESIGN_STATUS_STATES = ["Open", "WIP", "On Track", "At Risk", "Delayed", "Closed"]
CADENCES = ["Weekly", "Monthly", "Quarterly", "Yearly"]

ISSUE_TITLES = [
    "Tooling clearance mismatch", "Grain mapping delayed", "Packaging envelope update needed",
    "Interface sign-off pending", "Drawing release blocked", "CAE correlation gap",
    "DFM checklist non-compliance", "Stack-up tolerance exceeded", "Customer data mismatch",
    "Supplier drawing conflict", "Weight target exceeded", "Color match deviation",
    "Assembly clash detected", "Fastener spec pending", "Surface finish rework",
    "GD&T callout error", "CATIA model corruption", "PLM check-in failure",
    "BOM discrepancy", "Prototype build delay",
]
ISSUE_CATEGORIES = ["Single Issue", "Critical Point", "Design Review Point", "Design Review Schedule"]
ISSUE_PRIORITIES = ["Critical", "High", "Medium", "Low"]
ISSUE_STATUSES = ["Open", "WIP", "Closed", "Hold"]

KNOWLEDGE_TITLES = [
    ("IAC Design Guideline Pack", "Design Guidelines"), ("Door Trim Mistakes to Avoid", "Design Mistakes to Avoid"),
    ("CAD Standards and Layer Rules", "CAD Standards and Guidelines"), ("Manufacturing Process Videos", "Manufacturing Process Videos"),
    ("Console DFA Checklist", "Best Practices"), ("Cockpit Sign-Off Lessons Learnt", "Design Mistakes to Avoid"),
    ("Overhead Systems Standards Pack", "Standards and Regulations"), ("New Hire CATIA Training", "Internal Training Material"),
    ("EV Battery Enclosure Guidelines", "Design Guidelines"), ("Seating Frame Best Practices", "Best Practices"),
    ("Lighting Systems Drawing Standards", "CAD Standards and Guidelines"), ("Flooring Acoustic Lessons Learnt", "Design Mistakes to Avoid"),
    ("Grain Mapping Process Video", "Manufacturing Process Videos"), ("Injection Molding Overview", "Manufacturing Process Videos"),
    ("Stack-up Analysis Playbook", "Best Practices"), ("DQ Check Standard Operating Procedure", "Standards and Regulations"),
    ("PolyWorks Inspection Training", "Internal Training Material"), ("Door Trim Release Checklist", "Best Practices"),
    ("Interface Sign-Off Matrix Guide", "Design Guidelines"), ("Sustainability Materials Standards", "Standards and Regulations"),
    ("Console HMI Integration Notes", "Design Guidelines"), ("TKO Readiness Checklist", "Best Practices"),
    ("Customer Complaint Root Cause Log", "Design Mistakes to Avoid"), ("NX Modeling Standards", "CAD Standards and Guidelines"),
    ("New Designer Onboarding Videos", "Internal Training Material"), ("Weight Reduction Case Studies", "Best Practices"),
    ("Color and Grain Approval Process", "Standards and Regulations"), ("Assembly Clash Prevention Guide", "Design Mistakes to Avoid"),
    ("PPAP Readiness Training", "Internal Training Material"), ("Annual Design Review Retrospective", "Lessons Learnt"),
]

LICENSE_DEFS = [
    ("CATIA V5", "Dassault Systemes", 45, 44), ("3DEXPERIENCE", "Dassault Systemes", 30, 29),
    ("NX Unigraphics", "Siemens", 20, 14), ("Creo Parametric", "PTC", 15, 9),
    ("SolidWorks", "Dassault Systemes", 25, 21), ("AutoCAD", "Autodesk", 18, 10),
    ("Teamcenter", "Siemens", 22, 20), ("Windchill", "PTC", 12, 6),
    ("ENOVIA", "Dassault Systemes", 10, 8), ("Polyworks", "InnovMetric", 8, 8),
    ("ANSYS Mechanical", "Ansys", 10, 6), ("HyperMesh", "Altair", 8, 5),
    ("Adobe Acrobat Pro", "Adobe", 40, 22), ("Microsoft 365", "Microsoft", 60, 58),
    ("Minitab", "Minitab LLC", 6, 3), ("VRED", "Autodesk", 5, 5),
    ("Deltagen", "Dassault Systemes", 5, 2), ("GOM Inspect", "Zeiss", 6, 4),
    ("Keyshot", "Luxion", 6, 3), ("Bluebeam Revu", "Bluebeam", 20, 12),
]

HARDWARE_TYPES = ["Workstation", "Laptop", "Large Format Plotter", "VR Headset", "Graphics Tablet"]
VENDOR_DEFS = [
    ("Contract House Alpha", 8, "2026 Rate Card"), ("Contract House Beta", 5, "2026 Rate Card"),
    ("Precision Design Partners", 4, "2025 Rate Card"), ("Apex CAD Services", 3, "2026 Rate Card"),
]

LEGACY_KPI_DEFS = [
    ("plm_status", "PLM Status", "82%", "90%", "+4", "Amber"),
    ("automation_status", "Automation Status", "21 flows", "30", "+3", "Green"),
    ("digitisation_status", "Digitisation Status", "68%", "80%", "+7", "Amber"),
    ("patent_status", "Patent Status", "4 ideas", "6", "+1", "Green"),
    ("monthly_por_status", "Monthly POR Status", "91%", "95%", "-2", "Amber"),
    ("weekly_ops_status", "Weekly OPS Status", "94%", "95%", "+1", "Green"),
    ("ai_status", "AI Status", "12 use cases", "20", "+5", "Green"),
    ("wigs_4dx_status", "4DX WIGS Status", "73%", "85%", "+6", "Amber"),
    ("gptw_status", "GPTW Status", "86%", "90%", "+2", "Green"),
    ("weekly_leads_meeting", "Weekly Leads Meeting Status", "7/8 closed", "8/8", "+2", "Green"),
    ("po_status", "PO Status", "3 pending", "0", "-1", "Amber"),
    ("mrf_status", "MRF Status", "2 open", "0", "0", "Amber"),
    ("resignation_status", "Resignation Status", "1", "0", "-1", "Green"),
    ("hoshin_status", "Hoshin Status", "78%", "90%", "+4", "Amber"),
    ("nva_efficiency_status", "NVA / Efficiency Status", "Auto-computed", "-10%", "-3%", "Amber"),
    ("csi_status", "CSI Status", "4.4/5", "4.6", "+0.1", "Green"),
]

FORMULA_KPI_TARGETS = [
    ("knowledge_planned_docs", "Planned Knowledge Documents", "formula", "knowledge", 40, None, "count", None, "monthly"),
    ("design_maturity_target", "Design Maturity Target", "formula", "design-status", 75, None, "%", None, "monthly"),
    ("timesheet_compliance_target", "Timesheet Compliance Target", "formula", "timesheets", 90, None, "%", None, "weekly"),
    ("resource_utilization_target", "Resource Utilization Target", "formula", "resources", 85, None, "%", None, "monthly"),
]


def seed_all(conn, today=None):
    today = today or date.today()
    rng = Random(SEED)

    designer_password_hash = make_password_hash(DEMO_DESIGNER_PASSWORD)
    _seed_users(conn, today, designer_password_hash)
    _seed_masters(conn)
    programs = _seed_programs(conn, today, rng)
    milestones = _seed_milestones(conn, today, rng, programs)
    resources = _seed_resources(conn, rng)
    _seed_design_status(conn, today, rng, programs)
    _seed_timesheets(conn, today, rng)
    _seed_issues(conn, today, rng, programs)
    _seed_knowledge(conn, today, rng)
    _seed_licenses(conn, today, rng)
    _seed_hardware(conn, rng, programs)
    _seed_seating(conn, rng)
    _seed_vendors(conn)
    _seed_kpi_targets(conn)
    _seed_audit_logs(conn, today, rng)
    conn.commit()


def _seed_users(conn, today, designer_password_hash):
    core_users = [
        ("System Admin", "admin@iac.local", "admin123", "Admin", "Digital Transformation"),
        ("Design Head", "head@iac.local", "head123", "Head", "Design"),
        ("Program Lead", "lead@iac.local", "lead123", "Lead", "Design"),
        ("Asha Designer", "designer@iac.local", "designer123", "Designer", "Cockpit Systems"),
        ("HR Partner", "hr@iac.local", "hr123", "HR", "Human Resources"),
        ("Executive Viewer", "viewer@iac.local", "viewer123", "Viewer", "Leadership"),
    ]
    rows = [
        (name, email, make_password_hash(password), role, dept, "Active", iso_dt(today - timedelta(days=400)))
        for name, email, password, role, dept in core_users
    ]
    for name in DESIGNER_NAMES:
        if name == "Asha Designer":
            continue
        email = name.lower().replace(" ", ".") + "@iac.local"
        rows.append((name, email, designer_password_hash, "Designer", "Design", "Active", iso_dt(today - timedelta(days=380))))

    conn.executemany(
        "insert into users (name, email, password_hash, role, department, status, created_at) values (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )


def _seed_masters(conn):
    masters = [("department", "DES", "Design", "Design Head", "Active", {"location": "Gurugram"})]
    for code, name, region in OEMS:
        masters.append(("oem", code, name, "Program Lead", "Active", {"region": region}))
    for code, name in COMMODITIES:
        masters.append(("commodity", code, name, "Design Head", "Active", {}))
    for idx, (name, headcount, rate_card) in enumerate(VENDOR_DEFS, start=1):
        masters.append(("vendor", f"VND-CH-{idx:02d}", name, "HR Partner", "Active", {"rate_card": rate_card}))
    masters.append(("software", "CATIA", "CATIA V5 / 3DEXPERIENCE", "System Admin", "Active", {"licenses": 45}))
    masters.append(("hardware", "WS-HP-Z8", "HP Z8 Engineering Workstation", "System Admin", "Active", {"gpu": "RTX"}))
    masters.append(("seating", "FL-2B-014", "Floor 2 Bay 014", "HR Partner", "Active", {"zone": "Design Studio"}))
    conn.executemany(
        "insert into master_records (type, code, name, owner, status, metadata) values (?, ?, ?, ?, ?, ?)",
        [(t, c, n, o, s, json_dumps(m)) for t, c, n, o, s, m in masters],
    )


def _seed_programs(conn, today, rng):
    rows = []
    for idx, (code, name, oem, commodity, milestone, start_off, due_off, award, utilized, status, health, completion) in enumerate(PROGRAM_DEFS):
        start = today + timedelta(days=start_off)
        due = today + timedelta(days=due_off)
        billable = round(utilized * 0.82, 1)
        non_billable = round(utilized - billable, 1)
        plant_support = round(award * 0.035, 1)
        outsourced = round(award * 0.05, 1)
        weekly = round(utilized / 12, 1)
        leave = round(award * 0.02, 1)
        nva = round(utilized * 0.06, 1)
        owner = OWNER_POOL[idx % len(OWNER_POOL)]
        rows.append((
            code, name, oem, commodity, "Design", milestone, iso(start), iso(due),
            award, utilized, billable, non_billable, plant_support, outsourced, weekly, leave, nva,
            status, health, owner, completion,
        ))
    conn.executemany(
        """
        insert into programs
        (code, name, oem, commodity, department, milestone, start_date, due_date, award_hours, utilized_hours,
         billable_hours, non_billable_hours, plant_support_hours, outsourced_hours, weekly_hours, leave_hours,
         nva_hours, status, health, owner, completion)
        values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    return [row[0] for row in PROGRAM_DEFS]


def _seed_milestones(conn, today, rng, program_codes):
    rows = []
    for program_idx, code in enumerate(program_codes):
        start_off, due_off = PROGRAM_DEFS[program_idx][5], PROGRAM_DEFS[program_idx][6]
        span = max(due_off - start_off, 30)
        for seq, name in enumerate(MILESTONE_NAMES, start=1):
            planned = today + timedelta(days=start_off + round(span * seq / len(MILESTONE_NAMES)))
            fraction_complete = PROGRAM_DEFS[program_idx][11] / 100
            is_completed = seq <= round(fraction_complete * len(MILESTONE_NAMES))
            if is_completed:
                status = "Completed"
                actual = planned + timedelta(days=rng.randint(-5, 8))
            elif planned < today:
                status = "Delayed"
                actual = None
            elif seq == round(fraction_complete * len(MILESTONE_NAMES)) + 1:
                status = "WIP"
                actual = None
            else:
                status = "Pending"
                actual = None
            rows.append((code, name, iso(planned), iso(actual) if actual else None, status, seq))
    conn.executemany(
        "insert into program_milestones (program_code, name, planned_date, actual_date, status, sequence) values (?, ?, ?, ?, ?, ?)",
        rows,
    )
    return rows


def _seed_resources(conn, rng):
    competencies = [
        "CATIA V5, Cockpit, DFA", "Door Trim, Drawings, DFM", "FHMS, Resource Planning", "Console, Polyworks, Packaging",
        "NX, EV Systems, Battery Enclosure", "Seating Frame, DFA/DFM", "Lighting Systems, Optics", "Flooring, Acoustics",
        "GD&T, Stack-up Analysis", "CAE Correlation, Simulation",
    ]
    kras = [
        "FY26 Patent + Automation Goal", "Drawing release maturity", "Reduce NVA by 10 percent", "Checklist compliance",
        "Design review closure rate", "Knowledge bank contribution", "Zero critical issue backlog", "Timesheet compliance 95%+",
    ]
    shifts = ["General", "First", "Second"]
    rows = []
    for idx, name in enumerate(DESIGNER_NAMES):
        contract_house = VENDOR_DEFS[idx % 4][0] if idx % 3 == 0 else ""
        license_status = "Available" if idx % 5 else "Expiring 12 days"
        software_status = "Healthy" if idx % 7 else "Workstation refresh"
        availability = ["Available", "Allocated", "Allocated", "Allocated", "Unavailable"][idx % 5]
        utilization = min(98, 55 + (idx * 7) % 45)
        rows.append((
            name, "Senior Designer" if idx < 5 else "Designer", shifts[idx % 3], competencies[idx % len(competencies)],
            kras[idx % len(kras)], contract_house, 55 if contract_house else 0, license_status, software_status,
            f"HP-Z{6 + idx % 3}-{100 + idx:03d}", f"FL-{2 + idx % 2}{'ABC'[idx % 3]}-{idx:03d}", availability, utilization,
        ))
    conn.executemany(
        """
        insert into resources
        (name, role, shift, competency, kra, contract_house, rate, license_status, software_status, hardware_asset,
         seating, availability, utilization)
        values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    return DESIGNER_NAMES


def _seed_design_status(conn, today, rng, program_codes):
    rows = []
    for i in range(50):
        name = DESIGN_STATUS_NAMES[i % len(DESIGN_STATUS_NAMES)]
        cadence = CADENCES[i % len(CADENCES)]
        code = program_codes[i % len(program_codes)]
        commodity = PROGRAM_DEFS[i % len(PROGRAM_DEFS)][3]
        weights = [2, 3, 2, 2, 1, 3]  # Open, WIP, On Track, At Risk, Delayed, Closed
        status = rng.choices(DESIGN_STATUS_STATES, weights=weights, k=1)[0]
        progress = 100 if status == "Closed" else rng.randint(15, 95)
        owner = DESIGNER_NAMES[i % len(DESIGNER_NAMES)]
        updated = today - timedelta(days=rng.randint(0, 420))
        rows.append((name, cadence, code, commodity, status, owner, progress, iso_dt(updated)))
    conn.executemany(
        "insert into design_status (name, cadence, program_code, commodity, status, owner, progress, updated_at) values (?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )


TASK_TYPES = ["3D Design", "CAS Convergence", "2D Drawing", "Documentation", "Polyworks", "Packaging", "Lessons Learnt", "DFM"]
NVA_ACTIVITIES = ["Network downtime", "License unavailability", "Power cut off", "Server down", "HR activities", "FTP down", "Workstation unavailable"]
LEAVE_TYPES = ["Sick leave", "EL", "Half day", "Short leave", "Paternity", "Maternity", "Leave without pay"]
MEETING_PURPOSES = ["Customer meeting", "Internal meeting", "Team meeting"]
TRAININGS = ["Internal training", "HR training"]


def _seed_timesheets(conn, today, rng, program_codes=None):
    program_codes = [p[0] for p in PROGRAM_DEFS]
    rows = []

    def append_row(designer, work_date, task_type, hours, nva_activity="", nva_hours=0.0,
                    leave_type="", meeting_purpose="", training="", plant_support_hours=0.0):
        rows.append((
            designer, iso(work_date), task_type, rng.choice(program_codes), hours,
            nva_activity, nva_hours, leave_type, meeting_purpose, training, plant_support_hours,
        ))

    def make_design_day(designer, work_date):
        hours = round(rng.uniform(6.5, 8.5), 2)
        nva = round(hours * rng.uniform(0, 0.18), 2) if rng.random() < 0.5 else 0.0
        append_row(designer, work_date, rng.choice(TASK_TYPES), hours,
                   nva_activity=rng.choice(NVA_ACTIVITIES) if nva else "", nva_hours=nva)
        # A realistic day often has a short second entry alongside the main
        # design task -- without this every day was a single flat 8h block.
        extra_roll = rng.random()
        if extra_roll < 0.22:
            append_row(designer, work_date, "Meeting", round(rng.uniform(0.5, 2), 2), meeting_purpose=rng.choice(MEETING_PURPOSES))
        elif extra_roll < 0.30:
            append_row(designer, work_date, "Training", round(rng.uniform(0.5, 2), 2), training=rng.choice(TRAININGS))
        elif extra_roll < 0.35:
            plant_hours = round(rng.uniform(0.5, 2), 2)
            append_row(designer, work_date, "Plant Support", plant_hours, plant_support_hours=plant_hours)

    def make_leave_day(designer, work_date):
        hours = round(rng.uniform(4, 8), 2)
        append_row(designer, work_date, "Leave", hours, leave_type=rng.choice(LEAVE_TYPES))

    # Dense, realistic per-designer-per-business-day coverage over the last
    # ~4 months so daily/weekly/monthly views look like an operating team,
    # not a handful of scattered rows (see docs/graph_issue_log.md -- sparse
    # coverage was the root cause of several charts looking broken/empty:
    # Daily Submitted vs Expected, Monthly Planned vs Actual, Compliance
    # Trend). ~92% of designer-days get a real entry; the rest are a mix of
    # leave and genuine non-compliance gaps, so the story stays realistic
    # rather than a suspicious 100% fill rate.
    dense_business_days = [today - timedelta(days=d) for d in range(120) if (today - timedelta(days=d)).weekday() < 5]
    for designer in DESIGNER_NAMES:
        for work_date in dense_business_days:
            day_roll = rng.random()
            if day_roll < 0.06:
                continue
            elif day_roll < 0.12:
                make_leave_day(designer, work_date)
            else:
                make_design_day(designer, work_date)

    # Deliberately thin out one specific recent week so the compliance-drop
    # insight (analytics.generate_insights) always has something real to
    # point at in a demo, per the "some weeks miss target" requirement.
    dip_week_start = today - timedelta(days=today.weekday() + 21)
    dip_week_days = {(dip_week_start + timedelta(days=i)).isoformat() for i in range(5)}
    rows = [row for row in rows if not (row[1] in dip_week_days and rng.random() < 0.5)]

    # Historical tail beyond the dense window: sparser sampling, enough
    # variety for the yearly/quarterly trend without ballooning row count
    # for data nobody drills into day-by-day.
    historic_days = [today - timedelta(days=d) for d in range(121, 460) if (today - timedelta(days=d)).weekday() < 5]
    for _ in range(260):
        designer = rng.choice(DESIGNER_NAMES)
        work_date = rng.choice(historic_days)
        if rng.random() < 0.15:
            make_leave_day(designer, work_date)
        else:
            make_design_day(designer, work_date)

    final_rows = []
    for designer, work_date, task_type, program_code, hours, nva_activity, nva_hours, leave_type, meeting_purpose, training, plant_support in rows:
        status_roll = rng.random()
        if status_roll < 0.55:
            status, lead_approval, head_review = "Head Reviewed", "Approved", "Approved"
        elif status_roll < 0.8:
            status, lead_approval, head_review = "Lead Approved", "Approved", "Pending"
        elif status_roll < 0.92:
            status, lead_approval, head_review = "Submitted", "Pending", "Pending"
        else:
            status, lead_approval, head_review = "Submitted", "Rejected", "Pending"
        final_rows.append((
            1, designer, work_date, task_type, program_code, hours, nva_activity, nva_hours, leave_type,
            meeting_purpose, training, plant_support, status, lead_approval, head_review,
            "Seeded demo entry", iso_dt(date.fromisoformat(work_date)),
        ))

    conn.executemany(
        """
        insert into timesheets
        (user_id, designer, work_date, task_type, program_code, working_hours, nva_activity, nva_hours, leave_type,
         meeting_purpose, training, plant_support_hours, status, lead_approval, head_review, comments, created_at)
        values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        final_rows,
    )


def _seed_issues(conn, today, rng, program_codes=None):
    program_codes = [p[0] for p in PROGRAM_DEFS]
    rows = []
    for i in range(37):
        title = f"{rng.choice(ISSUE_TITLES)} - {program_codes[i % len(program_codes)]}"
        priority = rng.choices(ISSUE_PRIORITIES, weights=[2, 3, 4, 2], k=1)[0]
        status = rng.choices(ISSUE_STATUSES, weights=[3, 3, 3, 1], k=1)[0]
        created = today - timedelta(days=rng.randint(1, 420))
        due = created + timedelta(days=rng.randint(5, 30))
        escalation = rng.choice(["None", "None", "Lead", "Head", "Admin"])
        rows.append((
            title, program_codes[i % len(program_codes)], DESIGNER_NAMES[i % len(DESIGNER_NAMES)], priority, status,
            rng.choice(ISSUE_CATEGORIES), iso(due), escalation, round(rng.uniform(0.5, 8), 1), iso(due - timedelta(days=2)),
            json_dumps([]), "Seeded demo issue", iso_dt(created),
        ))

    # Deliberate escalation-demo rows (see docs/issue_log.md ISS-008): kept
    # open and aged past each threshold so the auto-escalation rules always
    # have something real to demonstrate, regardless of when the app is run.
    demo_rows = [
        ("IP tooling clearance mismatch requires escalation", "FHMS-2401", "Asha Designer", "Critical", "Open", "Critical Point", iso(today + timedelta(days=1)), "Lead", 6.5, iso(today - timedelta(days=1)), "[]", "Open past the 2-day critical escalation threshold", iso_dt(today - timedelta(days=4))),
        ("Door trim grain mapping review overdue", "FHMS-2402", "Ravi Kumar", "High", "WIP", "Design Review Point", iso(today + timedelta(days=2)), "Head", 4.0, iso(today - timedelta(days=1)), "[]", "Open past the 5-day high-priority warning threshold", iso_dt(today - timedelta(days=7))),
        ("Console packaging envelope past due date", "FHMS-2403", "Vikram S", "Medium", "Open", "Issue", iso(today - timedelta(days=3)), "None", 2.0, iso(today - timedelta(days=5)), "[]", "Due date has passed, should show as Delayed", iso_dt(today - timedelta(days=10))),
    ]
    rows.extend(demo_rows)

    conn.executemany(
        """
        insert into issues
        (title, program_code, owner, priority, status, category, due_date, escalation, review_hours, schedule_date,
         attachments, comments, created_at)
        values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def _seed_knowledge(conn, today, rng):
    rows = []
    for i, (title, category) in enumerate(KNOWLEDGE_TITLES):
        status = rng.choices(["Approved", "Pending Review", "Rejected"], weights=[6, 3, 1], k=1)[0]
        views = rng.randint(5, 480) if status == "Approved" else rng.randint(0, 40)
        created = today - timedelta(days=rng.randint(1, 400))
        oem = OEMS[i % len(OEMS)][1]
        commodity = COMMODITIES[i % len(COMMODITIES)][1]
        file_type = rng.choice(["PDF", "PPT", "Excel", "Word", "Image", "Video"])
        rows.append((
            title, category, oem, PROGRAM_DEFS[i % len(PROGRAM_DEFS)][0], commodity, "Design",
            f"{category.lower().replace(' ', '-')}, {commodity.lower().split()[0]}", file_type, "#",
            f"{category} reference material for {commodity}.", iso_dt(created), status, views,
        ))
    conn.executemany(
        """
        insert into knowledge_docs
        (title, category, oem, program, commodity, department, tags, file_type, url, summary, created_at, status, views)
        values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def _seed_licenses(conn, today, rng):
    rows = []
    for i, (name, vendor, total, used) in enumerate(LICENSE_DEFS):
        if i < 3:
            expiry = today + timedelta(days=rng.randint(5, 28))
            status = "Expiring Soon"
        elif i == 3:
            expiry = today - timedelta(days=rng.randint(1, 10))
            status = "Expired"
        else:
            expiry = today + timedelta(days=rng.randint(60, 400))
            status = "Active"
        rows.append((name, vendor, total, used, iso(expiry), status))
    conn.executemany(
        "insert into software_licenses (name, vendor, total_seats, used_seats, expiry_date, status) values (?, ?, ?, ?, ?, ?)",
        rows,
    )


def _seed_hardware(conn, rng, program_codes=None):
    program_codes = [p[0] for p in PROGRAM_DEFS]
    rows = []
    for i in range(30):
        status = rng.choices(["Allocated", "Available", "In Repair"], weights=[6, 3, 1], k=1)[0]
        assigned_to = DESIGNER_NAMES[i % len(DESIGNER_NAMES)] if status == "Allocated" else ""
        rows.append((
            f"AST-{1000 + i}", rng.choice(HARDWARE_TYPES), status, assigned_to,
            program_codes[i % len(program_codes)] if status == "Allocated" else "",
        ))
    conn.executemany(
        "insert into hardware_assets (asset_tag, type, status, assigned_to, program_code) values (?, ?, ?, ?, ?)",
        rows,
    )


def _seed_seating(conn, rng):
    zones = ["Floor 2 Bay A", "Floor 2 Bay B", "Floor 2 Bay C", "Floor 3 Bay A", "Floor 3 Bay B"]
    rows = []
    for i in range(40):
        zone = zones[i % len(zones)]
        occupied = i < 34
        occupant = DESIGNER_NAMES[i % len(DESIGNER_NAMES)] if occupied else ""
        rows.append((f"{zone.replace(' ', '-')[:12]}-{i:03d}", zone, "Occupied" if occupied else "Vacant", occupant))
    conn.executemany(
        "insert into seating_allocations (seat_code, zone, status, occupant) values (?, ?, ?, ?)",
        rows,
    )


def _seed_vendors(conn):
    rows = [(name, headcount, rate_card, "Active") for name, headcount, rate_card in VENDOR_DEFS]
    conn.executemany(
        "insert into contract_house_vendors (name, headcount, rate_card, status) values (?, ?, ?, ?)",
        rows,
    )


def _seed_kpi_targets(conn):
    rows = []
    for key, label, value, target, trend, status in LEGACY_KPI_DEFS:
        rows.append((key, label, "legacy", "dashboard", None, value, "", trend, "monthly", status))
    for key, label, category, dashboard, target, manual_value, unit, trend, period in FORMULA_KPI_TARGETS:
        rows.append((key, label, category, dashboard, target, manual_value, unit, trend, period, "Blue"))
    conn.executemany(
        """
        insert into kpi_targets (metric_key, label, category, dashboard, target_value, manual_current_value, unit, trend_direction, period, status)
        values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def _seed_audit_logs(conn, today, rng):
    rows = [("System", "seed", "database", "initial", "Seeded DDMS reference data", iso_dt(today))]
    actors = ["admin@iac.local", "head@iac.local", "lead@iac.local", "designer@iac.local", "hr@iac.local"]
    for _ in range(150):
        day = today - timedelta(days=rng.randint(0, 60))
        rows.append((rng.choice(actors), "login", "session", "", "User logged in", iso_dt(day, hour=rng.randint(8, 18))))
    for _ in range(12):
        day = today - timedelta(days=rng.randint(0, 60))
        rows.append((rng.choice(actors), "login_failed", "session", "", "Invalid password attempt", iso_dt(day, hour=rng.randint(8, 18))))
    for entity, action in [("program", "create"), ("issue", "create"), ("timesheet", "approve"), ("timesheet", "review"), ("issue", "comment"), ("knowledge_docs", "create")]:
        for _ in range(10):
            day = today - timedelta(days=rng.randint(0, 300))
            rows.append((rng.choice(actors), action, entity, str(rng.randint(1, 40)), f"Seeded {action} on {entity}", iso_dt(day, hour=rng.randint(8, 18))))
    conn.executemany(
        "insert into audit_logs (actor, action, entity, entity_id, detail, created_at) values (?, ?, ?, ?, ?, ?)",
        rows,
    )
