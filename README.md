# Device Health Checker

![Tests](https://github.com/TowhidKhan01/device-health-checker/actions/workflows/tests.yml/badge.svg)

**Instead of checking 12 things by hand on every "my computer is slow" ticket, I run one command and get a health score and a fix list.**

Device Health Checker is a Python command-line tool for service desk technicians. It runs 12 quick checks on a Windows PC, covering storage, performance, security, network and battery. Each check gets a status, the value it found and the fix a Level 1 technician would try. The results add up to a 0-100 health score, and the tool can save them as a terminal summary, an HTML report for the ticket and a JSON file. A `fleet` command combines many JSON files into one dashboard that lists the PCs in the worst health first.

The tool is **read-only by default**. It only changes something when you run `--fix` and say yes to each action.

---

## Screenshots

**Terminal summary** (run as administrator on my own laptop: everything passes except BitLocker)

![Terminal output](docs/images/terminal.png)

<!-- Add these once the screenshots are saved in docs/images/
**HTML report (ready to attach to a ticket)**

![HTML report](docs/images/html-report.png)

**Fleet dashboard**

![Fleet dashboard](docs/images/fleet.png)
-->

---

## What it checks

Each check returns one of these statuses:

| Status | Meaning |
|---|---|
| PASS | All good |
| WARN | Worth fixing soon |
| FAIL | Likely cause of problems: fix now |
| SKIP | Not relevant here (e.g. no battery on a desktop, or needs admin) |
| ERROR | The check itself failed; the reason is shown and the other checks still run |

| # | Category | Check | WARN when | FAIL when | Level 1 fix suggested |
|---|---|---|---|---|---|
| 1 | Storage | Free disk space (system drive) | < 15% free | < 5% free | Run Disk Cleanup, clear temp files, move files to OneDrive |
| 2 | Performance | Memory use | > 80% | > 95% | Close the top 3 memory users (named in the report) |
| 3 | Performance | CPU load | > 80% | > 95% | Check the top CPU process is expected |
| 4 | Performance | Days since restart | > 7 days | > 14 days | Restart to apply updates and free memory |
| 5 | Security | Antivirus (Microsoft Defender) | Definitions > 3 days old | Real-time protection off | Turn on protection / update definitions |
| 6 | Security | Firewall | n/a | Any profile off | Turn the firewall back on for that profile |
| 7 | Security | Windows updates | Last update > 30 days | Last update > 60 days | Run Windows Update and restart |
| 8 | Security | Disk encryption (BitLocker) | n/a | C: not protected | Escalate to IT security (don't enable without approval) |
| 9 | Security | Windows version | n/a | Windows 10 (support ended 14 Oct 2025) | Plan a Windows 11 upgrade or confirm ESU cover |
| 10 | Network | Internet & DNS | DNS fails but IP works | No connection | Check cable/Wi-Fi, run `ipconfig /flushdns` |
| 11 | Network | Latency (TCP connect to 1.1.1.1:443) | > 100 ms | > 300 ms | Move closer to Wi-Fi, use a cable or restart the router |
| 12 | Hardware | Battery health (laptops only) | < 70% of design capacity | < 50% | Raise a battery replacement request |

All limits are in [config/thresholds.json](config/thresholds.json), so a team can change them without touching the code.

### Health score

- PASS = 100 points, WARN = 50, FAIL = 0, each multiplied by the check's **weight**. Security checks count double (weight 2).
- SKIP and ERROR are **left out** of the score, so a desktop isn't marked down for having no battery.
- Score = total points ÷ (100 × total weight of scored checks) × 100, rounded.

| Score | Rating |
|---|---|
| 85-100 | Healthy |
| 60-84 | Needs attention |
| Below 60 | Action required |

---

## How to run it

**You need:** Windows 10/11 and Python 3.10 or newer ([python.org](https://www.python.org/downloads/); tick **"Add Python to PATH"** when installing). The steps below use **PowerShell**.

### First time only: set up

```powershell
git clone https://github.com/TowhidKhan01/device-health-checker.git
cd device-health-checker
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

This creates a virtual environment (`.venv`), so the project's packages stay separate from the rest of the PC.

### Every time: run it

```powershell
cd device-health-checker
.\.venv\Scripts\Activate.ps1
python -m healthcheck
```

You'll see `(.venv)` at the start of the prompt once the virtual environment is on. The checks take about 5 seconds.

**For the BitLocker check,** open PowerShell with **Run as administrator**. Without admin rights the tool still works, but BitLocker shows SKIP.

### Options

```powershell
python -m healthcheck                     # run all checks, print to terminal
python -m healthcheck --html --json       # also save HTML + JSON reports to ./reports
python -m healthcheck --only security     # one category: storage, performance, security, network, hardware
python -m healthcheck --fix               # offer safe fixes, asks before each one
python -m healthcheck fleet reports       # combine JSON reports into fleet.html
python -m healthcheck --help              # list all options
```

Reports are saved as `reports/<COMPUTERNAME>_<YYYYMMDD-HHMM>.json` (and `.html`). To open the HTML report, double-click it in File Explorer or run `start reports\<file name>.html`.

On macOS or Linux the tool still runs, but Windows-only checks show SKIP ("Not supported on this OS").

### Troubleshooting

| Problem | Fix |
|---|---|
| *"running scripts is disabled on this system"* | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again. Or skip activating and run `.\.venv\Scripts\python.exe -m healthcheck` |
| `Activate.ps1` opens in Notepad | You're in Command Prompt, not PowerShell. In Command Prompt use `.venv\Scripts\activate` |
| `cd /d` gives an error | `/d` only works in Command Prompt. In PowerShell use `cd "path"` |
| *"Python was not found"* | The virtual environment isn't on. Activate it, or use `.\.venv\Scripts\python.exe` |
| *"No module named healthcheck"* | You're not in the `device-health-checker` folder. `cd` into it first |
| BitLocker shows SKIP | Run PowerShell as administrator |

### Safe auto-fixes (`--fix`)

Only three actions are offered, and each one asks `Do you want to ...? (y/n)` first:

1. Clear the user's temp folder (files in use are skipped)
2. Flush the DNS cache (`ipconfig /flushdns`)
3. Open Windows Update settings

Every action taken is logged in the JSON report.

### Fleet dashboard

Run the tool on several PCs (for example, from a scheduled task or Intune) and save the JSON files to one shared folder. Then point `fleet` at that folder:

```powershell
python -m healthcheck fleet \\fileserver\healthchecks\
```

`fleet.html` keeps the latest report for each computer and shows:
- number of PCs and the average score
- PCs sorted worst first
- how many PCs fail each check (e.g. "7 PCs have the firewall off")

You can try it without a fleet of PCs. This script makes 8 fake reports, each with different problems:

```powershell
python tools/make_sample_reports.py
python -m healthcheck fleet sample_reports/
```

---

## Running the tests

With the virtual environment on:

```powershell
python -m pytest -v
```

The tests replace `psutil` and the PowerShell helper with **fakes**, so they run anywhere, including GitHub's Linux servers. They cover:
- the PASS / WARN / FAIL limits for every check
- the score maths, including SKIP and ERROR being left out
- SKIP on an unsupported OS
- a check that crashes turning into an ERROR while the other checks keep running

GitHub Actions runs the tests on Python 3.11 and 3.12 on every push ([.github/workflows/tests.yml](.github/workflows/tests.yml)).

---

## Project structure

```
device-health-checker/
├── healthcheck/
│   ├── __main__.py          # allows: python -m healthcheck
│   ├── cli.py               # command-line options (argparse)
│   ├── models.py            # Status enum + CheckResult dataclass
│   ├── system.py            # run_powershell() helper + OS detection
│   ├── config.py            # loads config/thresholds.json
│   ├── checks/              # one file per category; ALL_CHECKS in __init__.py
│   ├── runner.py            # runs every check, calculates the score
│   ├── report.py            # terminal, HTML and JSON output
│   ├── templates/report.html
│   ├── fleet.py             # combines many JSON reports
│   └── fixes.py             # optional safe auto-fixes
├── config/thresholds.json   # all WARN/FAIL limits
├── tests/
├── tools/make_sample_reports.py
├── sample_reports/
├── docs/images/             # screenshots for this README
└── .github/workflows/tests.yml
```

**What happens when you run it:**
`cli.py` reads the options → `runner.py` calls each check in `ALL_CHECKS` → each check returns a `CheckResult` → the runner works out the score → `report.py` prints the table and saves the HTML/JSON files.

---

## How to add a new check

Every check is a function that takes `config` and returns one `CheckResult`. Example: a check that warns when a restart is waiting.

**1. Add the limits (if any) to `config/thresholds.json`.**

**2. Write the function** in the right category file, e.g. `healthcheck/checks/performance.py`:

```python
from healthcheck.models import CheckResult, Status
from healthcheck.system import is_windows, run_powershell

def check_pending_restart(config) -> CheckResult:
    name, category = "Pending restart", "Performance"

    if not is_windows():
        return CheckResult(name, category, Status.SKIP,
                           "n/a", "Not supported on this OS")

    output = run_powershell(
        "Test-Path 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\"
        "WindowsUpdate\\Auto Update\\RebootRequired'"
    )

    if output.strip() == "True":
        return CheckResult(name, category, Status.WARN, "Restart pending",
                           "Windows is waiting for a restart to finish updates.",
                           fix="Save work and restart the PC.")

    return CheckResult(name, category, Status.PASS, "No restart pending",
                       "No restart is waiting.")
```

**3. Register it:** add `check_pending_restart` to `ALL_CHECKS` in `healthcheck/checks/__init__.py`.

**4. Test it:** in `tests/`, fake `run_powershell` with `monkeypatch` and check that you get PASS and WARN:

```python
def test_pending_restart_warns(monkeypatch):
    monkeypatch.setattr(performance, "is_windows", lambda: True)
    monkeypatch.setattr(performance, "run_powershell", lambda cmd: "True")
    assert performance.check_pending_restart({}).status == Status.WARN
```

You don't need to change anything else. The runner, score, reports and fleet dashboard all work from `CheckResult`, so they pick up the new check automatically.

---

## Design decisions

- **Read-only by default.** A diagnostic tool should be safe to run on anyone's PC. Changes need `--fix` *and* a "y" for each action, as with normal change control.
- **Never crash.** Each check runs inside a `try/except` in the runner. A check that fails becomes an ERROR result with a reason, and the other checks still run. A half-finished report is more useful than a stack trace.
- **One result shape for every check (`CheckResult` dataclass).** Because every check returns the same fields, the score, the terminal table, the HTML, the JSON and the fleet dashboard can all share one simple loop.
- **All PowerShell goes through one helper (`run_powershell`).** It has a timeout and returns an error message instead of raising. It is also the single place to fake in tests, which is how Windows checks are tested on Linux.
- **PowerShell output is read as JSON (`ConvertTo-Json`)** rather than by parsing text, which breaks with different languages and Windows versions.
- **Limits live in `thresholds.json`, not in the code.** Different organisations have different standards.
- **Security checks count double** in the score, because a firewall that is off matters more than a busy CPU.
- **SKIP and ERROR don't count towards the score**, so a PC isn't marked down for things that don't apply or couldn't be measured.
- **No admin needed for most checks**, so a technician can run the tool during a remote session with the user logged in.
- **Few dependencies** (`psutil`, `rich`, `jinja2`, `pytest`), so it's easy to install and review.

---

## What I would add next

- Send FAIL results straight into a ticketing system (e.g. ServiceNow or Jira Service Management) via its API
- Keep a history per PC and show the score over time in the fleet dashboard
- More checks: default printer offline, too many startup programs, clock out of sync (breaks sign-in)
- Package it as a single `.exe` so technicians don't need Python installed

---

## About

Built by Towhid as a portfolio project for IT support and service desk roles.
Python · PowerShell · psutil · rich · Jinja2 · pytest · GitHub Actions
