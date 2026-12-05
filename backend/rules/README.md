# Static checks (`backend/rules/`)

Each file in this folder is one check: it looks at an APK and reports what it found. The engine runs every check listed in `registry.py`, turns each result into a finding (PRD 5.1.4) and puts it in the report.

You can write a check without knowing how the engine works. Follow the contract below and make the check's test pass.

## The contract

A check is a Python file with a `RULE_ID` and one function:

```python
RULE_ID = "SB-01"

def check(apk, dx) -> list[dict]:
    ...
```

**Inputs.** Both come from androguard, already loaded by the engine:

- `apk`: the APK object. For example `apk.get_permissions()`, `apk.get_package()`, `apk.get_android_manifest_xml()`.
- `dx`: the Analysis object. For example `dx.find_methods(classname=..., methodname=...)`, and `method.get_xref_from()` for the methods that call it.

**Output.** A list of results, one dict each:

| Key | Value |
|---|---|
| `rule_id` | The check's `RULE_ID`, such as `"SB-01"` |
| `status` | `"DETECTED"`, `"NOT_DETECTED"` or `"INCONCLUSIVE"` |
| `location` | Where it was found, as `"class.method"` (for example `"com.fyp2608.biov.LaunchPromptActivity.showPrompt"`), `"AndroidManifest.xml"`, or `""` when there is no single place |
| `evidence` | One plain sentence on what was seen, or for INCONCLUSIVE, why the check could not decide |

**Rules for the statuses** (PRD 5.1.4, FR-FND-02):

- `DETECTED`: you found the pattern. Return one result per place it occurs.
- `NOT_DETECTED`: the check ran completely and found nothing. Return exactly one result.
- `INCONCLUSIVE`: the check could not see enough to decide, for example because the code is obfuscated. Never report NOT_DETECTED in that case, because "nothing found" would be misleading.
- Never return an empty list.

A check never sets severity, title or fix advice. The engine adds those from `remediation/templates.yaml`, so they can be changed without touching the check. NOT_APPLICABLE (for example when SB-01 finds no biometrics at all) is also set by the engine, not by a check.

## Rules for every check

- Deterministic: the same APK always gives the same results. No language model and no randomness.
- Only read the APK. Do not run it, change it or send it anywhere.
- Use the helpers in `common.py` where they fit, rather than copying them.

## Files

| File | Check | Status |
|---|---|---|
| `biometric_used.py` | SB-01 Biometric API in use | Working example |
| `crypto_object.py` | SB-02 No CryptoObject binding | Working |
| `weak_authenticator.py` | SB-04 Weak authenticator or fallback | Working |
| `old_fingerprint_api.py` | SB-13 Old fingerprint API in use | Stub, to be written |
| `exported_screen.py` | SB-08 Post-authentication component reachable without authentication | Stub, to be written |
| `common.py` | Shared helpers | Shawn only |
| `registry.py` | The list of checks that run | Shawn only |

Each check has a test in `tests/`. Run them all from the repository root with `pytest`.
