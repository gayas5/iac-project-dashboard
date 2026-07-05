import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
PORT = "8899"
BASE = f"http://127.0.0.1:{PORT}"
PYTHON = sys.executable


def request(path, method="GET", token=None, payload=None, accept="application/json"):
    data = None
    headers = {"Accept": accept}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=8) as response:
            content = response.read()
            ctype = response.headers.get("content-type", "")
            status = response.status
    except HTTPError as exc:
        content = exc.read()
        ctype = exc.headers.get("content-type", "")
        status = exc.code
    if "application/json" in ctype:
        return status, json.loads(content.decode("utf-8"))
    return status, content


def wait_for_server(proc):
    last = None
    for _ in range(80):
        if proc.poll() is not None:
            raise RuntimeError(f"server exited early with code {proc.returncode}")
        try:
            status, _ = request("/api/bootstrap")
            if status == 200:
                return
        except Exception as exc:
            last = exc
        time.sleep(0.15)
    raise RuntimeError(f"server did not start: {last}")


def main():
    env = os.environ.copy()
    env["DDMS_PORT"] = PORT
    env["DDMS_SECRET"] = "smoke-test-secret"
    # Isolated per-run data directory: keeps this test hermetic (deterministic
    # seed volumes, no interference with -- or lock conflicts against -- a
    # developer's already-running production server on the default data dir).
    env["DDMS_DATA_DIR"] = tempfile.mkdtemp(prefix="ddms-smoke-")

    proc = subprocess.Popen([PYTHON, str(ROOT / "server.py")], cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        wait_for_server(proc)

        status, login = request("/api/auth/login", "POST", payload={"email": "admin@iac.local", "password": "admin123"})
        assert status == 200, f"admin login failed: {login}"
        token = login["token"]

        status, dashboard = request("/api/dashboard", token=token)
        assert status == 200
        assert len(dashboard["kpis"]) == 16, "legacy dashboard should include 16 KPI cards"
        assert len(dashboard["formulaKpis"]) == 13, "executive dashboard should include 13 formula-driven KPI cards"
        assert isinstance(dashboard["insights"], list)

        status, programs = request("/api/programs", token=token)
        assert programs["count"] >= 10, "seeded FHMS programs should be >= 10"
        status, resources = request("/api/resources", token=token)
        assert resources["count"] >= 25, "seeded resources (designers) should be >= 25"
        status, timesheets = request("/api/timesheets", token=token)
        assert timesheets["count"] >= 100, "seeded timesheets should be >= 100"
        status, issues = request("/api/issues", token=token)
        assert issues["count"] >= 40, "seeded issues should be >= 40"
        status, knowledge = request("/api/knowledge", token=token)
        assert knowledge["count"] >= 30, "seeded knowledge docs should be >= 30"

        for module in ["programs", "timesheets", "resources", "design-status", "issues", "knowledge"]:
            status, payload = request(f"/api/{module}/analytics", token=token)
            assert status == 200, f"{module} analytics failed: {payload}"
            assert payload["kpis"], f"{module} analytics returned no KPIs"
        status, admin_analytics = request("/api/admin/analytics", token=token)
        assert status == 200 and admin_analytics["kpis"], "admin analytics failed"

        # Escalation demo rows must always resolve deterministically.
        status, issues_analytics = request("/api/issues/analytics", token=token)
        states = {i["title"]: i["escalationState"] for i in issues_analytics["issues"]}
        escalated = [t for t in states if "requires escalation" in t]
        warning = [t for t in states if "review overdue" in t]
        delayed = [t for t in states if "past due date" in t]
        assert escalated and states[escalated[0]] == "Escalated"
        assert warning and states[warning[0]] == "Warning"
        assert delayed and states[delayed[0]] == "Delayed"

        # Filters narrow results without erroring on an empty match.
        status, filtered = request("/api/programs/analytics?oem=Global+EV+OEM", token=token)
        assert status == 200 and len(filtered["programs"]) < programs["count"]
        status, empty = request("/api/programs/analytics?oem=Nonexistent+OEM", token=token)
        assert status == 200 and empty["kpis"][0]["value"] == 0, "unmatched filter should return clean zeros, not an error"

        # CSV and XLSX must always work (no external dependency).
        status, csv_bytes = request("/api/reports/program-health?format=csv", token=token, accept="text/csv")
        assert status == 200 and b"code" in csv_bytes.lower()
        status, xlsx_bytes = request("/api/reports/timesheets?format=xlsx", token=token, accept="application/octet-stream")
        assert status == 200 and xlsx_bytes[:4] == b"PK\x03\x04", "XLSX export did not return a valid zip/xlsx"
        with zipfile.ZipFile(BytesIO(xlsx_bytes)) as archive:
            assert "xl/worksheets/sheet1.xml" in archive.namelist()

        # PDF is optional (reportlab may not be installed) -- accept either a
        # real PDF or the documented graceful 501, never a crash.
        status, pdf_bytes = request("/api/reports/program-health?format=pdf", token=token, accept="application/pdf")
        assert status in (200, 501)
        if status == 200:
            assert pdf_bytes[:4] == b"%PDF"

        # Admin-only delete: non-admin gets 403, admin gets 200.
        status, designer_login = request("/api/auth/login", "POST", payload={"email": "designer@iac.local", "password": "designer123"})
        designer_token = designer_login["token"]
        target_issue_id = issues_analytics["issues"][-1]["id"]
        status, forbidden = request(f"/api/issues/{target_issue_id}/delete", "POST", token=designer_token, payload={})
        assert status == 403, "non-admin delete should be forbidden"
        status, allowed = request(f"/api/issues/{target_issue_id}/delete", "POST", token=token, payload={})
        assert status == 200, f"admin delete should succeed: {allowed}"

        # Failed login is audited.
        status, _ = request("/api/auth/login", "POST", payload={"email": "admin@iac.local", "password": "wrong-password"})
        assert status == 401
        status, admin_analytics_after = request("/api/admin/analytics", token=token)
        failed_kpi = next(k for k in admin_analytics_after["kpis"] if k["key"] == "failed_login_count")
        assert failed_kpi["value"] >= 1

        # design-status create + delete round trip (previously had no create form/route).
        status, created = request(
            "/api/design-status", "POST", token=token,
            payload={"name": "Smoke Test Status", "cadence": "Weekly", "program_code": "FHMS-2401", "commodity": "Console Systems", "status": "Open", "owner": "Smoke Test", "progress": 5},
        )
        assert status == 200
        status, design_status_items = request("/api/design-status", token=token)
        new_id = design_status_items["items"][0]["id"]
        status, _ = request(f"/api/design-status/{new_id}/delete", "POST", token=token, payload={})
        assert status == 200

        # Knowledge review workflow.
        status, docs = request("/api/knowledge", token=token)
        doc_id = docs["items"][0]["id"]
        status, _ = request(f"/api/knowledge/{doc_id}/review", "POST", token=token, payload={"status": "Approved"})
        assert status == 200

        print("smoke ok")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
