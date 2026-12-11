"""Storage checks."""

import psutil

from healthcheck.models import CheckResult, Status
from healthcheck.system import system_drive

CATEGORY = "Storage"
GB = 1024 ** 3


def check_disk_space(config) -> CheckResult:
    """Free space on the system drive. Windows slows down and updates fail when it's nearly full."""
    name = "Free disk space"
    limits = config["disk_free_percent"]

    drive = system_drive()
    usage = psutil.disk_usage(drive)
    free_percent = 100 - usage.percent
    value = f"{free_percent:.0f}% free ({usage.free / GB:.0f} GB of {usage.total / GB:.0f} GB on {drive})"

    if free_percent < limits["fail"]:
        return CheckResult(name, CATEGORY, Status.FAIL, value,
                           "The system drive is almost full. Windows and updates may stop working.",
                           fix="Run Disk Cleanup, clear temp files and move large files to OneDrive.")
    if free_percent < limits["warn"]:
        return CheckResult(name, CATEGORY, Status.WARN, value,
                           "The system drive is getting full.",
                           fix="Run Disk Cleanup and clear temp files; move large files to OneDrive.")
    return CheckResult(name, CATEGORY, Status.PASS, value, "There is enough free disk space.")
