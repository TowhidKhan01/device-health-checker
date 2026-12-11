"""Runs the checks and works out the health score."""

from healthcheck.models import CheckResult, Status

POINTS = {Status.PASS: 100, Status.WARN: 50, Status.FAIL: 0}  # SKIP and ERROR don't score


def category_of(check) -> str:
    """The category a check belongs to, taken from its file name: storage.py -> 'Storage'."""
    return check.__module__.rsplit(".", 1)[-1].title()


def readable_name(check) -> str:
    """'check_disk_space' -> 'Disk space'. Only used when a check crashes before naming itself."""
    return check.__name__.removeprefix("check_").replace("_", " ").capitalize()


def run_checks(checks, config, only: str | None = None) -> list[CheckResult]:
    """Run every check and collect the results.

    A check that crashes becomes an ERROR result, and the other checks still run.
    `only` limits the run to one category, e.g. only="security".
    """
    results = []
    for check in checks:
        if only and category_of(check).lower() != only.lower():
            continue
        try:
            results.append(check(config))
        except Exception as error:  # never let one check stop the whole report
            results.append(CheckResult(
                name=readable_name(check),
                category=category_of(check),
                status=Status.ERROR,
                value="n/a",
                message=f"The check failed: {type(error).__name__}: {error}",
            ))
    return results


def calculate_score(results: list[CheckResult]) -> int | None:
    """Score from 0 to 100. Returns None if no check could be scored.

    PASS = 100 points, WARN = 50, FAIL = 0, each multiplied by the check's weight.
    Score = total points / (100 x total weight of scored checks) x 100
    """
    scored = [r for r in results if r.status in POINTS]
    if not scored:
        return None
    total_points = sum(POINTS[r.status] * r.weight for r in scored)
    total_weight = sum(r.weight for r in scored)
    return round(total_points / (100 * total_weight) * 100)


def rating_for(score: int | None) -> str:
    """Turn a score into a rating people understand."""
    if score is None:
        return "No data"
    if score >= 85:
        return "Healthy"
    if score >= 60:
        return "Needs attention"
    return "Action required"


def top_fixes(results: list[CheckResult]) -> list[CheckResult]:
    """Results that need fixing: FAIL first, then WARN."""
    failed = [r for r in results if r.status == Status.FAIL and r.fix]
    warned = [r for r in results if r.status == Status.WARN and r.fix]
    return failed + warned
