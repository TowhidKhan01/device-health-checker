"""Security checks. PowerShell is faked, so these run on Linux too."""

import json
from datetime import date, timedelta

import pytest

from healthcheck.checks import security
from healthcheck.models import Status


@pytest.fixture
def on_windows(monkeypatch):
    """Pretend the tests are running on Windows."""
    monkeypatch.setattr(security, "is_windows", lambda: True)


def fake_powershell(monkeypatch, output):
    """Make every PowerShell call return `output` (a dict/list is turned into JSON)."""
    text = output if isinstance(output, str) else json.dumps(output)
    monkeypatch.setattr("healthcheck.system.run_powershell", lambda command, timeout=15: text)
    monkeypatch.setattr(security, "run_powershell", lambda command, timeout=15: text)


def days_ago(days: int) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


# ---------------------------------------------------------------- not Windows
@pytest.mark.parametrize("check", [
    security.check_defender, security.check_firewall, security.check_windows_updates,
    security.check_bitlocker, security.check_windows_version,
])
def test_security_checks_skip_when_not_windows(monkeypatch, config, check):
    monkeypatch.setattr(security, "is_windows", lambda: False)
    result = check(config)
    assert result.status == Status.SKIP
    assert result.weight == 2  # security always counts double


# ---------------------------------------------------------------- Defender
def test_defender_pass(monkeypatch, config, on_windows):
    fake_powershell(monkeypatch, {"RealTimeProtectionEnabled": True, "SignatureDate": days_ago(1)})
    assert security.check_defender(config).status == Status.PASS


def test_defender_old_definitions_warn(monkeypatch, config, on_windows):
    fake_powershell(monkeypatch, {"RealTimeProtectionEnabled": True, "SignatureDate": days_ago(5)})
    assert security.check_defender(config).status == Status.WARN


def test_defender_protection_off_fails(monkeypatch, config, on_windows):
    fake_powershell(monkeypatch, {"RealTimeProtectionEnabled": False, "SignatureDate": days_ago(0)})
    assert security.check_defender(config).status == Status.FAIL


def test_defender_unavailable_skips(monkeypatch, config, on_windows):
    fake_powershell(monkeypatch, "ERROR: Get-MpComputerStatus : operation failed")
    assert security.check_defender(config).status == Status.SKIP


# ---------------------------------------------------------------- Firewall
def test_firewall_all_on_passes(monkeypatch, config, on_windows):
    fake_powershell(monkeypatch, [{"Name": n, "Enabled": True} for n in ("Domain", "Private", "Public")])
    assert security.check_firewall(config).status == Status.PASS


def test_firewall_one_off_fails_and_names_it(monkeypatch, config, on_windows):
    fake_powershell(monkeypatch, [{"Name": "Domain", "Enabled": True}, {"Name": "Public", "Enabled": False}])
    result = security.check_firewall(config)
    assert result.status == Status.FAIL
    assert "Public" in result.value


def test_firewall_single_profile_json_is_handled(monkeypatch, config, on_windows):
    # ConvertTo-Json returns an object, not a list, when there's only one item
    fake_powershell(monkeypatch, {"Name": "Public", "Enabled": True})
    assert security.check_firewall(config).status == Status.PASS


# ---------------------------------------------------------------- Updates
@pytest.mark.parametrize("days, expected", [(10, Status.PASS), (31, Status.WARN), (61, Status.FAIL)])
def test_windows_update_limits(monkeypatch, config, on_windows, days, expected):
    fake_powershell(monkeypatch, days_ago(days))
    assert security.check_windows_updates(config).status == expected


# ---------------------------------------------------------------- BitLocker
def test_bitlocker_needs_admin(monkeypatch, config, on_windows):
    monkeypatch.setattr(security, "is_admin", lambda: False)
    result = security.check_bitlocker(config)
    assert result.status == Status.SKIP
    assert "administrator" in result.message


@pytest.mark.parametrize("protection, expected", [("On", Status.PASS), ("Off", Status.FAIL)])
def test_bitlocker_status(monkeypatch, config, on_windows, protection, expected):
    monkeypatch.setattr(security, "is_admin", lambda: True)
    fake_powershell(monkeypatch, {"Protection": protection})
    assert security.check_bitlocker(config).status == expected


# ---------------------------------------------------------------- Windows version
@pytest.mark.parametrize("caption, build, expected", [
    ("Microsoft Windows 11 Pro", "26100", Status.PASS),
    ("Microsoft Windows 10 Pro", "19045", Status.FAIL),
])
def test_windows_version(monkeypatch, config, on_windows, caption, build, expected):
    fake_powershell(monkeypatch, {"Caption": caption, "BuildNumber": build})
    assert security.check_windows_version(config).status == expected
