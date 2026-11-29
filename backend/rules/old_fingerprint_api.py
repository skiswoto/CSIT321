"""Old fingerprint API in use (to be written).

What to detect: the app's own code calls the deprecated fingerprint API,
FingerprintManager or FingerprintManagerCompat, instead of BiometricPrompt.

The contract (full version in README.md):

    check(apk, dx) -> list[dict]

    apk  androguard APK object: the manifest, permissions, package name.
    dx   androguard Analysis object: classes, methods and who calls what.

    Return a list with one dict per result:
        {
            "rule_id": RULE_ID,
            "status": "DETECTED" | "NOT_DETECTED" | "INCONCLUSIVE",
            "location": "com.example.LoginActivity.showPrompt",   # class.method
            "evidence": "Calls FingerprintManager.authenticate()",
        }

    Never return an empty list. If nothing is found, return one NOT_DETECTED
    result. If the check could not see the code (for example it is
    obfuscated), return INCONCLUSIVE and say why in "evidence".

Helpers you can use from backend/rules/common.py: PROMPT_CLASSES (the class
names), app_calls_to(dx, class_name, method_name) and location(method).
backend/rules/biometric_used.py is a finished example to copy from.

The test is tests/test_old_fingerprint_api.py. Remove its skip line when you
start, and make it pass.
"""

# The ID this check reports under. The task brief says SB-08; PRD 5.1.2 uses
# SB-08 for exported components and lists the deprecated API under SB-01.
# Shawn to confirm before this is registered.
RULE_ID = "SB-08"


def check(apk, dx):
    raise NotImplementedError("old_fingerprint_api.check is not written yet")
