"""SB-13: Old fingerprint API in use.

Finds calls from the app's own code to the deprecated fingerprint API,
FingerprintManager or FingerprintManagerCompat, instead of BiometricPrompt.
FingerprintManager was deprecated in Android 9 (API 28): it handles
fingerprints only, has no system prompt (the app draws its own) and does not
know the biometric strength classes. Laid out like biometric_used.py (SB-01).

Statuses:
  DETECTED      one result per old-API call, with the calling method as location.
  INCONCLUSIVE  no old-API call was found, but the manifest declares
                USE_FINGERPRINT. The call may be hidden by obfuscation, native
                code or a third-party SDK, so "not found" would be misleading
                (FR-FND-02).
  NOT_DETECTED  no old-API call and no USE_FINGERPRINT permission.
"""

from backend.rules.common import PROMPT_CLASSES, app_calls_to, location

# A new ID: PRD 5.1.2 covers the deprecated API inside SB-01, and SB-08 is the
# exported-screen check (exported_screen.py). See DECISIONS T46.
RULE_ID = "SB-13"

# Only the two deprecated classes count. BiometricPrompt calls are SB-01's job.
OLD_CLASSES = (
    "Landroid/hardware/fingerprint/FingerprintManager;",
    "Landroidx/core/hardware/fingerprint/FingerprintManagerCompat;",
)

# The permission that goes with the old API. USE_BIOMETRIC belongs to the new one.
OLD_PERMISSION = "android.permission.USE_FINGERPRINT"


def check(apk, dx):
    results = []
    for class_name in OLD_CLASSES:
        for _target, caller in app_calls_to(dx, class_name, "authenticate"):
            results.append({
                "rule_id": RULE_ID,
                "status": "DETECTED",
                "location": location(caller),
                "evidence": f"Calls {PROMPT_CLASSES[class_name]}.authenticate()",
            })
    if results:
        return results

    # No call found, but the manifest says the app uses the old API.
    if OLD_PERMISSION in apk.get_permissions():
        return [{
            "rule_id": RULE_ID,
            "status": "INCONCLUSIVE",
            "location": "AndroidManifest.xml",
            "evidence": (
                f"The manifest declares {OLD_PERMISSION} but no FingerprintManager or "
                "FingerprintManagerCompat authenticate() call was found in the app's code. "
                "It may be obfuscated, in native code or in a third-party SDK."
            ),
        }]

    return [{
        "rule_id": RULE_ID,
        "status": "NOT_DETECTED",
        "location": "",
        "evidence": "No call to FingerprintManager or FingerprintManagerCompat in the app's code.",
    }]
