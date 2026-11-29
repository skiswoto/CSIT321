"""The checks that run, in order. Only Shawn edits this file.

A check is added here once its pull request is merged and its test passes.
Writing a check file does not make it run; this list does.
"""

from backend.rules import biometric_used

CHECKS = [
    biometric_used.check,
    # old_fingerprint_api.check: added once written (see its docstring).
]


def run_checks(apk, dx):
    """Run every registered check and return all their results in one list."""
    results = []
    for check in CHECKS:
        results.extend(check(apk, dx))
    return results
