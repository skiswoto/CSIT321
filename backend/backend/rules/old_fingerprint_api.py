"""SB-13: Old fingerprint API in use.

Finds calls from the app's own code to the deprecated fingerprint API,
FingerprintManager or FingerprintManagerCompat, instead of BiometricPrompt.
FingerprintManager was deprecated in Android 9 (API 28): it handles
fingerprints only, has no system prompt (the app draws its own) and does not
know the biometric strength classes. Laid out like biometric_used.py (SB-01).

Statuses:
  DETECTED      one result per old-API call, with the calling method as location.
  NOT_DETECTED  the app calls BiometricPrompt and never the old API.
  INCONCLUSIVE  no authenticate() call of any kind was found, so the check
                cannot tell which API the app uses (the code may be obfuscated).
"""

from backend.rules.common import PROMPT_CLASSES, app_calls_to, location

# A new ID: PRD 5.1.2 covers the deprecated API inside SB-01, and SB-08 is the
# exported-screen check (exported_screen.py). See DECISIONS T46.
RULE_ID = "SB-13"

OLD_CLASSES = (
    "Landroid/hardware/fingerprint/FingerprintManager;",
    "Landroidx/core/hardware/fingerprint/FingerprintManagerCompat;",
)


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

    # No old-API call. That only means something if the app does call the
    # new API; otherwise the check simply saw no biometric code at all.
    new_classes = [c for c in PROMPT_CLASSES if c not in OLD_CLASSES]
    if any(app_calls_to(dx, c, "authenticate") for c in new_classes):
        return [{
            "rule_id": RULE_ID,
            "status": "NOT_DETECTED",
            "location": "",
            "evidence": "The app uses BiometricPrompt and does not call FingerprintManager.",
        }]

    return [{
        "rule_id": RULE_ID,
        "status": "INCONCLUSIVE",
        "location": "",
        "evidence": (
            "No authenticate() call was found in the app's code, so the check cannot tell "
            "which fingerprint API it uses. The code may be obfuscated or in a third-party SDK."
        ),
    }]
