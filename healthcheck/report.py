"""The three outputs: coloured terminal summary, HTML report and JSON file."""

import getpass
import json
import platform
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from rich.console import Console
from rich.table import Table

from healthcheck import __version__
from healthcheck.models import CheckResult, Status
from healthcheck.runner import calculate_score, rating_for, top_fixes

TEMPLATES = Path(__file__).resolve().parent / "templates"
STATUS_COLOURS = {"PASS": "green", "WARN": "yellow", "FAIL": "red", "SKIP": "bright_black", "ERROR": "magenta"}
RATING_COLOURS = {"Healthy": "green", "Needs attention": "yellow", "Action required": "red", "No data": "white"}


def build_report(results: list[CheckResult], fixes_log: list[dict] | None = None) -> dict:
    """Put everything about this run into one dictionary.

    The terminal, HTML and JSON outputs all read from this, so they always agree.
    """
    score = calculate_score(results)
    return {
        "computer_name": platform.node() or "unknown",
        "user": getpass.getuser(),
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "tool_version": __version__,
        "score": score,
        "rating": rating_for(score),
        "results": [{**asdict(r), "status": r.status.value} for r in results],
        "top_fixes": [{"name": r.name, "status": r.status.value, "fix": r.fix} for r in top_fixes(results)],
        "fixes_applied": fixes_log or [],
    }


# ------------------------------------------------------------------ terminal
def print_terminal(report: dict, console: Console | None = None) -> None:
    """Score at the top, a table grouped by category, then the top fixes."""
    console = console or Console()
    colour = RATING_COLOURS[report["rating"]]
    score_text = "n/a" if report["score"] is None else f"{report['score']}/100"

    console.print()
    console.print(f"[bold]Device Health Check[/bold]  {report['computer_name']}  ·  {report['timestamp']}")
    console.print(f"Health score: [bold {colour}]{score_text}  {report['rating']}[/bold {colour}]")

    table = Table(show_lines=False, header_style="bold")
    table.add_column("Category")
    table.add_column("Check")
    table.add_column("Status", justify="center")
    table.add_column("Found")

    last_category = None
    for r in report["results"]:
        category = r["category"] if r["category"] != last_category else ""
        last_category = r["category"]
        status = f"[{STATUS_COLOURS[r['status']]}]{r['status']}[/]"
        found = r["value"] if r["status"] not in ("SKIP", "ERROR") else r["message"]
        table.add_row(category, r["name"], status, found)
    console.print(table)

    if report["top_fixes"]:
        console.print("[bold]Top fixes[/bold]")
        for number, fix in enumerate(report["top_fixes"], start=1):
            console.print(f"  {number}. [{STATUS_COLOURS[fix['status']]}]{fix['name']}[/]: {fix['fix']}")
    else:
        console.print("[green]Nothing to fix.[/green]")
    console.print()


# ------------------------------------------------------------------ files
def report_file_stem(report: dict) -> str:
    """e.g. 'LAPTOP-TK01_20261211-2136'"""
    when = datetime.fromisoformat(report["timestamp"])
    return f"{report['computer_name']}_{when:%Y%m%d-%H%M}"


def save_json(report: dict, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{report_file_stem(report)}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path


def render_template(name: str, **data) -> str:
    """Fill an HTML template. Autoescape stops odd characters in names breaking the page."""
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
    return env.get_template(name).render(**data)


def save_html(report: dict, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{report_file_stem(report)}.html"
    path.write_text(render_template("report.html", report=report), encoding="utf-8")
    return path
