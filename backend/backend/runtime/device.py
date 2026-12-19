"""ADB transport restricted to the operator's dedicated emulator.

The server never starts AVDs, roots devices, downloads binaries or connects
to physical phones on behalf of an upload. An operator prepares the emulator.
"""

import importlib.metadata
import os
import re
import shlex
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from backend import config


class SetupError(Exception):
    pass


def fingerprint_state(raw, package, user_id):
    """Read current AOSP scheduler state, never historical lockout counters.

    Android 14 BiometricSchedulerOperation uses State: 2 for a started client.
    Unknown dump formats do not count as a ready authentication sensor.
    """
    states = re.findall(rf"^UserId={user_id},.*$", raw, flags=re.MULTILINE)
    flags = " ".join(states)
    permanent = re.findall(r"permanentLockout=(true|false)", flags)
    timed = re.findall(r"timedLockout=(true|false)", flags)
    operations = re.findall(r"^Current operation: (.+)$", raw, flags=re.MULTILINE)
    active = any(
        "FingerprintAuthenticationClient" in op
        and re.search(rf"\bowner={re.escape(package)}(?:,|\}})", op)
        and re.search(rf"\buserId={user_id}\}}", op)
        and re.search(r", State: 2\s*$", op)
        for op in operations
    )
    return {
        "user_id": user_id,
        "permanent_lockout": "true" in permanent if permanent else None,
        "timed_lockout": "true" in timed if timed else None,
        "authentication_active": active,
        "scheduler_recognized": bool(operations),
    }


def credential_screen(raw):
    """Inspect system field attributes only; never return field contents."""
    try:
        root = ET.fromstring(raw[raw.index("<?xml") :])
    except (ValueError, ET.ParseError):
        return False
    for node in root.iter("node"):
        if node.get("package") not in (
            "com.android.systemui",
            "com.android.settings",
            "android",
        ):
            continue
        resource = node.get("resource-id", "").rsplit("/", 1)[-1].lower()
        if node.get("password") == "true" or resource in (
            "passwordentry",
            "pinentry",
            "lockpatternview",
            "lockpassword",
            "biometric_prompt_credential_password",
            "biometric_prompt_credential_pattern_view",
        ):
            return True
    return False


def adb_path():
    explicit = os.environ.get("TOUCHSTONE_ADB", "")
    if explicit:
        return explicit if Path(explicit).is_file() else None
    found = shutil.which("adb")
    if found:
        return found
    for name in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        root = os.environ.get(name)
        if root:
            candidate = (
                Path(root)
                / "platform-tools"
                / ("adb.exe" if os.name == "nt" else "adb")
            )
            if candidate.is_file():
                return str(candidate)
    return None


class Emulator:
    def __init__(self):
        self.adb = adb_path()
        self.serial = os.environ.get("TOUCHSTONE_EMULATOR_SERIAL", "")
        if not self.adb:
            raise SetupError(
                "ADB was not found. Install Android SDK Platform-Tools and set TOUCHSTONE_ADB."
            )
        if not re.fullmatch(r"emulator-\d{4,5}", self.serial):
            raise SetupError(
                "Set TOUCHSTONE_EMULATOR_SERIAL to your dedicated emulator, for example emulator-5554."
            )

    def run(self, *args, timeout=15, check=True):
        try:
            result = subprocess.run(
                [self.adb, "-s", self.serial, *map(str, args)],
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding="utf-8",
                errors="replace",
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired as exc:
            raise SetupError(
                f"Emulator command timed out after {timeout} seconds."
            ) from exc
        except OSError as exc:
            raise SetupError(
                "ADB could not start. Check the Platform-Tools installation."
            ) from exc
        output = (result.stdout + result.stderr).strip()
        if check and result.returncode:
            raise SetupError(f"ADB command failed: {output[:500]}")
        return output

    def shell(self, *args, **kwargs):
        # adb shell has its own remote shell even without shell=True. Only
        # validated identifiers, integers and fixed command words reach here.
        return self.run("shell", *(shlex.quote(str(arg)) for arg in args), **kwargs)

    def tap_label(self, label, package):
        self.shell("uiautomator", "dump", "/sdcard/touchstone-window.xml")
        raw = self.shell("cat", "/sdcard/touchstone-window.xml")
        try:
            root = ET.fromstring(raw[raw.index("<?xml") :])
        except (ValueError, ET.ParseError) as exc:
            raise SetupError("The app's screen layout could not be read.") from exc
        for node in root.iter("node"):
            # Never tap system UI or another package. A label is parsed locally,
            # never interpolated into an adb shell command.
            text = node.get("text", "") or node.get("content-desc", "")
            if node.get("package") == package and text.casefold() == label.casefold():
                match = re.fullmatch(
                    r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds", "")
                )
                if match:
                    left, top, right, bottom = map(int, match.groups())
                    self.shell("input", "tap", (left + right) // 2, (top + bottom) // 2)
                    return
        raise SetupError(
            f"Prompt button '{label}' was not found in the app. Check its exact visible label."
        )

    def fingerprint(self, enrolled):
        name = (
            "TOUCHSTONE_ENROLLED_FINGER" if enrolled else "TOUCHSTONE_UNENROLLED_FINGER"
        )
        value = os.environ.get(name, "1" if enrolled else "9999")
        if not re.fullmatch(r"\d{1,5}", value):
            raise SetupError(f"{name} must be a numeric fingerprint ID.")
        other = os.environ.get("TOUCHSTONE_UNENROLLED_FINGER", "9999")
        if enrolled and value == other:
            raise SetupError("Enrolled and unenrolled fingerprint IDs must differ.")
        self.finger_command("touch", value)
        return value

    def finger_command(self, *args):
        output = self.run("emu", "finger", *args)
        if "KO:" in output or not re.search(r"^OK\s*$", output, re.MULTILINE):
            raise SetupError(
                "The emulator did not acknowledge the fingerprint command."
            )

    def release_finger(self):
        # 'remove' lifts the simulated finger; it does not delete enrollment.
        self.finger_command("remove")

    def current_user(self):
        value = self.shell("am", "get-current-user")
        if not re.fullmatch(r"\d+", value):
            raise SetupError("The active Android user could not be verified.")
        return int(value)

    def fingerprint_state(self, package, user_id):
        return fingerprint_state(self.shell("dumpsys", "fingerprint"), package, user_id)

    def credential_visible(self):
        self.shell("uiautomator", "dump", "/sdcard/touchstone-window.xml")
        return credential_screen(self.shell("cat", "/sdcard/touchstone-window.xml"))


def readiness():
    checks = []
    body = {
        "ready": False,
        "checks": checks,
        "minimum_samples": config.TIMING_MIN_SAMPLES,
        "frida_version": None,
        "device": None,
    }
    enabled = os.environ.get("TOUCHSTONE_RUNTIME_ENABLED", "").lower() in ("1", "true")
    checks.append(
        {
            "name": "Runtime service",
            "ok": enabled,
            "detail": "Enabled"
            if enabled
            else "Set TOUCHSTONE_RUNTIME_ENABLED=1 on the backend, then restart it.",
        }
    )
    if not enabled:
        return body
    try:
        import frida

        body["frida_version"] = importlib.metadata.version("frida")
        device = Emulator()
        if (
            device.run("get-state") != "device"
            or device.shell("getprop", "sys.boot_completed") != "1"
        ):
            raise SetupError(
                "Start the configured emulator and wait for Android to finish booting."
            )
        api = int(device.shell("getprop", "ro.build.version.sdk"))
        abi = device.shell("getprop", "ro.product.cpu.abi")
        if device.shell("getprop", "ro.kernel.qemu") != "1":
            raise SetupError(
                "This controller supports a dedicated Android emulator only."
            )
        if api < 28:
            raise SetupError(
                "Use an Android API 28 or newer emulator for this runtime controller."
            )
        enrolled = os.environ.get("TOUCHSTONE_ENROLLED_FINGER", "1")
        unenrolled = os.environ.get("TOUCHSTONE_UNENROLLED_FINGER", "9999")
        if (
            not re.fullmatch(r"\d{1,5}", enrolled)
            or not re.fullmatch(r"\d{1,5}", unenrolled)
            or enrolled == unenrolled
        ):
            raise SetupError(
                "Configure two different numeric fingerprint IDs for enrolled and unenrolled touches."
            )
        remote = frida.get_device(device.serial, timeout=3)
        remote.enumerate_processes()  # checks server connectivity, not just USB discovery
        checks.append(
            {
                "name": "ADB and instrumentation",
                "ok": True,
                "detail": f"Connected to {device.serial}; Frida client {body['frida_version']}.",
            }
        )
        body["device"] = {
            "type": "emulator",
            "serial": device.serial,
            "api_level": api,
            "abi": abi,
            "image": device.shell("getprop", "ro.build.fingerprint"),
            "android_version": device.shell("getprop", "ro.build.version.release"),
            "instrumentation": f"Frida {body['frida_version']}",
            "model": device.shell("getprop", "ro.product.model"),
        }
        state = device.fingerprint_state("", device.current_user())
        body["fingerprint_state"] = state
        locked = state["permanent_lockout"] or state["timed_lockout"]
        checks.append(
            {
                "name": "Fingerprint lockout",
                "ok": False if locked else None,
                "detail": "Android reports biometric lockout. Unlock Android with its screen-lock credential before testing."
                if locked
                else "No lockout flag was observed. A real enrolled-finger callback is still required before each batch; this flag alone does not prove sensor recovery.",
            }
        )
        checks.append(
            {
                "name": "Fingerprint enrollment",
                "ok": None,
                "detail": f"Enroll finger ID {enrolled} in Android Settings; leave ID {unenrolled} unenrolled. A separate enrolled-finger check precedes each batch; enrollment is not assumed.",
            }
        )
        body["ready"] = not locked
    except ImportError:
        checks.append(
            {
                "name": "Frida",
                "ok": False,
                "detail": "Install the updated Python requirements, including frida.",
            }
        )
    except (SetupError, ValueError) as exc:
        checks.append({"name": "Emulator connection", "ok": False, "detail": str(exc)})
    except Exception:  # noqa: BLE001 - Frida's transport failures vary by platform/version
        checks.append(
            {
                "name": "Frida connection",
                "ok": False,
                "detail": "Start a matching frida-server as root on the configured emulator. See docs/RUNTIME_SETUP.md.",
            }
        )
    return body
