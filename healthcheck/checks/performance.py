"""Performance checks: memory, CPU and time since the last restart."""

import time

import psutil

from healthcheck.models import CheckResult, Status

CATEGORY = "Performance"
GB = 1024 ** 3
IDLE_PROCESS_NAMES = {"System Idle Process", "Idle", "idle"}


def top_memory_users(count: int = 3) -> list[str]:
    """Names of the programs using the most memory, e.g. ['chrome.exe (2.1 GB)', ...].

    Programs like Chrome run as many processes, so memory is added up per program name.
    """
    totals: dict[str, int] = {}
    for proc in psutil.process_iter(["name", "memory_info"]):
        try:
            name = proc.info["name"] or "unknown"
            memory = proc.info["memory_info"].rss if proc.info["memory_info"] else 0
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue  # the process ended or is protected: skip it
        totals[name] = totals.get(name, 0) + memory

    biggest = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:count]
    return [f"{name} ({memory / GB:.1f} GB)" for name, memory in biggest]


def check_memory(config) -> CheckResult:
    """How much RAM is in use. When it's full, the PC uses the disk instead and feels slow."""
    name = "Memory use"
    limits = config["memory_used_percent"]

    memory = psutil.virtual_memory()
    value = f"{memory.percent:.0f}% used ({memory.used / GB:.1f} GB of {memory.total / GB:.1f} GB)"

    if memory.percent > limits["warn"]:
        top = ", ".join(top_memory_users())
        status = Status.FAIL if memory.percent > limits["fail"] else Status.WARN
        return CheckResult(name, CATEGORY, status, value,
                           "Memory is nearly full, which makes the PC slow.",
                           fix=f"Close programs that aren't needed. Biggest users: {top}.")
    return CheckResult(name, CATEGORY, Status.PASS, value, "Memory use is normal.")


def top_cpu_process(seconds: float = 2) -> tuple[float, str]:
    """Measure total CPU use over a few seconds and find the busiest program.

    psutil measures CPU *between two calls*, so we:
      1. 'prime' every process (first call always returns 0)
      2. measure the whole system over `seconds`
      3. read each process again to see who used the most
    """
    processes = list(psutil.process_iter(["name"]))
    for proc in processes:
        try:
            proc.cpu_percent(None)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    total = psutil.cpu_percent(interval=seconds)

    busiest_name, busiest_percent = "unknown", 0.0
    cores = psutil.cpu_count() or 1
    for proc in processes:
        try:
            name = proc.info["name"] or "unknown"
            if name in IDLE_PROCESS_NAMES:
                continue
            percent = proc.cpu_percent(None) / cores  # per-process % is per core
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if percent > busiest_percent:
            busiest_name, busiest_percent = name, percent

    return total, f"{busiest_name} ({busiest_percent:.0f}%)"


def check_cpu(config) -> CheckResult:
    """How busy the processor is right now."""
    name = "CPU load"
    limits = config["cpu_used_percent"]

    total, busiest = top_cpu_process()
    value = f"{total:.0f}% used"

    if total > limits["warn"]:
        status = Status.FAIL if total > limits["fail"] else Status.WARN
        return CheckResult(name, CATEGORY, status, value,
                           "The processor is very busy, so programs will be slow.",
                           fix=f"Busiest program: {busiest}. Check it is expected; close or restart it if not.")
    return CheckResult(name, CATEGORY, Status.PASS, value, "Processor load is normal.")


def check_uptime(config) -> CheckResult:
    """Days since the last restart. Long uptimes stop updates finishing and use up memory."""
    name = "Days since restart"
    limits = config["days_since_restart"]

    days = (time.time() - psutil.boot_time()) / 86400
    value = f"{days:.1f} days"

    if days > limits["warn"]:
        status = Status.FAIL if days > limits["fail"] else Status.WARN
        return CheckResult(name, CATEGORY, status, value,
                           "The PC hasn't been restarted for a long time.",
                           fix="Restart the PC to finish updates and free up memory.")
    return CheckResult(name, CATEGORY, Status.PASS, value, "The PC was restarted recently.")
