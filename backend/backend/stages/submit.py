"""Stage 1, submit and validate (PRD 7.1).

The upload has already passed the checks in validation.py. This stage
records what was submitted: file hashes, the app's identity from its
manifest, and the build type, which decides how much analysis is possible
(FR-SUB-15, DECISIONS T32).
"""

import hashlib

from androguard.core.apk import APK
from loguru import logger

from backend.job import APK as APK_FILE, APK_INFO, SOURCE, StageResult

logger.remove()  # androguard logs every step through loguru; keep the server log readable


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(job):
    has_source = job.path(SOURCE).exists()
    info = {
        "sha256": sha256(job.path(APK_FILE)),
        "input_type": "apk_and_source" if has_source else "apk",
        "package": None,
        "version_name": None,
        "min_sdk": None,
        "target_sdk": None,
        "build_type": None,
    }
    if has_source:
        info["source_sha256"] = sha256(job.path(SOURCE))
    job.write(APK_INFO, info)  # written first, so the report has the hashes even if parsing fails

    try:
        apk = APK(str(job.path(APK_FILE)))
        package = apk.get_package()
    except Exception:
        return StageResult("FAILED", "The APK's manifest could not be read, so the app cannot be analysed.", APK_INFO)
    if not package:
        return StageResult("FAILED", "The APK's manifest has no package name, so the app cannot be analysed.", APK_INFO)

    debuggable = apk.get_attribute_value("application", "debuggable") == "true"
    info.update({
        "package": package,
        "version_name": apk.get_androidversion_name(),
        "min_sdk": to_int(apk.get_min_sdk_version()),
        "target_sdk": to_int(apk.get_target_sdk_version()),
        "launcher_activity": apk.get_main_activity(),
        "activities": apk.get_activities(),
        "native_abis": sorted({name.split("/")[1] for name in apk.get_files() if name.startswith("lib/") and name.endswith(".so")}),
        "build_type": "debug_or_test" if debuggable else "release_like",
    })
    return StageResult("SUCCESS", output=job.write(APK_INFO, info))


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
