"""Make 8 fake PC reports so you can try the fleet dashboard without 8 real PCs.

    python tools/make_sample_reports.py
    python -m healthcheck fleet sample_reports/
"""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Let this script import the healthcheck package from the folder above
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from healthcheck.models import CheckResult, Status  # noqa: E402
from healthcheck.report import build_report  # noqa: E402

OUTPUT = Path(__file__).resolve().parent.parent / "sample_reports"

# (check name, category, weight, value when OK, fix)
CHECKS = [
    ("Free disk space", "Storage", 1, "42% free (100 GB of 237 GB on C:\\)", "Run Disk Cleanup, clear temp files and move large files to OneDrive."),
    ("Memory use", "Performance", 1, "55% used (8.8 GB of 16.0 GB)", "Close programs that aren't needed."),
    ("CPU load", "Performance", 1, "12% used", "Check the busiest program is expected."),
    ("Days since restart", "Performance", 1, "1.5 days", "Restart the PC to finish updates and free up memory."),
    ("Antivirus (Defender)", "Security", 2, "Real-time protection on; definitions 0 days old", "Turn on real-time protection / update definitions."),
    ("Firewall", "Security", 2, "On for all profiles", "Turn the firewall back on for that profile."),
    ("Windows updates", "Security", 2, "Last update installed 5 days ago", "Run Windows Update, install everything and restart."),
    ("Disk encryption (BitLocker)", "Security", 2, "Protection On", "Escalate to IT security."),
    ("Windows version", "Security", 2, "Windows 11 Pro (build 26100)", "Plan an upgrade to Windows 11."),
    ("Internet & DNS", "Network", 1, "Connected, DNS working", "Check the cable or Wi-Fi; run ipconfig /flushdns."),
    ("Latency", "Network", 1, "18 ms", "Move closer to the Wi-Fi or use a cable."),
    ("Battery health", "Hardware", 1, "88% of original capacity", "Raise a battery replacement request."),
]

# Each fake PC: name, how many days ago it reported, and its problems {check: (status, value found)}
PCS = [
    ("HOB-LT-001", 0, {}),
    ("HOB-LT-002", 1, {"Days since restart": ("WARN", "9.2 days")}),
    ("HOB-LT-003", 0, {"Firewall": ("FAIL", "OFF for: Public"), "Windows updates": ("FAIL", "Last update installed 74 days ago"),
                       "Free disk space": ("FAIL", "3% free (7 GB of 237 GB on C:\\)"),
                       "Antivirus (Defender)": ("FAIL", "Real-time protection OFF; definitions 21 days old")}),
    ("HOB-DT-004", 2, {"Windows version": ("FAIL", "Windows 10 Pro (build 19045)"), "Battery health": ("SKIP", "n/a")}),
    ("LST-LT-005", 0, {"Battery health": ("FAIL", "41% of original capacity"), "Memory use": ("WARN", "86% used (6.9 GB of 8.0 GB)")}),
    ("LST-LT-006", 1, {"Antivirus (Defender)": ("WARN", "Real-time protection on; definitions 6 days old"),
                       "Latency": ("WARN", "160 ms")}),
    ("BUR-DT-007", 0, {"Firewall": ("FAIL", "OFF for: Domain, Private"), "Battery health": ("SKIP", "n/a"),
                       "Disk encryption (BitLocker)": ("FAIL", "Protection Off")}),
    ("DEV-LT-008", 3, {"Windows updates": ("WARN", "Last update installed 38 days ago"),
                       "Free disk space": ("WARN", "11% free (26 GB of 237 GB on C:\\)")}),
]


def make_results(problems: dict) -> list[CheckResult]:
    results = []
    for name, category, weight, ok_value, fix in CHECKS:
        status, value = problems.get(name, ("PASS", ok_value))
        message = "Looks fine." if status == "PASS" else ("Not applicable." if status == "SKIP" else "Needs attention.")
        results.append(CheckResult(name, category, Status(status), value, message,
                                   fix=fix if status in ("WARN", "FAIL") else "", weight=weight))
    return results


def main():
    OUTPUT.mkdir(exist_ok=True)
    for name, days_ago, problems in PCS:
        report = build_report(make_results(problems))
        report["computer_name"] = name
        report["user"] = "sample.user"
        report["os"] = "Windows (sample data)"
        report["timestamp"] = (datetime.now() - timedelta(days=days_ago)).isoformat(timespec="seconds")
        (OUTPUT / f"{name}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Created {len(PCS)} sample reports in {OUTPUT}")


if __name__ == "__main__":
    main()
