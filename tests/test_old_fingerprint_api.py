import os

import pytest

from backend.rules import old_fingerprint_api
from tests.fakes import FakeAnalysis, FakeApk

FINGERPRINT_MANAGER = "Landroid/hardware/fingerprint/FingerprintManager;"
FINGERPRINT_COMPAT = "Landroidx/core/hardware/fingerprint/FingerprintManagerCompat;"
ANDROIDX_PROMPT = "Landroidx/biometric/BiometricPrompt;"


def test_old_api_call_is_detected():
    dx = FakeAnalysis()
    dx.add_call("Lcom/example/OldLogin;", "onCreate", FINGERPRINT_MANAGER, "authenticate")

    results = old_fingerprint_api.check(FakeApk(), dx)

    assert len(results) == 1
    assert results[0]["status"] == "DETECTED"
    assert results[0]["location"] == "com.example.OldLogin.onCreate"
    assert results[0]["rule_id"] == old_fingerprint_api.RULE_ID


def test_biometric_prompt_only_is_not_detected():
    dx = FakeAnalysis()
    dx.add_call("Lcom/example/Login;", "showPrompt", ANDROIDX_PROMPT, "authenticate")

    results = old_fingerprint_api.check(FakeApk(), dx)

    assert [r["status"] for r in results] == ["NOT_DETECTED"]


def test_compat_call_is_detected():
    dx = FakeAnalysis()
    dx.add_call("Lcom/example/OldLogin;", "unlock", FINGERPRINT_COMPAT, "authenticate")

    results = old_fingerprint_api.check(FakeApk(), dx)

    assert [(r["status"], r["location"]) for r in results] == [
        ("DETECTED", "com.example.OldLogin.unlock")
    ]
    assert "FingerprintManagerCompat" in results[0]["evidence"]


def test_each_call_gets_its_own_result():
    dx = FakeAnalysis()
    dx.add_call("Lcom/example/A;", "one", FINGERPRINT_MANAGER, "authenticate")
    dx.add_call("Lcom/example/B;", "two", FINGERPRINT_COMPAT, "authenticate")

    results = old_fingerprint_api.check(FakeApk(), dx)

    assert sorted(r["location"] for r in results) == ["com.example.A.one", "com.example.B.two"]
    assert all(r["status"] == "DETECTED" for r in results)


def test_library_call_is_not_counted():
    dx = FakeAnalysis()
    dx.add_call("Landroidx/biometric/FingerprintHelper;", "start", FINGERPRINT_MANAGER, "authenticate")

    results = old_fingerprint_api.check(FakeApk(), dx)

    assert [r["status"] for r in results] == ["NOT_DETECTED"]


def test_permission_without_a_call_is_inconclusive():
    apk = FakeApk(permissions=["android.permission.USE_FINGERPRINT"])

    results = old_fingerprint_api.check(apk, FakeAnalysis())

    assert len(results) == 1
    assert results[0]["status"] == "INCONCLUSIVE"
    assert results[0]["location"] == "AndroidManifest.xml"
    assert "USE_FINGERPRINT" in results[0]["evidence"]


def test_biometric_prompt_with_library_permissions_is_not_detected():
    # The androidx biometric library adds USE_FINGERPRINT to every app that uses it.
    dx = FakeAnalysis()
    dx.add_call("Lcom/example/Login;", "showPrompt", ANDROIDX_PROMPT, "authenticate")
    apk = FakeApk(permissions=["android.permission.USE_FINGERPRINT", "android.permission.USE_BIOMETRIC"])

    assert [r["status"] for r in old_fingerprint_api.check(apk, dx)] == ["NOT_DETECTED"]


def test_call_wins_over_permission():
    dx = FakeAnalysis()
    dx.add_call("Lcom/example/OldLogin;", "onCreate", FINGERPRINT_MANAGER, "authenticate")
    apk = FakeApk(permissions=["android.permission.USE_FINGERPRINT"])

    assert [r["status"] for r in old_fingerprint_api.check(apk, dx)] == ["DETECTED"]


def test_use_biometric_permission_alone_is_not_detected():
    apk = FakeApk(permissions=["android.permission.USE_BIOMETRIC"])

    assert [r["status"] for r in old_fingerprint_api.check(apk, FakeAnalysis())] == ["NOT_DETECTED"]


def test_nothing_at_all_is_not_detected():
    results = old_fingerprint_api.check(FakeApk(), FakeAnalysis())

    assert len(results) == 1
    assert results[0]["status"] == "NOT_DETECTED"
    assert results[0]["location"] == ""


# Runs on the real Bio-V debug build when it has been built locally
# (see testapps/bio-v/README.md). Skipped on GitHub, where no APKs are stored.
BIOV_APK = "testapps/bio-v/app/build/outputs/apk/debug/app-debug.apk"


@pytest.mark.skipif(not os.path.exists(BIOV_APK), reason="Bio-V debug APK not built")
def test_bio_v_debug_build_uses_biometric_prompt():
    from androguard.misc import AnalyzeAPK
    from loguru import logger

    logger.remove()
    apk, _dex, dx = AnalyzeAPK(BIOV_APK)

    assert [r["status"] for r in old_fingerprint_api.check(apk, dx)] == ["NOT_DETECTED"]
