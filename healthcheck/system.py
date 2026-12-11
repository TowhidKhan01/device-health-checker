"""Small helpers for talking to the operating system.

All PowerShell goes through run_powershell(). Keeping it in one place means:
  * every call has a timeout, so a stuck command can't freeze the tool
  * errors come back as text instead of crashing the program
  * the tests can replace this ONE function with a fake, which is how the
    Windows checks are tested on GitHub's Linux servers
"""

import json
import os
import platform
import subprocess

# Every failed PowerShell call returns text starting with this, so a check can
# tell "PowerShell answered" apart from "PowerShell went wrong".
ERROR_PREFIX = "ERROR:"


def is_windows() -> bool:
    """True when the tool is running on Windows."""
    return platform.system() == "Windows"


def is_admin() -> bool:
    """True when the tool was started with 'Run as administrator'."""
    if not is_windows():
        return False
    try:
        import ctypes  # only needed on Windows
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def system_drive() -> str:
    """The drive Windows is installed on (usually C:\\), or / on Mac and Linux."""
    if is_windows():
        return os.environ.get("SystemDrive", "C:") + "\\"
    return "/"


def run_powershell(command: str, timeout: int = 15) -> str:
    """Run one PowerShell command and return what it printed.

    Never raises: if anything goes wrong it returns "ERROR: <reason>".
    """
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return f"{ERROR_PREFIX} PowerShell is not available on this computer"
    except subprocess.TimeoutExpired:
        return f"{ERROR_PREFIX} PowerShell did not answer within {timeout} seconds"

    if completed.returncode != 0:
        # Keep only the first line of the error so reports stay readable
        first_line = (completed.stderr.strip().splitlines() or ["unknown error"])[0]
        return f"{ERROR_PREFIX} {first_line}"
    return completed.stdout.strip()


def powershell_json(command: str):
    """Run a PowerShell command that ends in ConvertTo-Json and return Python data.

    Returns (data, None) when it worked, or (None, "reason") when it didn't.
    Reading JSON is safer than reading PowerShell's normal text output, which
    changes with the Windows language and version.
    """
    output = run_powershell(command)
    if output.startswith(ERROR_PREFIX):
        return None, output[len(ERROR_PREFIX):].strip()
    if not output:
        return None, "PowerShell returned nothing"
    try:
        return json.loads(output), None
    except json.JSONDecodeError:
        return None, "Could not read PowerShell output"
