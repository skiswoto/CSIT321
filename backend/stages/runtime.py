"""Stages 3 to 5: environment setup, runtime tests and timing analysis.

These arrive in Session 2 (PRD 7.3, 7.4). Until then each returns SKIPPED
with the most specific reason that applies, so the report states clearly
why no runtime evidence exists.
"""

from backend.job import APK_INFO, STATIC_RESULT, StageResult

NOT_AVAILABLE = "Runtime and timing tests are not available in this version."


def environment_setup(job):
    static = job.read(STATIC_RESULT) or {"results": []}
    sb01 = [r["status"] for r in static["results"] if r["rule_id"] == "SB-01"]
    if sb01 and "DETECTED" not in sb01 and "INCONCLUSIVE" not in sb01:
        return StageResult("SKIPPED", "No biometric API was found, so there is nothing to test at runtime.")

    info = job.read(APK_INFO) or {}
    if info.get("build_type") == "release_like":
        return StageResult("SKIPPED", "This is a release-like build, so it gets static inspection only.")
    return StageResult("SKIPPED", NOT_AVAILABLE)


def runtime_tests(job):
    return StageResult("SKIPPED", NOT_AVAILABLE)


def timing_analysis(job):
    return StageResult("SKIPPED", NOT_AVAILABLE)
