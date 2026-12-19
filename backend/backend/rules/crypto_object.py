"""SB-02: No CryptoObject binding (PRD 5.1.2; MASTG-TEST-0327, MASWE-0044).

A biometric prompt that is not bound to a CryptoObject only produces a
callback, and hooking the app can fake that callback. With a CryptoObject,
success unlocks a Keystore key, which cannot be faked.

Statuses:
  DETECTED      one result per BiometricPrompt.authenticate() call that
                passes no CryptoObject.
  INCONCLUSIVE  the app uses FingerprintManager, whose authenticate() always
                takes a CryptoObject parameter that may be null; the check
                cannot yet tell null apart. Also when no call is found.
  NOT_DETECTED  every BiometricPrompt call passes a CryptoObject.

Open question (DECISIONS T44): a prompt that guards no key at all, such as
KeePassDX's passkey confirmation, is still reported. Severity lives in
remediation/templates.yaml so it can change without touching this check.
"""

from backend.rules.common import PROMPT_CLASSES, app_calls_to, location

RULE_ID = "SB-02"

FINGERPRINT_MANAGERS = {
    "Landroid/hardware/fingerprint/FingerprintManager;",
    "Landroidx/core/hardware/fingerprint/FingerprintManagerCompat;",
}


def passes_crypto_object(target):
    """True if this authenticate() overload has a CryptoObject parameter."""
    parameters = target.descriptor.split(")")[0]
    return "CryptoObject;" in parameters


def check(apk, dx):
    without, unknown, bound = [], [], []
    seen = set()
    for class_name, label in PROMPT_CLASSES.items():
        for target, caller in app_calls_to(dx, class_name, "authenticate"):
            key = (location(caller), label, target.descriptor)
            if key in seen:
                continue
            seen.add(key)
            if class_name in FINGERPRINT_MANAGERS:
                unknown.append((caller, label))
            elif passes_crypto_object(target):
                bound.append((caller, label))
            else:
                without.append((caller, label))

    results = [
        result("DETECTED", location(caller), f"Calls {label}.authenticate() without a CryptoObject")
        for caller, label in without
    ]
    if unknown:
        places = ", ".join(location(caller) for caller, _label in unknown)
        results.append(result(
            "INCONCLUSIVE", location(unknown[0][0]),
            f"Uses FingerprintManager.authenticate() at {places}. Its CryptoObject may be null, "
            "which this check cannot tell apart yet.",
        ))
    if results:
        return results
    if bound:
        return [result("NOT_DETECTED", "", f"All {len(bound)} BiometricPrompt call(s) pass a CryptoObject.")]
    return [result("INCONCLUSIVE", "", "No authenticate() call was found in the app's code, so the check could not decide.")]


def result(status, where, evidence):
    return {"rule_id": RULE_ID, "status": status, "location": where, "evidence": evidence}
