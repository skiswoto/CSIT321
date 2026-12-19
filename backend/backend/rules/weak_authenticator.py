"""SB-04: Weak authenticator or fallback (PRD 5.1.2; MASTG-TEST-0326, MASWE-0045).

Flags a prompt that accepts a weak (Class 2) biometric or the device PIN,
pattern or password where a strong biometric is expected:
  - setAllowedAuthenticators(...) with BIOMETRIC_WEAK (0x00FF) or
    DEVICE_CREDENTIAL (0x8000);
  - the deprecated setDeviceCredentialAllowed(true).

Statuses:
  DETECTED      one result per call that allows a weak authenticator or the
                device credential.
  INCONCLUSIVE  the value passed is not a constant the check can read.
  NOT_DETECTED  every setting found asks for strong biometrics only, or the
                app sets none (the library default is not assessed here).
"""

from backend.rules.common import app_calls_to, constant_arguments, location

RULE_ID = "SB-04"

BUILDERS = (
    "Landroidx/biometric/BiometricPrompt$PromptInfo$Builder;",
    "Landroid/hardware/biometrics/BiometricPrompt$Builder;",
)

BIOMETRIC_WEAK = 0x00FF
DEVICE_CREDENTIAL = 0x8000


def describe(value):
    """What a setAllowedAuthenticators value allows that it should not, or None."""
    allowed = []
    if value & BIOMETRIC_WEAK == BIOMETRIC_WEAK:
        allowed.append("BIOMETRIC_WEAK")
    if value & DEVICE_CREDENTIAL:
        allowed.append("DEVICE_CREDENTIAL")
    return " and ".join(allowed) or None


def check(apk, dx):
    results, settings = [], 0
    for builder in BUILDERS:
        for method_name in ("setAllowedAuthenticators", "setDeviceCredentialAllowed"):
            callers = {location(caller): caller for _target, caller in app_calls_to(dx, builder, method_name)}
            for where, caller in callers.items():
                for value in constant_arguments(caller, method_name):
                    settings += 1
                    results.extend(judge(method_name, value, where))

    if results:
        return results
    if settings:
        return [result("NOT_DETECTED", "", "Every authenticator setting found allows strong biometrics only.")]
    return [result("NOT_DETECTED", "", "The app sets no allowed authenticators and does not allow the device credential.")]


def judge(method_name, value, where):
    if value is None:
        return [result("INCONCLUSIVE", where, f"Calls {method_name}() with a value that is not a readable constant.")]
    if method_name == "setDeviceCredentialAllowed":
        if value:
            return [result("DETECTED", where, "Calls the deprecated setDeviceCredentialAllowed(true), so the PIN or password can replace the biometric.")]
        return []
    weak = describe(value)
    if weak:
        return [result("DETECTED", where, f"Calls setAllowedAuthenticators({hex(value)}), which allows {weak}.")]
    return []


def result(status, where, evidence):
    return {"rule_id": RULE_ID, "status": status, "location": where, "evidence": evidence}
