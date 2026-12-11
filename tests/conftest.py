"""Shared test setup. pytest loads this file automatically."""

from collections import namedtuple

import pytest

from healthcheck.config import load_config


@pytest.fixture
def config():
    """The real thresholds.json, so tests check the limits the tool actually uses."""
    return load_config()


# Simple stand-ins for the objects psutil returns
DiskUsage = namedtuple("DiskUsage", "total used free percent")
Memory = namedtuple("Memory", "total used percent")
