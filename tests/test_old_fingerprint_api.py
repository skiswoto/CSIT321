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

    assert [(r["status"], r["location"]) for r in results] == [("DETECTED", "com.example.OldLogin.unlock")]
    assert "FingerprintManagerCompat" in results[0]["evidence"]


def test_library_call_is_not_counted():
    dx = FakeAnalysis()
    dx.add_call("Landroidx/biometric/FingerprintHelper;", "start", FINGERPRINT_MANAGER, "authenticate")
    dx.add_call("Lcom/example/Login;", "showPrompt", ANDROIDX_PROMPT, "authenticate")

    assert [r["status"] for r in old_fingerprint_api.check(FakeApk(), dx)] == ["NOT_DETECTED"]


def test_no_call_at_all_is_inconclusive():
    results = old_fingerprint_api.check(FakeApk(), FakeAnalysis())

    assert [r["status"] for r in results] == ["INCONCLUSIVE"]


BIOV_APK = "testapps/bio-v/app/build/outputs/apk/debug/app-debug.apk"


@pytest.mark.skipif(not os.path.exists(BIOV_APK), reason="Bio-V debug APK not built")
def test_bio_v_debug_build_uses_biometric_prompt():
    from androguard.misc import AnalyzeAPK
    from loguru import logger

    logger.remove()
    apk, _dex, dx = AnalyzeAPK(BIOV_APK)

    assert [r["status"] for r in old_fingerprint_api.check(apk, dx)] == ["NOT_DETECTED"]
