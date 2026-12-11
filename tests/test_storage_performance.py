"""Storage and performance checks, using fake psutil values.

monkeypatch swaps a real function for a fake one during a single test, so
the result doesn't depend on the computer running the tests.
"""

import time

import pytest

from healthcheck.checks import performance, storage
from healthcheck.models import Status
from tests.conftest import DiskUsage, Memory

GB = 1024 ** 3


@pytest.mark.parametrize("free_percent, expected", [
    (50, Status.PASS),
    (15, Status.PASS),   # exactly on the limit is still OK
    (14, Status.WARN),
    (5, Status.WARN),
    (4, Status.FAIL),
])
def test_disk_space_limits(monkeypatch, config, free_percent, expected):
    total = 100 * GB
    fake = DiskUsage(total, total * (100 - free_percent) / 100, total * free_percent / 100, 100 - free_percent)
    monkeypatch.setattr(storage.psutil, "disk_usage", lambda drive: fake)

    result = storage.check_disk_space(config)

    assert result.status == expected
    assert f"{free_percent}% free" in result.value
    assert (result.fix == "") == (expected == Status.PASS)  # only problems get a fix


@pytest.mark.parametrize("used_percent, expected", [(50, Status.PASS), (81, Status.WARN), (96, Status.FAIL)])
def test_memory_limits(monkeypatch, config, used_percent, expected):
    monkeypatch.setattr(performance.psutil, "virtual_memory", lambda: Memory(16 * GB, 8 * GB, used_percent))
    monkeypatch.setattr(performance, "top_memory_users", lambda: ["chrome.exe (3.0 GB)", "Teams.exe (1.2 GB)"])

    result = performance.check_memory(config)

    assert result.status == expected
    if expected != Status.PASS:
        assert "chrome.exe" in result.fix  # names the biggest program


@pytest.mark.parametrize("cpu, expected", [(20, Status.PASS), (85, Status.WARN), (99, Status.FAIL)])
def test_cpu_limits(monkeypatch, config, cpu, expected):
    monkeypatch.setattr(performance, "top_cpu_process", lambda: (cpu, "antivirus.exe (60%)"))
    assert performance.check_cpu(config).status == expected


@pytest.mark.parametrize("days, expected", [(1, Status.PASS), (8, Status.WARN), (15, Status.FAIL)])
def test_uptime_limits(monkeypatch, config, days, expected):
    monkeypatch.setattr(performance.psutil, "boot_time", lambda: time.time() - days * 86400)
    assert performance.check_uptime(config).status == expected
