import os

import pytest

from backend.rules.common import opened_after_success, read_activities
from tests.fakes import FakeAnalysis, FakeApk


def test_read_activities_reports_exported_and_launcher():
    apk = FakeApk(activities=[(".MainActivity", True), (".SecretActivity", False)])

    activities = read_activities(apk)

    assert activities["Lcom/example/MainActivity;"] == {
        "activity": "com.example.MainActivity", "launcher": True, "exported": True,
    }
    assert activities["Lcom/example/SecretActivity;"]["exported"] is False


def test_intent_filter_without_exported_attribute_counts_as_exported():
    apk = FakeApk(activities=[(".MainActivity", None)])

    assert read_activities(apk)["Lcom/example/MainActivity;"]["exported"] is True


def test_opened_after_success_lists_screens_and_their_callback():
    dx = FakeAnalysis()
    dx.add_success_callback("Lcom/example/Login$callback$1;", opens=["Lcom/example/SecretActivity;"])

    assert opened_after_success(dx) == {
        "Lcom/example/SecretActivity;": "com.example.Login$callback$1.onAuthenticationSucceeded",
    }


def test_library_callbacks_are_ignored():
    dx = FakeAnalysis()
    dx.add_success_callback("Landroidx/biometric/Something;", opens=["Lcom/example/SecretActivity;"])

    assert opened_after_success(dx) == {}


BIOV_APK = "testapps/bio-v/app/build/outputs/apk/debug/app-debug.apk"


@pytest.mark.skipif(not os.path.exists(BIOV_APK), reason="Bio-V debug APK not built")
def test_bio_v_debug_build():
    from androguard.misc import AnalyzeAPK
    from loguru import logger

    logger.remove()
    apk, _dex, dx = AnalyzeAPK(BIOV_APK)

    activities = read_activities(apk)
    assert activities["Lcom/fyp2608/biov/SecretActivity;"]["exported"] is True
    assert activities["Lcom/fyp2608/biov/CryptoPromptActivity;"]["exported"] is False
    assert activities["Lcom/fyp2608/biov/LaunchPromptActivity;"]["launcher"] is True

    assert "Lcom/fyp2608/biov/SecretActivity;" in opened_after_success(dx)
