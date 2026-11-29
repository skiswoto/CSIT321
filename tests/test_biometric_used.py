import os

import pytest

from backend.rules import biometric_used
from tests.fakes import FakeAnalysis, FakeApk

ANDROIDX_PROMPT = "Landroidx/biometric/BiometricPrompt;"
FINGERPRINT_MANAGER = "Landroid/hardware/fingerprint/FingerprintManager;"
LOGIN = "Lcom/example/LoginActivity;"


def test_each_call_is_detected_with_its_location():
    dx = FakeAnalysis()
    dx.add_call(LOGIN, "showPrompt", ANDROIDX_PROMPT, "authenticate")
    dx.add_call("Lcom/example/OldLogin;", "onCreate", FINGERPRINT_MANAGER, "authenticate")

    results = biometric_used.check(FakeApk(), dx)

    assert [(r["status"], r["location"]) for r in results] == [
        ("DETECTED", "com.example.LoginActivity.showPrompt"),
        ("DETECTED", "com.example.OldLogin.onCreate"),
    ]
    assert all(r["rule_id"] == "SB-01" for r in results)
    assert "FingerprintManager (deprecated)" in results[1]["evidence"]


def test_library_calls_are_not_counted():
    dx = FakeAnalysis()
    dx.add_call("Landroidx/biometric/BiometricFragment;", "authenticate",
                "Landroid/hardware/biometrics/BiometricPrompt;", "authenticate")

    results = biometric_used.check(FakeApk(), dx)

    assert [r["status"] for r in results] == ["NOT_DETECTED"]


def test_permission_without_a_call_is_inconclusive():
    apk = FakeApk(permissions=["android.permission.USE_BIOMETRIC"])

    results = biometric_used.check(apk, FakeAnalysis())

    assert len(results) == 1
    assert results[0]["status"] == "INCONCLUSIVE"
    assert "USE_BIOMETRIC" in results[0]["evidence"]


def test_no_permission_and_no_call_is_not_detected():
    results = biometric_used.check(FakeApk(), FakeAnalysis())

    assert len(results) == 1
    assert results[0]["status"] == "NOT_DETECTED"


# Runs on the real Bio-V debug build when it has been built locally
# (see testapps/bio-v/README.md). Skipped on GitHub, where no APKs are stored.
BIOV_APK = "testapps/bio-v/app/build/outputs/apk/debug/app-debug.apk"


@pytest.mark.skipif(not os.path.exists(BIOV_APK), reason="Bio-V debug APK not built")
def test_bio_v_debug_build():
    from androguard.misc import AnalyzeAPK
    from loguru import logger

    logger.remove()
    apk, _dex, dx = AnalyzeAPK(BIOV_APK)

    results = biometric_used.check(apk, dx)

    assert sorted(r["location"] for r in results) == [
        "com.fyp2608.biov.CryptoPromptActivity.showPrompt",
        "com.fyp2608.biov.LaunchPromptActivity.showPrompt",
    ]
    assert all(r["status"] == "DETECTED" for r in results)
