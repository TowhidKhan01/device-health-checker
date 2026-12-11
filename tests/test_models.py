"""Quick tests that the data model and config load as expected."""

from healthcheck.config import load_config
from healthcheck.models import CheckResult, Status


def test_status_is_plain_text():
    # Status inherits from str, so it compares equal to its text
    assert Status.PASS == "PASS"


def test_check_result_defaults():
    result = CheckResult("Free disk space", "Storage", Status.PASS, "50% free", "Plenty of space.")
    assert result.fix == ""
    assert result.weight == 1


def test_config_loads_thresholds():
    config = load_config()
    assert config["disk_free_percent"]["warn"] == 15
    assert config["disk_free_percent"]["fail"] == 5
