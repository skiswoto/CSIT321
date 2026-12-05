import pytest

from backend.rules import weak_authenticator
from tests.fakes import FakeAnalysis, FakeApk

BUILDER = "Landroidx/biometric/BiometricPrompt$PromptInfo$Builder;"
SET = f"v2, v4, {BUILDER}->setAllowedAuthenticators(I){BUILDER}"
SET_CREDENTIAL = f"v2, v4, {BUILDER}->setDeviceCredentialAllowed(Z){BUILDER}"


def dx_with(method_name, *instructions):
    dx = FakeAnalysis()
    dx.add_call("Lcom/x/Login;", "show", BUILDER, method_name, instructions=instructions)
    return dx


@pytest.mark.parametrize("value, allows", [
    ("33023", "BIOMETRIC_WEAK and DEVICE_CREDENTIAL"),  # 0x80FF, as KeePassDX sets it
    ("32768", "DEVICE_CREDENTIAL"),
    ("255", "BIOMETRIC_WEAK"),
])
def test_weak_or_credential_authenticators_are_detected(value, allows):
    dx = dx_with("setAllowedAuthenticators", ("const", f"v4, {value}"), ("invoke-virtual", SET))

    results = weak_authenticator.check(FakeApk(), dx)
    assert [(r["status"], r["location"]) for r in results] == [("DETECTED", "com.x.Login.show")]
    assert allows in results[0]["evidence"]


def test_strong_only_is_not_detected():
    dx = dx_with("setAllowedAuthenticators", ("const/16", "v4, 15"), ("invoke-virtual", SET))

    assert [r["status"] for r in weak_authenticator.check(FakeApk(), dx)] == ["NOT_DETECTED"]


def test_value_not_a_constant_is_inconclusive():
    dx = dx_with("setAllowedAuthenticators", ("move-result", "v4"), ("invoke-virtual", SET))

    assert [r["status"] for r in weak_authenticator.check(FakeApk(), dx)] == ["INCONCLUSIVE"]


def test_reads_of_the_register_are_stepped_over():
    dx = dx_with(
        "setAllowedAuthenticators",
        ("const", "v4, 32768"),
        ("if-eqz", "v4, +3h"),          # reads v4, does not change it
        ("invoke-virtual", SET),
    )

    assert [r["status"] for r in weak_authenticator.check(FakeApk(), dx)] == ["DETECTED"]


def test_deprecated_device_credential_allowed_true_is_detected():
    dx = dx_with("setDeviceCredentialAllowed", ("const/4", "v4, 1"), ("invoke-virtual", SET_CREDENTIAL))

    results = weak_authenticator.check(FakeApk(), dx)
    assert [r["status"] for r in results] == ["DETECTED"]
    assert "deprecated" in results[0]["evidence"]


def test_no_settings_is_not_detected():
    assert [r["status"] for r in weak_authenticator.check(FakeApk(), FakeAnalysis())] == ["NOT_DETECTED"]
