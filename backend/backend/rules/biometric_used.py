"""SB-01: Biometric API in use (PRD 5.1.2).

Finds every call from the app's own code to a biometric authenticate()
method, so later rules know whether and how the app uses biometrics. This is
the worked example of the check contract in README.md; the rule logic comes
from analysis/spikes/find_prompt.py.

Statuses:
  DETECTED      one result per call, with the calling method as location.
  INCONCLUSIVE  the manifest asks for a biometric permission but no call was
                found. The call may be hidden by obfuscation, native code or a
                third-party SDK, so "not found" would be misleading (FR-FND-02).
  NOT_DETECTED  no call and no biometric permission.
"""

from backend.rules.common import BIOMETRIC_PERMISSIONS, PROMPT_CLASSES, app_calls_to, location

RULE_ID = "SB-01"


def check(apk, dx):
    results = []
    for class_name, label in PROMPT_CLASSES.items():
        for _target, caller in app_calls_to(dx, class_name, "authenticate"):
            results.append({
                "rule_id": RULE_ID,
                "status": "DETECTED",
                "location": location(caller),
                "evidence": f"Calls {label}.authenticate()",
            })
    if results:
        return results

    declared = [p for p in BIOMETRIC_PERMISSIONS if p in apk.get_permissions()]
    if declared:
        return [{
            "rule_id": RULE_ID,
            "status": "INCONCLUSIVE",
            "location": "AndroidManifest.xml",
            "evidence": (
                f"The manifest declares {', '.join(declared)} but no authenticate() call "
                "was found in the app's code. It may be obfuscated, in native code or in a "
                "third-party SDK."
            ),
        }]

    return [{
        "rule_id": RULE_ID,
        "status": "NOT_DETECTED",
        "location": "",
        "evidence": "No biometric permission in the manifest and no authenticate() call in the app's code.",
    }]
