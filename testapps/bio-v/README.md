# Bio-V

The deliberately vulnerable controlled test app (PRD 12.1, Tier 1). This first
version holds only what the static spike needs; the remaining weaknesses VS01 to
VS07 are added later.

The project has two modules. `app/` is the vulnerable version. `fixed/` is the
same app with the recommended fixes applied: same package name and screens, so
its report reads as a re-scan of Bio-V after the fixes.

| Screen | How the prompt opens | Planted weakness | Rules expected |
|---|---|---|---|
| `LaunchPromptActivity` (launcher) | On launch, from `onCreate` | VS04: `authenticate()` without a CryptoObject; success stores a flag | SB-01, SB-02, SB-05 |
| `CryptoPromptActivity` | From a button tap | None: CryptoObject bound to a Keystore key | SB-01 only |
| `SecretActivity` | No prompt | VS07: exported in the manifest | SB-08 |

What the fixed version changes:

| Weakness | Vulnerable (`app/`) | Fixed (`fixed/`) | Rule cleared |
|---|---|---|---|
| VS04 | `LaunchPromptActivity` calls `authenticate(info)` with no CryptoObject and stores an `unlocked` flag on success | Passes a CryptoObject with a Keystore key that needs a fresh biometric, uses the unlocked cipher, stores no flag | SB-02 |
| None | No allowed authenticators set | Sets `BIOMETRIC_STRONG` only | SB-04 stays NOT_DETECTED, now with explicit evidence |
| VS07 | `SecretActivity` is exported | `SecretActivity` is not exported | SB-08 |

SB-01 is still DETECTED in both, because both use biometrics.

Build from this folder: `./gradlew assembleDebug assembleMinified`. The APKs
land in `app/build/outputs/apk/` and `fixed/build/outputs/apk/debug/fixed-debug.apk`;
they are never committed.
