"""The checks that run, in order. Only Shawn edits this file.

A check is added here once its pull request is merged and its test passes.
Writing a check file does not make it run; this list does.
"""

import logging

from backend.rules import biometric_used, crypto_object, exported_screen, weak_authenticator

log = logging.getLogger(__name__)

CHECKS = [
    biometric_used,
    crypto_object,
    weak_authenticator,
    exported_screen,
    # old_fingerprint_api (SB-13): added once written.
]

RULE_IDS = [check.RULE_ID for check in CHECKS]


def run_checks(apk, dx):
    """Run every registered check.

    Returns (results, errors). A check that raises an error does not stop
    the others: it gets one INCONCLUSIVE result, and errors counts it.
    """
    results, errors = [], 0
    for check in CHECKS:
        try:
            results.extend(check.check(apk, dx))
        except Exception:
            log.exception("Check %s raised an error", check.RULE_ID)
            errors += 1
            results.append({
                "rule_id": check.RULE_ID,
                "status": "INCONCLUSIVE",
                "location": "",
                "evidence": "The check stopped with an internal error, so it could not decide.",
            })
    return results, errors
