"""All the health checks.

ALL_CHECKS is the list the runner goes through. To add a check, write the
function in the right category file and add it to this list.
"""

from healthcheck.checks.hardware import check_battery
from healthcheck.checks.network import check_internet, check_latency
from healthcheck.checks.performance import check_cpu, check_memory, check_uptime
from healthcheck.checks.security import (
    check_bitlocker,
    check_defender,
    check_firewall,
    check_windows_updates,
    check_windows_version,
)
from healthcheck.checks.storage import check_disk_space

ALL_CHECKS = [
    check_disk_space,
    check_memory,
    check_cpu,
    check_uptime,
    check_defender,
    check_firewall,
    check_windows_updates,
    check_bitlocker,
    check_windows_version,
    check_internet,
    check_latency,
    check_battery,
]
