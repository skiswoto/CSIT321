import pytest

from backend.rules import exported_screen
from tests.fakes import FakeAnalysis, FakeApk

# Remove this line when you start writing the check.
pytestmark = pytest.mark.skip(reason="exported_screen.check is not written yet")

CALLBACK = "Lcom/example/MainActivity$callback$1;"
SECRET = "Lcom/example/SecretActivity;"


def test_exported_screen_behind_the_prompt_is_detected():
    apk = FakeApk(activities=[(".MainActivity", True), (".SecretActivity", True)])
    dx = FakeAnalysis()
    dx.add_success_callback(CALLBACK, opens=[SECRET])

    results = exported_screen.check(apk, dx)

    assert len(results) == 1
    assert results[0]["status"] == "DETECTED"
    assert results[0]["rule_id"] == exported_screen.RULE_ID
    assert "com.example.SecretActivity" in results[0]["evidence"]


def test_screen_that_is_not_exported_is_not_detected():
    apk = FakeApk(activities=[(".MainActivity", True), (".SecretActivity", False)])
    dx = FakeAnalysis()
    dx.add_success_callback(CALLBACK, opens=[SECRET])

    results = exported_screen.check(apk, dx)

    assert [r["status"] for r in results] == ["NOT_DETECTED"]


def test_no_screen_opened_after_success_is_inconclusive():
    apk = FakeApk(activities=[(".MainActivity", True), (".SecretActivity", True)])

    results = exported_screen.check(apk, FakeAnalysis())

    assert [r["status"] for r in results] == ["INCONCLUSIVE"]


# Add more tests here, for example two exported screens behind the prompt
# (two DETECTED results), or a success callback that refers to a class that is
# not an Activity, which should not count.
