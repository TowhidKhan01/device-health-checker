"""Security checks (Windows only). These count double in the score (weight 2).

Each PowerShell command ends in ConvertTo-Json (or prints a plain date), so
Python reads structured data instead of text that changes with the language.
"""

from datetime import date, datetime

from healthcheck.models import CheckResult, Status
from healthcheck.system import is_admin, is_windows, powershell_json, run_powershell, ERROR_PREFIX

CATEGORY = "Security"
WEIGHT = 2
NOT_WINDOWS = "Not supported on this OS"


def _skip(name: str, reason: str) -> CheckResult:
    return CheckResult(name, CATEGORY, Status.SKIP, "n/a", reason, weight=WEIGHT)


def _as_list(data) -> list:
    """ConvertTo-Json gives one object for one item and a list for several: always use a list."""
    return data if isinstance(data, list) else [data]


def check_defender(config) -> CheckResult:
    """Microsoft Defender: is real-time protection on and are the virus definitions up to date?"""
    name = "Antivirus (Defender)"
    if not is_windows():
        return _skip(name, NOT_WINDOWS)

    data, error = powershell_json(
        "Get-MpComputerStatus | Select-Object RealTimeProtectionEnabled, "
        "@{n='SignatureDate';e={$_.AntivirusSignatureLastUpdated.ToString('yyyy-MM-dd')}} "
        "| ConvertTo-Json"
    )
    if error:
        # Usually means another antivirus product has replaced Defender
        return _skip(name, f"Defender status not available (another antivirus may be in use): {error}")

    signature_date = date.fromisoformat(data["SignatureDate"])
    age_days = (date.today() - signature_date).days
    value = f"Real-time protection {'on' if data['RealTimeProtectionEnabled'] else 'OFF'}; definitions {age_days} days old"

    if not data["RealTimeProtectionEnabled"]:
        return CheckResult(name, CATEGORY, Status.FAIL, value,
                           "Real-time virus protection is turned off.",
                           fix="Turn on real-time protection in Windows Security > Virus & threat protection.",
                           weight=WEIGHT)
    if age_days > config["defender_definition_days"]["warn"]:
        return CheckResult(name, CATEGORY, Status.WARN, value,
                           "Virus definitions are out of date.",
                           fix="Update definitions in Windows Security (Protection updates > Check for updates).",
                           weight=WEIGHT)
    return CheckResult(name, CATEGORY, Status.PASS, value, "Antivirus is on and up to date.", weight=WEIGHT)


def check_firewall(config) -> CheckResult:
    """Windows Firewall: all three profiles (Domain, Private, Public) should be on."""
    name = "Firewall"
    if not is_windows():
        return _skip(name, NOT_WINDOWS)

    data, error = powershell_json(
        "Get-NetFirewallProfile | Select-Object Name, @{n='Enabled';e={[bool]$_.Enabled}} | ConvertTo-Json"
    )
    if error:
        return CheckResult(name, CATEGORY, Status.ERROR, "n/a", f"Could not read firewall status: {error}",
                           weight=WEIGHT)

    profiles = _as_list(data)
    off = [p["Name"] for p in profiles if not p["Enabled"]]
    if off:
        return CheckResult(name, CATEGORY, Status.FAIL, f"OFF for: {', '.join(off)}",
                           "The firewall is turned off for at least one network type.",
                           fix=f"Turn the firewall back on for {', '.join(off)} in Windows Security > Firewall.",
                           weight=WEIGHT)
    return CheckResult(name, CATEGORY, Status.PASS, "On for all profiles", "The firewall is on.", weight=WEIGHT)


def check_windows_updates(config) -> CheckResult:
    """Date of the newest installed Windows update."""
    name = "Windows updates"
    limits = config["days_since_update"]
    if not is_windows():
        return _skip(name, NOT_WINDOWS)

    output = run_powershell(
        "Get-HotFix | Where-Object InstalledOn | Sort-Object InstalledOn -Descending "
        "| Select-Object -First 1 | ForEach-Object { $_.InstalledOn.ToString('yyyy-MM-dd') }"
    )
    if output.startswith(ERROR_PREFIX) or not output:
        return CheckResult(name, CATEGORY, Status.ERROR, "n/a", f"Could not read update history. {output}",
                           weight=WEIGHT)

    last_update = date.fromisoformat(output.strip())
    days = (date.today() - last_update).days
    value = f"Last update installed {last_update:%d %b %Y} ({days} days ago)"

    if days > limits["warn"]:
        status = Status.FAIL if days > limits["fail"] else Status.WARN
        return CheckResult(name, CATEGORY, status, value,
                           "Windows hasn't installed updates recently, so security fixes may be missing.",
                           fix="Run Windows Update, install everything and restart.", weight=WEIGHT)
    return CheckResult(name, CATEGORY, Status.PASS, value, "Windows updates are recent.", weight=WEIGHT)


def check_bitlocker(config) -> CheckResult:
    """BitLocker disk encryption on C:. Protects the data if the laptop is lost or stolen."""
    name = "Disk encryption (BitLocker)"
    if not is_windows():
        return _skip(name, NOT_WINDOWS)
    if not is_admin():
        return _skip(name, "Run as administrator for this check")

    data, error = powershell_json(
        "Get-BitLockerVolume -MountPoint C: | Select-Object "
        "@{n='Protection';e={$_.ProtectionStatus.ToString()}} | ConvertTo-Json"
    )
    if error:
        return _skip(name, f"BitLocker status not available on this edition of Windows: {error}")

    if data["Protection"] != "On":
        return CheckResult(name, CATEGORY, Status.FAIL, f"Protection {data['Protection']}",
                           "The system drive is not encrypted.",
                           fix="Escalate to IT security. Don't turn on BitLocker without approval "
                               "(the recovery key must be saved first).", weight=WEIGHT)
    return CheckResult(name, CATEGORY, Status.PASS, "Protection On", "The system drive is encrypted.",
                       weight=WEIGHT)


def check_windows_version(config) -> CheckResult:
    """Is this version of Windows still supported? Windows 10 support ended on 14 October 2025."""
    name = "Windows version"
    if not is_windows():
        return _skip(name, NOT_WINDOWS)

    data, error = powershell_json(
        "Get-CimInstance Win32_OperatingSystem | Select-Object Caption, BuildNumber | ConvertTo-Json"
    )
    if error:
        return CheckResult(name, CATEGORY, Status.ERROR, "n/a", f"Could not read Windows version: {error}",
                           weight=WEIGHT)

    caption = data["Caption"].replace("Microsoft ", "")
    build = int(data["BuildNumber"])
    value = f"{caption} (build {build})"

    if build < 22000:  # every Windows 11 build is 22000 or higher
        return CheckResult(name, CATEGORY, Status.FAIL, value,
                           "Windows 10 stopped getting free security updates on 14 October 2025.",
                           fix="Plan an upgrade to Windows 11, or confirm the PC is covered by Extended "
                               "Security Updates (ESU).", weight=WEIGHT)
    return CheckResult(name, CATEGORY, Status.PASS, value, "This version of Windows is supported.",
                       weight=WEIGHT)
