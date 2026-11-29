import pytest

from backend.rules import old_fingerprint_api
from tests.fakes import FakeAnalysis, FakeApk

# Remove this line when you start writing the check.
pytestmark = pytest.mark.skip(reason="old_fingerprint_api.check is not written yet")

FINGERPRINT_MANAGER = "Landroid/hardware/fingerprint/FingerprintManager;"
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


# Add more tests here, for example FingerprintManagerCompat, and a call made
# from a library package, which should not count.
