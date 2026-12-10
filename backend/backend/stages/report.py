"""Stage 7, report (PRD 5.1.4 report-level fields, 7.5).

Writes report.json: the app's details, analysis limits, findings, summary
counts and the fix templates the findings use. The API adds the live job
status and stage list when the report is requested, so the report and the
progress view always agree.
"""

from backend import config, store
from backend.job import APK_INFO, FINDINGS, REPORT, STATIC_RESULT, StageResult

SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
STATUSES = ["DETECTED", "NOT_DETECTED", "INCONCLUSIVE", "NEEDS_DYNAMIC_CONFIRMATION", "NOT_APPLICABLE"]
TECHNIQUES = ["static", "dynamic", "inferred"]


def run(job):
    info = job.read(APK_INFO) or {}
    static = job.read(STATIC_RESULT)
    found = job.read(FINDINGS) or {"findings": [], "remediations": {}}

    apk = {key: info.get(key) for key in ("sha256", "input_type", "package", "version_name", "min_sdk", "target_sdk")}
    if info.get("source_sha256"):
        apk["source_sha256"] = info["source_sha256"]

    report = {
        "schema_version": config.SCHEMA_VERSION,
        "job_id": job.job_id,
        "created_at": store.get_job(job.job_id)["created_at"],
        "consent_confirmed": True,  # no job exists without the declaration (validation.py)
        "apk": apk,
        "build_type": info.get("build_type"),
        "environment": job.read("environment.json"),
        "runtime": job.read("runtime_result.json"),
        "timing": job.read("timing_result.json"),
        "analysis_limits": static["analysis_limits"] if static else None,
        "findings": found["findings"],
        "summary": summary(found["findings"]),
        "remediations": found["remediations"],
    }
    return StageResult("SUCCESS", output=job.write(REPORT, report))


def summary(findings):
    """Counts by severity (DETECTED only), status and technique (FR-FND-10)."""
    counts = {
        "by_severity": dict.fromkeys(SEVERITIES, 0),
        "by_status": dict.fromkeys(STATUSES, 0),
        "by_technique": dict.fromkeys(TECHNIQUES, 0),
    }
    for f in findings:
        counts["by_status"][f["status"]] += 1
        counts["by_technique"][f["technique"]] += 1
        if f["status"] == "DETECTED" and f.get("severity"):
            counts["by_severity"][f["severity"]] += 1
    return counts
