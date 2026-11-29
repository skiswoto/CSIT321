"""SB-08: Post-authentication component reachable without authentication (to be written).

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
            "location": "AndroidManifest.xml",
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

RULE_ID = "SB-08"


def check(apk, dx):
    raise NotImplementedError("exported_screen.check is not written yet")
