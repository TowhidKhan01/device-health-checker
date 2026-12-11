"""Network and battery checks with faked connections and a sample powercfg report."""

import pytest

from healthcheck.checks import hardware, network
from healthcheck.models import Status


# ---------------------------------------------------------------- network
def test_internet_ok(monkeypatch, config):
    monkeypatch.setattr(network, "connect_time_ms", lambda ip, port, timeout: 20.0)
    monkeypatch.setattr(network, "can_resolve", lambda name: True)
    assert network.check_internet(config).status == Status.PASS


def test_dns_broken_warns(monkeypatch, config):
    monkeypatch.setattr(network, "connect_time_ms", lambda ip, port, timeout: 20.0)
    monkeypatch.setattr(network, "can_resolve", lambda name: False)
    assert network.check_internet(config).status == Status.WARN


def test_no_connection_fails(monkeypatch, config):
    monkeypatch.setattr(network, "connect_time_ms", lambda ip, port, timeout: None)
    monkeypatch.setattr(network, "can_resolve", lambda name: False)
    assert network.check_internet(config).status == Status.FAIL


@pytest.mark.parametrize("ms, expected", [(30, Status.PASS), (150, Status.WARN), (400, Status.FAIL)])
def test_latency_limits(monkeypatch, config, ms, expected):
    monkeypatch.setattr(network, "connect_time_ms", lambda ip, port, timeout: ms)
    assert network.check_latency(config).status == expected


def test_latency_skips_without_connection(monkeypatch, config):
    monkeypatch.setattr(network, "connect_time_ms", lambda ip, port, timeout: None)
    assert network.check_latency(config).status == Status.SKIP


# ---------------------------------------------------------------- battery
def battery_xml(design: int, full: int) -> str:
    """A cut-down version of what 'powercfg /batteryreport /xml' produces."""
    return f"""<?xml version="1.0" encoding="utf-8"?>
<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012">
  <Batteries><Battery>
    <DesignCapacity>{design}</DesignCapacity>
    <FullChargeCapacity>{full}</FullChargeCapacity>
  </Battery></Batteries>
</BatteryReport>"""


def test_desktop_without_battery_skips(monkeypatch, config):
    monkeypatch.setattr(hardware.psutil, "sensors_battery", lambda: None)
    result = hardware.check_battery(config)
    assert result.status == Status.SKIP
    assert "desktop" in result.message


@pytest.mark.parametrize("full, expected", [(45000, Status.PASS), (30000, Status.WARN), (20000, Status.FAIL)])
def test_battery_health_limits(monkeypatch, config, full, expected):
    monkeypatch.setattr(hardware.psutil, "sensors_battery", lambda: object())  # "a battery exists"
    monkeypatch.setattr(hardware, "is_windows", lambda: True)
    monkeypatch.setattr(hardware, "run_powershell", lambda command: battery_xml(50000, full))
    assert hardware.check_battery(config).status == expected


def test_read_battery_capacity():
    assert hardware.read_battery_capacity(battery_xml(50000, 41000)) == (50000, 41000)
