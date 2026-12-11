"""Hardware checks: laptop battery health."""

import xml.etree.ElementTree as ET

import psutil

from healthcheck.models import CheckResult, Status
from healthcheck.system import ERROR_PREFIX, is_windows, run_powershell

CATEGORY = "Hardware"

# powercfg writes its report to a temp file; PowerShell then prints the file's text.
BATTERY_REPORT_COMMAND = (
    "$path = Join-Path $env:TEMP 'healthcheck-battery.xml'; "
    "powercfg /batteryreport /xml /output $path | Out-Null; "
    "Get-Content $path -Raw"
)


def read_battery_capacity(xml_text: str) -> tuple[int, int]:
    """Return (design capacity, full charge capacity) in mWh from powercfg's XML report."""
    root = ET.fromstring(xml_text)
    # The XML uses a namespace, so match tags by their ending instead of the full name
    design = next(el for el in root.iter() if el.tag.endswith("DesignCapacity"))
    full = next(el for el in root.iter() if el.tag.endswith("FullChargeCapacity"))
    return int(design.text), int(full.text)


def check_battery(config) -> CheckResult:
    """How much charge the battery can still hold compared with when it was new."""
    name = "Battery health"
    limits = config["battery_health_percent"]

    if psutil.sensors_battery() is None:
        return CheckResult(name, CATEGORY, Status.SKIP, "n/a", "No battery (desktop).")
    if not is_windows():
        return CheckResult(name, CATEGORY, Status.SKIP, "n/a", "Not supported on this OS")

    output = run_powershell(BATTERY_REPORT_COMMAND)
    if output.startswith(ERROR_PREFIX):
        return CheckResult(name, CATEGORY, Status.ERROR, "n/a", f"Could not create the battery report: {output}")

    design, full = read_battery_capacity(output)
    health = full / design * 100
    value = f"{health:.0f}% of original capacity ({full:,} of {design:,} mWh)"

    if health < limits["warn"]:
        status = Status.FAIL if health < limits["fail"] else Status.WARN
        return CheckResult(name, CATEGORY, status, value,
                           "The battery has worn out and won't last long away from the charger.",
                           fix="Raise a battery replacement request.")
    return CheckResult(name, CATEGORY, Status.PASS, value, "The battery is in good condition.")
