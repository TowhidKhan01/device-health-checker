"""The data model shared by every part of the tool.

Every check returns a CheckResult. Because all checks give back the same
shape, the runner, the score and the reports can treat them all the same way.
"""

from dataclasses import dataclass
from enum import Enum


class Status(str, Enum):
    """The result of one check.

    It inherits from str so a status can be written straight to JSON
    and compared with plain text, e.g. Status.PASS == "PASS" is True.
    """

    PASS = "PASS"    # all good
    WARN = "WARN"    # worth fixing soon
    FAIL = "FAIL"    # likely cause of problems, fix now
    SKIP = "SKIP"    # not relevant here (wrong OS, no battery, needs admin)
    ERROR = "ERROR"  # the check itself went wrong


@dataclass
class CheckResult:
    """What one check found."""

    name: str         # e.g. "Free disk space"
    category: str     # Storage | Performance | Security | Network | Hardware
    status: Status
    value: str        # what was found, e.g. "12% free (28 GB of 237 GB)"
    message: str      # one plain-English sentence
    fix: str = ""     # Level 1 fix suggestion (empty when PASS)
    weight: int = 1   # how much it counts in the score (Security checks = 2)
