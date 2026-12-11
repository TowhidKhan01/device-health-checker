"""Reports, the fleet dashboard, safe fixes and the command line."""

import json

from rich.console import Console

from healthcheck import fixes
from healthcheck.cli import main
from healthcheck.fleet import load_latest_reports, summarise
from healthcheck.models import CheckResult, Status
from healthcheck.report import build_report, print_terminal, save_html, save_json

RESULTS = [
    CheckResult("Free disk space", "Storage", Status.WARN, "10% free", "Getting full.", fix="Run Disk Cleanup."),
    CheckResult("Firewall", "Security", Status.FAIL, "OFF for: Public", "Firewall off.", fix="Turn it on.", weight=2),
    CheckResult("Latency", "Network", Status.PASS, "20 ms", "Fast."),
]


# ---------------------------------------------------------------- reports
def test_report_contents():
    report = build_report(RESULTS)
    assert report["score"] == 38          # (50 + 0 + 100) / (100 x 4) x 100 = 37.5 -> 38
    assert report["rating"] == "Action required"
    assert report["top_fixes"][0]["name"] == "Firewall"   # FAIL comes first
    json.dumps(report)                     # must be valid JSON


def test_terminal_output_shows_score_and_fixes():
    console = Console(record=True, width=120)
    print_terminal(build_report(RESULTS), console)
    text = console.export_text()
    assert "38/100" in text and "Top fixes" in text and "Turn it on." in text


def test_html_and_json_files_are_saved(tmp_path):
    report = build_report(RESULTS)
    html = save_html(report, tmp_path)
    saved = save_json(report, tmp_path)
    assert "Firewall" in html.read_text(encoding="utf-8")
    assert json.loads(saved.read_text(encoding="utf-8"))["score"] == 38
    assert saved.name.startswith(report["computer_name"])


# ---------------------------------------------------------------- fleet
def write_report(folder, name, timestamp, score, failing=()):
    data = {"computer_name": name, "timestamp": timestamp, "score": score, "rating": "x",
            "results": [{"name": check, "status": "FAIL"} for check in failing]}
    (folder / f"{name}_{timestamp[:10]}.json").write_text(json.dumps(data))


def test_fleet_keeps_latest_report_per_pc(tmp_path):
    write_report(tmp_path, "PC1", "2026-12-01T09:00:00", 40)
    write_report(tmp_path, "PC1", "2026-12-10T09:00:00", 90)
    write_report(tmp_path, "PC2", "2026-12-10T09:00:00", 70)
    (tmp_path / "notes.json").write_text("not a report")   # ignored, not a crash

    reports = load_latest_reports(tmp_path)
    assert {r["computer_name"]: r["score"] for r in reports} == {"PC1": 90, "PC2": 70}


def test_fleet_summary(tmp_path):
    write_report(tmp_path, "PC1", "2026-12-10T09:00:00", 90)
    write_report(tmp_path, "PC2", "2026-12-10T09:00:00", 30, failing=["Firewall"])
    write_report(tmp_path, "PC3", "2026-12-10T09:00:00", 60, failing=["Firewall", "Windows updates"])

    summary = summarise(load_latest_reports(tmp_path))
    assert summary["pc_count"] == 3
    assert summary["average_score"] == 60
    assert summary["pcs"][0]["computer_name"] == "PC2"          # worst first
    assert summary["problems"][0] == {"check": "Firewall", "fail": 2, "warn": 0}


# ---------------------------------------------------------------- fixes
def test_fixes_do_nothing_when_user_says_no(monkeypatch):
    monkeypatch.setattr(fixes, "is_windows", lambda: True)
    called = []
    monkeypatch.setattr(fixes, "SAFE_FIXES", [("clear temp", lambda: called.append(1), False)])
    log = fixes.run_fixes(answer=lambda prompt: "n", print_line=lambda text: None)
    assert called == []
    assert log == [{"action": "clear temp", "result": "skipped by user"}]


def test_clear_temp_folder_removes_files(tmp_path):
    (tmp_path / "old.tmp").write_text("x" * 100)
    (tmp_path / "cache").mkdir()
    (tmp_path / "cache" / "a.bin").write_text("y")
    message = fixes.clear_temp_folder(tmp_path)
    assert list(tmp_path.iterdir()) == []
    assert "removed 2 items" in message


# ---------------------------------------------------------------- command line
def test_cli_fleet_with_no_reports_returns_error(tmp_path):
    assert main(["fleet", str(tmp_path)]) == 1


def test_cli_fleet_creates_dashboard(tmp_path):
    write_report(tmp_path, "PC1", "2026-12-10T09:00:00", 90)
    output = tmp_path / "fleet.html"
    assert main(["fleet", str(tmp_path), "--output", str(output)]) == 0
    assert "PC1" in output.read_text(encoding="utf-8")
