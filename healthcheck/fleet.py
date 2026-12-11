"""Fleet dashboard: combine many JSON reports into one fleet.html.

Run the tool on each PC (for example from a scheduled task or Intune), save the
JSON files to one shared folder, then point this at the folder.
"""

import json
from collections import Counter
from pathlib import Path

from healthcheck.report import render_template


def load_latest_reports(folder: Path) -> list[dict]:
    """Read every .json file and keep only the newest report for each computer."""
    latest: dict[str, dict] = {}
    for path in sorted(Path(folder).glob("*.json")):
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            name = report["computer_name"]
        except (json.JSONDecodeError, KeyError, OSError):
            continue  # skip files that aren't health reports
        # ISO timestamps sort correctly as text, so a simple comparison works
        if name not in latest or report["timestamp"] > latest[name]["timestamp"]:
            latest[name] = report
    return list(latest.values())


def summarise(reports: list[dict]) -> dict:
    """Numbers for the dashboard: PC count, average score, worst PCs, most common problems."""
    scored = [r["score"] for r in reports if r.get("score") is not None]
    fail_counts = Counter()
    warn_counts = Counter()
    for report in reports:
        for result in report["results"]:
            if result["status"] == "FAIL":
                fail_counts[result["name"]] += 1
            elif result["status"] == "WARN":
                warn_counts[result["name"]] += 1

    problems = [
        {"check": name, "fail": fail_counts[name], "warn": warn_counts[name]}
        for name in set(fail_counts) | set(warn_counts)
    ]
    problems.sort(key=lambda p: (p["fail"], p["warn"]), reverse=True)

    return {
        "pc_count": len(reports),
        "average_score": round(sum(scored) / len(scored)) if scored else None,
        # worst first; PCs with no score go last
        "pcs": sorted(reports, key=lambda r: r["score"] if r.get("score") is not None else 101),
        "problems": problems,
    }


def build_fleet_dashboard(folder: Path, output: Path) -> Path | None:
    """Create fleet.html. Returns its path, or None if no reports were found."""
    reports = load_latest_reports(folder)
    if not reports:
        return None
    output = Path(output)
    output.write_text(render_template("fleet.html", fleet=summarise(reports)), encoding="utf-8")
    return output
