"""Observe app callbacks while driving the emulator's fingerprint sensor."""

import logging
import os
import platform
import queue
import random
import re
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from backend import config
from backend.runtime.device import Emulator, SetupError

LIMITATION = (
    "Emulator timing is not hardware sensor timing; instrumentation changes timing. "
    "M1 also includes host/ADB sensor-readiness polling and stimulus delivery; it is descriptive only. "
    "Only the recorded fingerprint route is exercised. Face, physical-device testing, "
    "AI navigation, cryptographic-use tracing and runtime vulnerability confirmation are not performed. "
    "The two batches restart the app but share a running emulator; they do not establish independent-device replication."
)
_device_lock = threading.Lock()
log = logging.getLogger(__name__)
# Android 14 ranchu Storage::authenticate sets nextAttempt to now + 500 ms
# after even one nonmatch. A started scheduler client does not expose this
# HAL backoff. Wait after receiving the failed callback, outside M2; never
# reset lockout or inject an authentication result to work around it.
RECOVERY_PAUSE_SECONDS = 1.0


def identifier(value):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.$]*", value or ""):
        raise SetupError("The APK package or activity identifier is unsupported.")
    return value


def interval(start, end):
    try:
        delta = int(end) - int(start)
        return delta / 1_000_000 if delta >= 0 else None
    except (TypeError, ValueError):
        return None


def measurement(events, expected, warmup, session, index):
    """A missing event is null. Never convert absent or failed samples to zero."""
    observed = next((e for e in events if e.get("kind") == "measurement"), None)
    row = {
        "session": session,
        "index": index,
        "condition": expected,
        "warmup": warmup,
        "outcome": None,
        "m1_ms": None,
        "m2_ms": None,
        "callback_ms": None,
        "discard_reason": None,
        "recovery": "not_required",
        "events": events,
    }
    if any(e.get("kind") == "recovery_started" for e in events):
        row["recovery"] = (
            "verified"
            if any(e.get("kind") == "recovery_verified" for e in events)
            else "unverified"
        )
    if observed is None:
        failure = next(
            (
                e.get("detail")
                for e in events
                if e.get("kind") in ("runtime_stop", "probe_error", "transport_error")
            ),
            None,
        )
        row["discard_reason"] = (
            failure or "No app callback measurement arrived (prompt, crash or timeout)."
        )
        return row
    row["outcome"] = observed.get("outcome")
    if row["outcome"] != expected or observed.get("handler_threw"):
        row["discard_reason"] = (
            "Unexpected callback or callback handler threw; excluded from timing."
        )
        return row
    decision = observed.get("decision_ns")
    if decision is None:
        event = next(
            (
                e
                for e in events
                if e.get("kind") == "decision"
                and e.get("attempt") == observed.get("attempt")
            ),
            {},
        )
        decision = event.get("decision_ns")
    row.update(
        m1_ms=interval(observed.get("auth_ns"), observed.get("callback_ns")),
        m2_ms=interval(observed.get("callback_ns"), decision),
        callback_ms=interval(
            observed.get("callback_ns"), observed.get("callback_return_ns")
        ),
    )
    if row["m1_ms"] is None or row["callback_ms"] is None:
        row["discard_reason"] = "Missing or invalid process-clock timestamps."
    return row


class TrialStopped(Exception):
    """A diagnosed state requires operator intervention before more touches."""


class Trial:
    def __init__(self, emulator, remote, package, activity, options):
        self.emulator, self.remote = emulator, remote
        self.package, self.activity, self.options = package, activity, options
        self.user_id = emulator.current_user()

    def run(self, condition):
        events, inbox = [], queue.Queue()
        session = script = pid = None

        def receive(message, _data):
            if message["type"] == "send" and isinstance(message.get("payload"), dict):
                inbox.put(message["payload"])
            elif message["type"] == "error":
                inbox.put(
                    {
                        "kind": "probe_error",
                        "detail": "Probe error: "
                        + str(
                            message.get(
                                "description", "The instrumentation script failed."
                            )
                        )[:300],
                    }
                )

        def drain(wait):
            try:
                event = inbox.get(timeout=wait)
                events.append(event)
                return event
            except queue.Empty:
                return None

        def stop(code, detail, phase):
            events.append(
                {"kind": "runtime_stop", "code": code, "detail": detail, "phase": phase}
            )
            raise TrialStopped

        def check_lockout(state, phase):
            for key, name in (
                ("permanent_lockout", "permanent"),
                ("timed_lockout", "timed"),
            ):
                if state[key]:
                    events.append({"kind": "sensor_state", "phase": phase, **state})
                    stop(
                        "biometric_" + name + "_lockout",
                        "Android reports "
                        + name
                        + " biometric lockout. Unlock Android with its screen-lock credential before another assessment.",
                        phase,
                    )

        def wait_sensor(phase, deadline):
            checked_ui = False
            began = time.monotonic()
            state = None
            while time.monotonic() < deadline:
                event = drain(0)
                if event and event["kind"] in (
                    "measurement",
                    "recovery_callback",
                    "probe_error",
                ):
                    return False
                state = self.emulator.fingerprint_state(self.package, self.user_id)
                check_lockout(state, phase)
                if state["authentication_active"]:
                    events.append({"kind": "sensor_state", "phase": phase, **state})
                    return True
                if not checked_ui and time.monotonic() - began > 1.5:
                    checked_ui = True
                    if self.emulator.credential_visible():
                        stop(
                            "credential_fallback",
                            "Android is showing a system PIN/password screen instead of fingerprint authentication. No further touches were sent.",
                            phase,
                        )
                time.sleep(0.15)
            if state:
                events.append({"kind": "sensor_state", "phase": phase, **state})
            stop(
                "sensor_not_ready",
                "The target app's fingerprint authentication client was not observed in a started state. Check its prompt route and Android lockout state; unsupported scheduler formats also stop here.",
                phase,
            )

        def pulse(enrolled, phase):
            self.emulator.release_finger()
            try:
                finger = self.emulator.fingerprint(enrolled)
                events.append(
                    {
                        "kind": "stimulus",
                        "phase": phase,
                        "finger_id": finger,
                        "acknowledged": True,
                        "host_monotonic_ns": str(time.monotonic_ns()),
                    }
                )
                time.sleep(0.1)
            finally:
                self.emulator.release_finger()

        def recover():
            script.exports_sync.beginrecovery()
            events.append({"kind": "recovery_started"})
            deadline = time.monotonic() + config.RUNTIME_TRIAL_TIMEOUT
            self.emulator.release_finger()
            events.append(
                {
                    "kind": "recovery_wait",
                    "duration_ms": RECOVERY_PAUSE_SECONDS * 1000,
                    "reason": "Allow the Android 14 emulator's post-nonmatch backoff to pass before an enrolled touch. Outside the measured interval.",
                }
            )
            time.sleep(RECOVERY_PAUSE_SECONDS)
            if wait_sensor("recovery", deadline):
                pulse(True, "recovery")
            while time.monotonic() < deadline:
                observed = next(
                    (e for e in events if e["kind"] == "recovery_callback"), None
                )
                if observed:
                    if observed.get("outcome") == "success" and not observed.get(
                        "handler_threw"
                    ):
                        events.append({"kind": "recovery_verified"})
                        return
                    stop(
                        "recovery_failed",
                        "The enrolled recovery finger did not produce a successful app callback. Collection stopped to avoid accumulating nonmatches.",
                        "recovery",
                    )
                state = self.emulator.fingerprint_state(self.package, self.user_id)
                check_lockout(state, "recovery")
                drain(0.1)
            if self.emulator.credential_visible():
                stop(
                    "credential_fallback",
                    "Android switched to its credential screen during recovery. Unlock Android before another assessment.",
                    "recovery",
                )
            stop(
                "recovery_timeout",
                "No successful enrolled-finger recovery callback was observed. Collection stopped; the primary failed callback was kept separately.",
                "recovery",
            )

        try:
            self.emulator.shell("am", "force-stop", self.package)
            self.emulator.release_finger()
            initial = self.emulator.fingerprint_state(self.package, self.user_id)
            check_lockout(initial, "before_launch")
            pid = self.remote.spawn([self.package])
            session = self.remote.attach(pid)
            script = session.create_script(
                Path(__file__).with_name("probe.bundle.js").read_text(encoding="utf-8")
            )
            script.on("message", receive)
            script.load()
            script.exports_sync.configure(
                {"package": self.package, **self.options.model_dump()}
            )
            self.remote.resume(pid)
            deadline = time.monotonic() + config.RUNTIME_TRIAL_TIMEOUT
            tapped = launched = stimulated = False
            while time.monotonic() < deadline:
                event = drain(0.1)
                if any(e["kind"] == "probe_error" for e in events):
                    break
                if event and event["kind"] == "ready" and not launched:
                    launched = True
                    if self.options.prompt_activity:
                        self.emulator.shell(
                            "am", "start", "-n", f"{self.package}/{self.activity}"
                        )
                if (
                    launched
                    and self.options.prompt_button
                    and not tapped
                    and not stimulated
                ):
                    if not any(e["kind"] == "authenticate" for e in events):
                        time.sleep(0.4)
                        self.emulator.tap_label(
                            self.options.prompt_button, self.package
                        )
                    tapped = True
                observed = next((e for e in events if e["kind"] == "measurement"), None)
                if observed:
                    if observed.get("error_code") in (7, 9):
                        stop(
                            "callback_lockout",
                            "The app received biometric lockout error "
                            + str(observed["error_code"])
                            + ". Unlock Android before another assessment.",
                            "primary",
                        )
                    if (
                        self.options.decision_class
                        and observed.get("decision_ns") is None
                    ):
                        until = min(deadline, time.monotonic() + 2)
                        while time.monotonic() < until:
                            if any(e["kind"] == "decision" for e in events):
                                break
                            drain(0.1)
                    if condition == "failure" and observed.get("outcome") == "failure":
                        recover()
                    elif condition == "failure":
                        stop(
                            "nonmatch_not_observed",
                            "The configured unenrolled finger did not produce a nonmatch callback. Check the finger IDs and app route before another assessment.",
                            "primary",
                        )
                    elif (
                        condition == "success" and observed.get("outcome") != "success"
                    ):
                        stop(
                            "enrolled_finger_rejected",
                            "The configured enrolled finger did not produce success. Verify its enrollment before another assessment.",
                            "primary",
                        )
                    break
                if (
                    not stimulated
                    and any(e["kind"] == "authenticate" for e in events)
                    and wait_sensor("primary", deadline)
                ):
                    if condition == "error":
                        self.emulator.shell("input", "keyevent", "4")
                        events.append(
                            {
                                "kind": "stimulus",
                                "phase": "primary",
                                "action": "cancel",
                            }
                        )
                    else:
                        pulse(condition == "success", "primary")
                    stimulated = True
            else:
                if self.emulator.credential_visible():
                    stop(
                        "credential_fallback",
                        "Android is showing a system credential screen. No fingerprint result was assumed.",
                        "primary",
                    )
                stop(
                    "callback_timeout",
                    "No app callback arrived before the trial deadline. Check prompt navigation and sensor state.",
                    "primary",
                )
        except TrialStopped:
            pass  # The precise reason is already in runtime_stop evidence.
        except SetupError as exc:
            events.append({"kind": "transport_error", "detail": str(exc)})
        except Exception:  # noqa: BLE001 - Frida failures vary across platforms
            events.append(
                {
                    "kind": "transport_error",
                    "detail": "Frida spawn/attach failed or the target process exited.",
                }
            )
        finally:
            if script:
                try:
                    script.unload()
                except Exception as exc:  # noqa: BLE001 - cleanup after process exit
                    log.debug("Probe already unloaded: %s", exc)
            if session:
                try:
                    session.detach()
                except Exception as exc:  # noqa: BLE001 - cleanup after process exit
                    log.debug("Probe session already detached: %s", exc)
            if pid is not None:
                try:
                    self.remote.kill(pid)
                except Exception as exc:  # noqa: BLE001 - cleanup after process exit
                    log.debug("Test process already stopped: %s", exc)
            try:
                self.emulator.release_finger()
                self.emulator.shell("am", "force-stop", self.package, check=False)
            except SetupError as exc:
                events.append({"kind": "cleanup_error", "detail": str(exc)})
        return events


def collect(job, info, options, progress):
    import frida

    package = identifier(info.get("package"))
    if not _device_lock.acquire(blocking=False):
        raise SetupError("The dedicated emulator is busy with another assessment.")
    emulator = None
    installed = False
    result = {
        "trials": [],
        "validation_checks": [],
        "options": options.model_dump(),
        "seed": random.SystemRandom().randrange(2**32),
        "started_at": datetime.now(UTC).isoformat(),
        "limitations": [LIMITATION],
        "coverage": {
            "fingerprint_callbacks": False,
            "face": False,
            "DY-02": False,
            "DY-03": False,
        },
        "session_design": "App restart batches on the same emulator, without a snapshot reset. Separate enrolled-finger checks and recovery callbacks are excluded from timing summaries.",
        "host": {"system": platform.system(), "cpu_count": os.cpu_count()},
        "cleanup": None,
    }
    try:
        emulator = Emulator()
        # Protect emulator apps/data not installed by this job.
        existing = emulator.shell("pm", "path", package, check=False)
        if "package:" in existing:
            raise SetupError(
                "This app is already installed on the test emulator. Uninstall it there first, or use a clean dedicated emulator."
            )
        remote = frida.get_device(emulator.serial, timeout=3)
        install = emulator.run("install", "-t", str(job.path("app.apk")), timeout=90)
        result["install_result"] = install[:500]
        if "Success" not in install:
            raise SetupError(f"APK installation failed: {install[:300]}")
        installed = True
        activity = options.prompt_activity or info.get("launcher_activity") or ""
        if activity.startswith("."):
            activity = package + activity
        identifier(activity)
        if activity not in info.get("activities", [info.get("launcher_activity")]):
            raise SetupError(
                "The prompt activity must be declared in the uploaded APK's manifest."
            )
        result["route"] = {
            "activity": activity,
            "button": options.prompt_button or None,
            "mode": "explicit activity" if options.prompt_activity else "launcher",
            "failure_recovery": "After each nonmatch, lift the finger, wait one second for the emulator's post-nonmatch backoff, and require an observed enrolled-finger success callback. Recovery and its wait are excluded from timing samples; unverified recovery stops collection.",
        }
        trial = Trial(emulator, remote, package, activity, options)
        rng = random.Random(result["seed"])
        conditions = ["success", "failure"] + (
            ["error"] if options.include_error else []
        )
        total = (
            options.sessions
            * len(conditions)
            * (options.trials_per_condition + options.warmup_trials)
        )
        started = time.monotonic()
        consecutive_invalid = 0
        for session in range(1, options.sessions + 1):
            if job.path("runtime_cancelled.json").exists():
                result["stopped_reason"] = (
                    "Stopped by the assessment owner before the next batch."
                )
                return result
            progress(
                {
                    "completed": len(result["trials"]),
                    "total": total,
                    "session": session,
                    "condition": "validation",
                    "message": "Verifying the enrolled finger before this batch",
                }
            )
            validation_events = trial.run("success")
            validation = measurement(validation_events, "success", True, session, 0)
            result["validation_checks"].append(validation)
            stop_event = next(
                (e for e in validation_events if e.get("kind") == "runtime_stop"), None
            )
            if validation["discard_reason"] or stop_event:
                result["stopped_reason"] = "Enrolled-finger check failed: " + (
                    stop_event["detail"] if stop_event else validation["discard_reason"]
                )
                return result
            # Fixed counts, order and warm-up policy are recorded before collection.
            warmups = [c for c in conditions for _ in range(options.warmup_trials)]
            kept = [c for c in conditions for _ in range(options.trials_per_condition)]
            rng.shuffle(warmups)
            rng.shuffle(kept)
            for index, (condition, warmup) in enumerate(
                [(c, True) for c in warmups] + [(c, False) for c in kept], 1
            ):
                if job.path("runtime_cancelled.json").exists():
                    result["stopped_reason"] = (
                        "Stopped by the assessment owner. Available measurements and the static report were kept."
                    )
                    return result
                if time.monotonic() - started > config.RUNTIME_JOB_TIMEOUT:
                    result["stopped_reason"] = "The runtime job reached its time limit."
                    return result
                progress(
                    {
                        "completed": len(result["trials"]),
                        "total": total,
                        "session": session,
                        "condition": condition,
                        "message": "Warming up"
                        if warmup
                        else "Collecting fingerprint callbacks",
                    }
                )
                events = trial.run(condition)
                row = measurement(events, condition, warmup, session, index)
                result["trials"].append(row)
                if not row["discard_reason"]:
                    result["coverage"]["fingerprint_callbacks"] = True
                job.write("runtime_result.json", result)
                consecutive_invalid = (
                    consecutive_invalid + 1 if row["discard_reason"] else 0
                )
                error_codes = [
                    e.get("error_code")
                    for e in events
                    if e.get("kind") == "measurement"
                ]
                stop_event = next(
                    (e for e in events if e.get("kind") == "runtime_stop"), None
                )
                if stop_event or any(code in (7, 9) for code in error_codes):
                    result["stopped_reason"] = (
                        stop_event["detail"]
                        if stop_event
                        else "The app reported biometric lockout. Unlock Android before another assessment."
                    )
                    return result
                if consecutive_invalid >= 3:
                    result["stopped_reason"] = (
                        "Three consecutive invalid trials. Last reason: "
                        + row["discard_reason"]
                    )
                    return result
        return result
    finally:
        if emulator:
            if installed:
                try:
                    emulator.shell("am", "force-stop", package, check=False)
                    result["cleanup"] = emulator.run(
                        "uninstall", package, check=False, timeout=30
                    )
                except SetupError:
                    result["cleanup"] = (
                        "Cleanup failed; uninstall the test app manually on the emulator."
                    )
            try:
                emulator.shell("rm", "-f", "/sdcard/touchstone-window.xml", check=False)
            except SetupError:
                pass
        try:
            progress(
                {
                    "completed": len(result["trials"]),
                    "total": locals().get("total", 0),
                    "message": result.get("stopped_reason")
                    or "Runtime collection finished",
                }
            )
            job.write("runtime_result.json", result)
        finally:
            _device_lock.release()
