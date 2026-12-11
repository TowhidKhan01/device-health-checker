"""Optional safe fixes, only run with --fix.

Rules:
  * only these three low-risk actions are offered
  * each one asks "Do you want to ...? (y/n)" and does nothing unless the answer is y
  * everything that happens is logged so it appears in the JSON and HTML reports
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from healthcheck.system import is_windows

MB = 1024 ** 2


def ask(question: str, answer=input) -> bool:
    """Ask a yes/no question. `answer` can be swapped out in tests."""
    reply = answer(f"Do you want to {question}? (y/n) ").strip().lower()
    return reply in ("y", "yes")


def clear_temp_folder(folder: Path | None = None) -> str:
    """Delete what's in the user's temp folder. Files that are in use are skipped."""
    folder = Path(folder or tempfile.gettempdir())
    removed, skipped, freed = 0, 0, 0
    for item in folder.iterdir():
        try:
            if item.is_dir() and not item.is_symlink():
                size = sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
                shutil.rmtree(item)
            else:
                size = item.stat().st_size
                item.unlink()
            removed += 1
            freed += size
        except OSError:
            skipped += 1  # in use or protected: leave it alone
    return f"removed {removed} items ({freed / MB:.0f} MB freed), skipped {skipped} in use"


def flush_dns() -> str:
    completed = subprocess.run(["ipconfig", "/flushdns"], capture_output=True, text=True)
    return "DNS cache flushed" if completed.returncode == 0 else "flush failed"


def open_windows_update() -> str:
    os.startfile("ms-settings:windowsupdate")  # Windows only: opens the Settings page
    return "Windows Update settings opened"


SAFE_FIXES = [
    # (question shown to the user, function, Windows only?)
    ("clear your temp folder", clear_temp_folder, False),
    ("flush the DNS cache", flush_dns, True),
    ("open Windows Update settings", open_windows_update, True),
]


def run_fixes(answer=input, print_line=print) -> list[dict]:
    """Offer each safe fix and return a log of what was done."""
    log = []
    for question, action, windows_only in SAFE_FIXES:
        if windows_only and not is_windows():
            continue
        if not ask(question, answer):
            log.append({"action": question, "result": "skipped by user"})
            continue
        try:
            result = action()
        except Exception as error:
            result = f"failed: {error}"
        print_line(f"  -> {result}")
        log.append({"action": question, "result": result})
    return log
