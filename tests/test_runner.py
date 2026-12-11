"""The runner (never crash), the score maths and the ratings."""

import pytest

from healthcheck.models import CheckResult, Status
from healthcheck.runner import calculate_score, rating_for, run_checks, top_fixes


def result(status, weight=1, fix="do something"):
    return CheckResult("Test", "Storage", status, "x", "y", fix=fix, weight=weight)


# ---------------------------------------------------------------- score
def test_all_pass_is_100():
    assert calculate_score([result(Status.PASS), result(Status.PASS, weight=2)]) == 100


def test_score_worked_example():
    # PASS (w1) = 100, WARN (w1) = 50, FAIL (w2) = 0  ->  150 / (100 x 4) x 100 = 37.5 -> 38
    results = [result(Status.PASS), result(Status.WARN), result(Status.FAIL, weight=2)]
    assert calculate_score(results) == 38


def test_skip_and_error_are_left_out():
    results = [result(Status.PASS), result(Status.SKIP, weight=2), result(Status.ERROR)]
    assert calculate_score(results) == 100


def test_no_scored_checks_gives_none():
    assert calculate_score([result(Status.SKIP)]) is None
    assert rating_for(None) == "No data"


@pytest.mark.parametrize("score, rating", [
    (100, "Healthy"), (85, "Healthy"), (84, "Needs attention"), (60, "Needs attention"), (59, "Action required"),
])
def test_ratings(score, rating):
    assert rating_for(score) == rating


# ---------------------------------------------------------------- runner
def check_ok(config):
    return result(Status.PASS)


def check_that_crashes(config):
    raise RuntimeError("boom")


def test_crashing_check_becomes_error_and_others_still_run():
    results = run_checks([check_that_crashes, check_ok], config={})
    assert [r.status for r in results] == [Status.ERROR, Status.PASS]
    assert "boom" in results[0].message


def test_only_runs_one_category(monkeypatch, config):
    from healthcheck.checks import ALL_CHECKS, security

    # Pretend not to be Windows so the security checks return SKIP quickly
    # instead of calling PowerShell
    monkeypatch.setattr(security, "is_windows", lambda: False)
    results = run_checks(ALL_CHECKS, config, only="security")
    assert len(results) == 5
    assert {r.category for r in results} == {"Security"}


def test_top_fixes_lists_fail_before_warn():
    warn = CheckResult("A", "Storage", Status.WARN, "x", "y", fix="fix A")
    fail = CheckResult("B", "Storage", Status.FAIL, "x", "y", fix="fix B")
    ok = CheckResult("C", "Storage", Status.PASS, "x", "y")
    assert [r.name for r in top_fixes([warn, ok, fail])] == ["B", "A"]
