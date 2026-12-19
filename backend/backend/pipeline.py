"""The orchestrator: runs a job's seven stages in order (PRD 6.1, 7.1).

Rules (PRD 5.1.3, 5.1.5, 7.6; DECISIONS T17):
- A stage runs only if every stage it needs ended SUCCESS or PARTIAL.
  Otherwise it is SKIPPED with a reason, and the job carries on.
- Stages 6 (findings) and 7 (report) need nothing, so they always run and
  the developer always gets a report.
- A stage that raises an error ends FAILED; the job still carries on.
"""

import logging

from backend import config, store
from backend.job import Job
from backend.stages import findings, report, runtime, static, submit

log = logging.getLogger(__name__)

# (name, function, the stages it needs)
STAGES = [
    ("submit_and_validate", submit.run, []),
    ("static_inspection", static.run, ["submit_and_validate"]),
    ("environment_setup", runtime.environment_setup, ["static_inspection"]),
    ("runtime_tests", runtime.runtime_tests, ["environment_setup"]),
    ("timing_analysis", runtime.timing_analysis, ["runtime_tests"]),
    ("findings", findings.run, []),
    ("report", report.run, []),
]
STAGE_NAMES = [name for name, _run, _needs in STAGES]

LABELS = {
    "submit_and_validate": "submit and validate",
    "static_inspection": "static inspection",
    "environment_setup": "environment setup",
    "runtime_tests": "runtime tests",
}


def job_for(job_id):
    return Job(job_id, config.JOBS_DIR / job_id)


def skip_reason(needs, ended):
    """Why a stage cannot run, or None if it can.

    A stage after a SKIPPED one gives the same reason, so the report can show
    stages 3 to 5 as one limitation.
    """
    for name in needs:
        state, reason = ended[name]
        if state == "SKIPPED":
            return reason
        if state == "FAILED":
            return f"Not run because {LABELS[name]} failed."
    return None


def final_status(ended):
    states = [state for state, _reason in ended.values()]
    if "FAILED" in states:
        return "FAILED"
    if "SKIPPED" in states or "PARTIAL" in states:
        return "PARTIAL"
    return "SUCCESS"


def run_job(job_id, stages=STAGES):
    """Run every stage of one job and record each state as it changes."""
    job = job_for(job_id)
    store.set_job_status(job_id, "RUNNING")
    ended = {}  # stage name -> (state, reason)
    access_role = store.get_job(job_id).get("access_role", "registered")

    for name, run, needs in stages:
        reason = (
            "The free plan includes static analysis only. Sign in for the full analysis plan."
            if access_role == "guest"
            and name in ("environment_setup", "runtime_tests", "timing_analysis")
            else skip_reason(needs, ended)
        )
        if reason:
            store.finish_stage(job_id, name, "SKIPPED", reason)
            ended[name] = ("SKIPPED", reason)
            continue

        store.start_stage(job_id, name)
        try:
            result = run(job)
        except Exception:
            log.exception("Stage %s failed for job %s", name, job_id)
            result_state, result_reason = (
                "FAILED",
                "An internal error stopped this stage.",
            )
        else:
            result_state, result_reason = result.state, result.reason
        store.finish_stage(job_id, name, result_state, result_reason)
        ended[name] = (result_state, result_reason)

    status = final_status(ended)
    failed = [reason for state, reason in ended.values() if state == "FAILED"]
    store.start_report_retention(job_id, access_role)
    store.set_job_status(job_id, status, failed[0] if failed else None)
    return status
