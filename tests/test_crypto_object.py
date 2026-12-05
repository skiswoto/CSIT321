import os

import pytest

from backend.rules import crypto_object
from tests.fakes import FakeAnalysis, FakeApk

PROMPT = "Landroidx/biometric/BiometricPrompt;"
ONE_ARG = "(Landroidx/biometric/BiometricPrompt$PromptInfo;)V"
WITH_CRYPTO = "(Landroidx/biometric/BiometricPrompt$PromptInfo; Landroidx/biometric/BiometricPrompt$CryptoObject;)V"
FINGERPRINT = "Landroid/hardware/fingerprint/FingerprintManager;"


def statuses(results):
    return [(r["status"], r["location"]) for r in results]


def test_call_without_crypto_object_is_detected():
    dx = FakeAnalysis()
    dx.add_call("Lcom/x/Login;", "show", PROMPT, "authenticate", ONE_ARG)
    dx.add_call("Lcom/x/Vault;", "unlock", PROMPT, "authenticate", WITH_CRYPTO)

    assert statuses(crypto_object.check(FakeApk(), dx)) == [("DETECTED", "com.x.Login.show")]


def test_every_call_bound_is_not_detected():
    dx = FakeAnalysis()
    dx.add_call("Lcom/x/Vault;", "unlock", PROMPT, "authenticate", WITH_CRYPTO)

    assert [r["status"] for r in crypto_object.check(FakeApk(), dx)] == ["NOT_DETECTED"]


def test_fingerprint_manager_is_inconclusive():
    dx = FakeAnalysis()
    dx.add_call("Lcom/x/Old;", "onCreate", FINGERPRINT, "authenticate", "(Landroid/hardware/fingerprint/FingerprintManager$CryptoObject; Landroid/os/CancellationSignal; I Landroid/hardware/fingerprint/FingerprintManager$AuthenticationCallback; Landroid/os/Handler;)V")

    results = crypto_object.check(FakeApk(), dx)
    assert [r["status"] for r in results] == ["INCONCLUSIVE"]
    assert "may be null" in results[0]["evidence"]


def test_no_call_is_inconclusive():
    assert [r["status"] for r in crypto_object.check(FakeApk(), FakeAnalysis())] == ["INCONCLUSIVE"]


BIOV_APK = "testapps/bio-v/app/build/outputs/apk/debug/app-debug.apk"


@pytest.mark.skipif(not os.path.exists(BIOV_APK), reason="Bio-V debug APK not built")
def test_bio_v_debug_build():
    from androguard.misc import AnalyzeAPK
    from loguru import logger

    logger.remove()
    apk, _dex, dx = AnalyzeAPK(BIOV_APK)

    assert statuses(crypto_object.check(apk, dx)) == [("DETECTED", "com.fyp2608.biov.LaunchPromptActivity.showPrompt")]
