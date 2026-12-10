"""Stages 3–5: optional, instrumented fingerprint execution for members."""

from backend.job import APK_INFO, STATIC_RESULT, StageResult
from backend.runtime import collector, device
from backend.runtime.options import RuntimeOptions
from backend.runtime.statistics import analyse


def environment_setup(job):
    if job.path("runtime_cancelled.json").exists():
        return StageResult(
            "SKIPPED", "Runtime testing was stopped by the assessment owner."
        )
    options = RuntimeOptions.model_validate(job.read("runtime_options.json") or {})
    if not options.enabled:
        return StageResult(
            "SKIPPED", "Runtime and timing were turned off for this assessment."
        )
    static = job.read(STATIC_RESULT) or {"results": []}
    sb01 = [r["status"] for r in static["results"] if r["rule_id"] == "SB-01"]
    if sb01 and "DETECTED" not in sb01 and "INCONCLUSIVE" not in sb01:
        return StageResult(
            "SKIPPED",
            "No biometric API was found, so there is nothing to test at runtime.",
        )
    info = job.read(APK_INFO) or {}
    if info.get("build_type") == "release_like":
        return StageResult(
            "SKIPPED",
            "This is a release-like build, so it gets static inspection only.",
        )
    status = device.readiness()
    job.write("runtime_readiness.json", status)
    if not status["ready"]:
        reason = " ".join(c["detail"] for c in status["checks"] if c["ok"] is False)
        return StageResult("SKIPPED", reason, "runtime_readiness.json")
    environment = status["device"]
    if info.get("min_sdk") and info["min_sdk"] > environment["api_level"]:
        return StageResult(
            "SKIPPED",
            "The app's minimum Android API exceeds the configured emulator's API level.",
        )
    supported = {environment["abi"]}
    if environment["abi"] == "x86_64":
        supported.add("x86")
    if environment["abi"] == "arm64-v8a":
        supported.add("armeabi-v7a")
    if info.get("native_abis") and not supported.intersection(info["native_abis"]):
        return StageResult(
            "SKIPPED",
            "The APK's native ABIs do not match the emulator. Submit a universal APK or use a matching image.",
        )
    job.write("environment.json", environment)
    return StageResult("SUCCESS", output="environment.json")


def runtime_tests(job):
    if job.path("runtime_cancelled.json").exists():
        return StageResult("SKIPPED", "Runtime testing was stopped by the assessment owner.")
    options = RuntimeOptions.model_validate(job.read("runtime_options.json") or {})

    def progress(value):
        job.write("runtime_progress.json", value)

    try:
        result = collector.collect(job, job.read(APK_INFO) or {}, options, progress)
    except device.SetupError as exc:
        return StageResult("SKIPPED", str(exc), "runtime_result.json")
    job.write("runtime_result.json", result)
    valid = [row for row in result["trials"] if not row["discard_reason"]]
    if not valid:
        return StageResult(
            "SKIPPED",
            result.get("stopped_reason")
            or "No app biometric callback was reached. Check the activity and prompt button.",
            "runtime_result.json",
        )
    partial = result.get("stopped_reason") or any(
        r["discard_reason"] for r in result["trials"]
    )
    return StageResult(
        "PARTIAL" if partial else "SUCCESS",
        result.get("stopped_reason")
        or ("Some trials were discarded; see the trial log." if partial else None),
        "runtime_result.json",
    )


def timing_analysis(job):
    result = analyse(job.read("runtime_result.json") or {})
    job.write("timing_result.json", result)
    if result["state"] == "inconclusive":
        why = (
            "The common app decision method was not configured; callback duration and M1 are descriptive only."
            if not result["decision_endpoint"]
            else "Insufficient M2 data, inconsistent tests, or a difference that did not repeat in both batches."
        )
        return StageResult("PARTIAL", why, "timing_result.json")
    return StageResult(
        "PARTIAL",
        "Timing comparisons completed as uncalibrated observations. Independent-session and device corroboration remain outstanding.",
        "timing_result.json",
    )


def findings(job):
    """Keep observations separate from static candidates and confirmed weaknesses."""
    from backend import config

    runtime, timing = job.read("runtime_result.json"), job.read("timing_result.json")
    found = []
    base = {
        "technique": "dynamic",
        "tool": config.TOOL,
        "tool_version": config.TOOL_VERSION,
        "rule_set_version": config.RULE_SET_VERSION,
        "confidence": "low",
        "validation_level": "Not assessed",
    }
    if runtime and runtime.get("trials"):
        outcomes = {
            c: sum(
                r["outcome"] == c and not r["discard_reason"] for r in runtime["trials"]
            )
            for c in ("success", "failure", "error")
        }
        observed = any(outcomes.values())
        found.append(
            {
                **base,
                "rule_id": "DY-01",
                "title": "Observed biometric callback behaviour",
                "status": "DETECTED" if observed else "INCONCLUSIVE",
                **(
                    {"severity": "INFO"}
                    if observed
                    else {
                        "reason": "No valid app biometric callback was observed in the attempted trials."
                    }
                ),
                "evidence": {
                    "snippet": f"Callbacks (including warm-ups): {outcomes}. Only the recorded route was exercised. No state-handling vulnerability was confirmed."
                },
            }
        )
    if timing:
        difference = timing["state"] == "difference_observed"
        found.append(
            {
                **base,
                "rule_id": "T-02",
                "title": "Between-path M2 timing observation",
                "status": "DETECTED"
                if difference
                else "INCONCLUSIVE"
                if timing["state"] == "inconclusive"
                else "NOT_DETECTED",
                **({"severity": "INFO"} if difference else {}),
                "reason": "An uncalibrated timing observation; this does not establish a vulnerability. See Timing for per-batch statistics and limitations.",
                "evidence": {
                    "measurement": "M2",
                    "details_in_timing_tab": True,
                    "start_event": "App callback entry",
                    "end_event": timing["decision_endpoint"]
                    or "Missing common app decision endpoint",
                    "samples_per_condition": None,
                    "mean_difference_ms": None,
                    "effect_size": None,
                    "p_value": None,
                    "test": "Welch t-test + Mann–Whitney U; Holm correction; per-batch details in Timing",
                },
            }
        )
    return found
