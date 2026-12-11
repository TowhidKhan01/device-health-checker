"""Network checks. These use plain Python sockets, so they work on any OS and need no admin."""

import socket
import time

from healthcheck.models import CheckResult, Status

CATEGORY = "Network"


def can_resolve(name: str) -> bool:
    """Can DNS turn a website name into an IP address?"""
    try:
        socket.getaddrinfo(name, 443)
        return True
    except OSError:
        return False


def connect_time_ms(ip: str, port: int, timeout: float) -> float | None:
    """How long (ms) it takes to open a connection to ip:port, or None if it fails.

    A TCP connection is used instead of ping because ping is often blocked
    and some ping methods need admin rights.
    """
    start = time.perf_counter()
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            pass
    except OSError:
        return None
    return (time.perf_counter() - start) * 1000


def check_internet(config) -> CheckResult:
    """Is there an internet connection, and is DNS (name lookup) working?"""
    name = "Internet & DNS"
    net = config["network"]

    ip_works = connect_time_ms(net["test_ip"], net["test_port"], net["timeout_seconds"]) is not None
    dns_works = can_resolve(net["dns_test_name"])

    if not ip_works:
        return CheckResult(name, CATEGORY, Status.FAIL, "No connection",
                           "The PC can't reach the internet.",
                           fix="Check the network cable or Wi-Fi connection, then restart the router if needed.")
    if not dns_works:
        return CheckResult(name, CATEGORY, Status.WARN, "Connected, but DNS failed",
                           "The internet works, but website names can't be looked up.",
                           fix="Run 'ipconfig /flushdns'; if that doesn't help, check the DNS settings.")
    return CheckResult(name, CATEGORY, Status.PASS, "Connected, DNS working", "Internet and DNS are working.")


def check_latency(config) -> CheckResult:
    """Average time to reach the internet, from 3 attempts."""
    name = "Latency"
    limits = config["latency_ms"]
    net = config["network"]

    times = [connect_time_ms(net["test_ip"], net["test_port"], net["timeout_seconds"]) for _ in range(3)]
    times = [t for t in times if t is not None]
    if not times:
        return CheckResult(name, CATEGORY, Status.SKIP, "n/a", "No connection (see Internet & DNS).")

    average = sum(times) / len(times)
    value = f"{average:.0f} ms"

    if average > limits["warn"]:
        status = Status.FAIL if average > limits["fail"] else Status.WARN
        return CheckResult(name, CATEGORY, status, value,
                           "The connection is slow to respond.",
                           fix="Move closer to the Wi-Fi access point or use a network cable; restart the router.")
    return CheckResult(name, CATEGORY, Status.PASS, value, "The connection responds quickly.")
