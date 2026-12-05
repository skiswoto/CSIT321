"""Stage 2, static inspection and triage (PRD 7.2).

Loads the APK with androguard once, runs every registered check, and works
out the analysis limits that the report states. Writes static_result.json.
"""

from androguard.misc import AnalyzeAPK

from backend.job import APK, STATIC_RESULT, StageResult
from backend.rules import registry
from backend.rules.common import LIBRARY_PREFIXES, app_calls_to

CLASS_LOADERS = (
    "Ldalvik/system/DexClassLoader;",
    "Ldalvik/system/PathClassLoader;",
    "Ldalvik/system/InMemoryDexClassLoader;",
)

# Share of short class names above which the app counts as obfuscated.
# Provisional: SB-12 will replace this with the full analysis-limit rule.
OBFUSCATION_SHARE = 0.3


def run(job):
    try:
        apk, _dex, dx = AnalyzeAPK(str(job.path(APK)))
    except Exception:
        return StageResult("FAILED", "The APK's code could not be decompiled, so the static checks could not run.")

    results, errors = registry.run_checks(apk, dx)
    data = {"results": results, "analysis_limits": analysis_limits(apk, dx)}
    output = job.write(STATIC_RESULT, data)

    if errors:
        return StageResult("PARTIAL", f"{errors} check(s) stopped with an error and are marked inconclusive.", output)
    return StageResult("SUCCESS", output=output)


def analysis_limits(apk, dx):
    """What may stop the checks from seeing everything (report section G)."""
    native_libs = [f for f in apk.get_files() if f.startswith("lib/") and f.endswith(".so")]
    loads_code = any(app_calls_to(dx, loader, "<init>") for loader in CLASS_LOADERS)
    return {
        "obfuscated": looks_obfuscated(dx),
        "native_libs": len(native_libs),
        "dynamic_class_loading": loads_code,
    }


def looks_obfuscated(dx):
    """True when many non-library classes have one- or two-letter names, as R8 leaves them."""
    names = [
        c.name for c in dx.get_classes()
        if not c.is_external() and not c.name.startswith(LIBRARY_PREFIXES + ("Ljava/",))
    ]
    if not names:
        return False
    short = [n for n in names if len(n[1:-1].rsplit("/", 1)[-1].split("$")[0]) <= 2]
    return len(short) / len(names) > OBFUSCATION_SHARE
