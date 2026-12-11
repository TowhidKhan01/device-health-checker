"""Loads the WARN/FAIL limits from config/thresholds.json.

Keeping the numbers in a JSON file (not in the code) means a team can
change them without editing Python.
"""

import json
from pathlib import Path

# config/thresholds.json sits one folder above this package:
# device-health-checker/healthcheck/config.py -> device-health-checker/config/
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "thresholds.json"


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> dict:
    """Read the thresholds file and return it as a dictionary.

    Example: load_config()["disk_free_percent"]["warn"] -> 15
    """
    with open(path, encoding="utf-8") as file:
        return json.load(file)
