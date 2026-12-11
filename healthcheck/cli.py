"""Command line.

    python -m healthcheck                     run all checks, print to terminal
    python -m healthcheck --html --json       also save reports to ./reports
    python -m healthcheck --only security     run one category
    python -m healthcheck --fix               offer safe fixes, ask before each
    python -m healthcheck fleet reports/      combine JSON reports into fleet.html
"""

import argparse
from pathlib import Path

from rich.console import Console

from healthcheck.checks import ALL_CHECKS
from healthcheck.config import load_config
from healthcheck.fixes import run_fixes
from healthcheck.fleet import build_fleet_dashboard
from healthcheck.report import build_report, print_terminal, save_html, save_json
from healthcheck.runner import run_checks

CATEGORIES = ["storage", "performance", "security", "network", "hardware"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m healthcheck",
        description="Quick Windows health check for service desk technicians. Read-only unless you use --fix.",
    )
    parser.add_argument("--html", action="store_true", help="save an HTML report")
    parser.add_argument("--json", action="store_true", help="save a JSON report (for the fleet dashboard)")
    parser.add_argument("--only", choices=CATEGORIES, help="run one category only")
    parser.add_argument("--fix", action="store_true", help="offer safe fixes, asking before each one")
    parser.add_argument("--output-dir", default="reports", help="where to save reports (default: reports)")

    sub = parser.add_subparsers(dest="command")
    fleet = sub.add_parser("fleet", help="combine JSON reports into one dashboard")
    fleet.add_argument("folder", help="folder with the JSON reports")
    fleet.add_argument("--output", default="fleet.html", help="file to create (default: fleet.html)")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    console = Console()

    if args.command == "fleet":
        path = build_fleet_dashboard(Path(args.folder), Path(args.output))
        if path is None:
            console.print(f"[red]No health reports (.json) found in {args.folder}[/red]")
            return 1
        console.print(f"Fleet dashboard saved: [bold]{path}[/bold]")
        return 0

    console.print("Running health checks (about 5 seconds)...")
    results = run_checks(ALL_CHECKS, load_config(), only=args.only)
    report = build_report(results)
    print_terminal(report, console)

    if args.fix:
        console.print("[bold]Safe fixes[/bold] (nothing happens unless you answer y)")
        report["fixes_applied"] = run_fixes(print_line=console.print)

    folder = Path(args.output_dir)
    if args.json:
        console.print(f"JSON report saved: [bold]{save_json(report, folder)}[/bold]")
    if args.html:
        console.print(f"HTML report saved: [bold]{save_html(report, folder)}[/bold]")
    return 0
