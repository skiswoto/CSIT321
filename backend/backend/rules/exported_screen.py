"""SB-08: Post-authentication component reachable without authentication.

What to detect: a screen the app opens after a successful biometric check
(the screen the prompt is meant to protect) is exported in the manifest. Any
other app, or anyone with ADB, can then open that screen directly and skip
the prompt.

The contract (full version in README.md):

    check(apk, dx) -> list[dict]

    apk  androguard APK object: the manifest, permissions, package name.
    dx   androguard Analysis object: classes, methods and who calls what.

    Return a list with one dict per result:
        {
            "rule_id": RULE_ID,
            "status": "DETECTED" | "NOT_DETECTED" | "INCONCLUSIVE",
            "location": "com.example.SecretActivity",   # the exported screen
            "evidence": "com.example.SecretActivity is exported and is opened from "
                        "com.example.LoginActivity$callback$1.onAuthenticationSucceeded",
        }

    Never return an empty list.

Helpers you can use from backend/rules/common.py:

    read_activities(apk)      every Activity in the manifest, with "exported"
                              and "launcher" for each
    opened_after_success(dx)  the classes the app's success callbacks refer
                              to, with the callback that refers to each

How to decide the status:

    - For each class from opened_after_success that is an Activity in
      read_activities: DETECTED if it is exported, otherwise it is safe.
    - If at least one such Activity was found and none is exported, return
      one NOT_DETECTED result.
    - If no Activity is opened from a success callback, the check cannot tell
      which screens sit behind the prompt (it may be opened through a helper
      method). Return INCONCLUSIVE and say so in "evidence".

backend/rules/biometric_used.py is a finished check to copy the layout from.
The test is tests/test_exported_screen.py. Remove its skip line when you
start, and make it pass.
"""

from backend.rules.common import opened_after_success, read_activities

RULE_ID = "SB-08"


def check(apk, dx):
    activities = read_activities(apk)
    opened = opened_after_success(dx)

    # Keep only the classes that are Activities in the manifest. A success
    # callback can also refer to other classes, such as a helper or a key
    # store, and those are not screens.
    screens = [
        (type_name, callback)
        for type_name, callback in opened.items()
        if type_name in activities
    ]

    if not screens:
        return [{
            "rule_id": RULE_ID,
            "status": "INCONCLUSIVE",
            "location": "AndroidManifest.xml",
            "evidence": (
                "No Activity is opened from a success callback, so the check cannot tell "
                "which screens sit behind the prompt. The screen may be opened through a "
                "helper method or by name in a string."
            ),
        }]

    results = []
    for type_name, callback in screens:
        activity = activities[type_name]
        if activity["exported"]:
            results.append({
                "rule_id": RULE_ID,
                "status": "DETECTED",
                # The exported screen itself, so the report names it as the affected component.
                "location": activity["activity"],
                "evidence": f"{activity['activity']} is exported and is opened from {callback}",
            })
    if results:
        return results

    names = ", ".join(activities[type_name]["activity"] for type_name, _ in screens)
    return [{
        "rule_id": RULE_ID,
        "status": "NOT_DETECTED",
        "location": "AndroidManifest.xml",
        "evidence": f"The screens opened after a successful check are not exported: {names}",
    }]
