from backend.rules import exported_screen
from tests.fakes import FakeAnalysis, FakeApk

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


def test_two_exported_screens_give_two_results():
    other = "Lcom/example/VaultActivity;"
    apk = FakeApk(activities=[
        (".MainActivity", True), (".SecretActivity", True), (".VaultActivity", True),
    ])
    dx = FakeAnalysis()
    dx.add_success_callback(CALLBACK, opens=[SECRET, other])

    results = exported_screen.check(apk, dx)

    assert [r["status"] for r in results] == ["DETECTED", "DETECTED"]
    assert "com.example.SecretActivity" in results[0]["evidence"]
    assert "com.example.VaultActivity" in results[1]["evidence"]


def test_only_the_exported_screen_is_detected():
    other = "Lcom/example/VaultActivity;"
    apk = FakeApk(activities=[
        (".MainActivity", True), (".SecretActivity", False), (".VaultActivity", True),
    ])
    dx = FakeAnalysis()
    dx.add_success_callback(CALLBACK, opens=[SECRET, other])

    results = exported_screen.check(apk, dx)

    assert [r["status"] for r in results] == ["DETECTED"]
    assert "com.example.VaultActivity" in results[0]["evidence"]


def test_class_that_is_not_an_activity_does_not_count():
    helper = "Lcom/example/KeyHelper;"
    apk = FakeApk(activities=[(".MainActivity", True), (".SecretActivity", True)])
    dx = FakeAnalysis()
    dx.add_success_callback(CALLBACK, opens=[helper])

    results = exported_screen.check(apk, dx)

    assert [r["status"] for r in results] == ["INCONCLUSIVE"]


def test_missing_exported_attribute_without_intent_filter_is_not_exported():
    apk = FakeApk(activities=[(".MainActivity", True), (".SecretActivity", None)])
    dx = FakeAnalysis()
    dx.add_success_callback(CALLBACK, opens=[SECRET])

    results = exported_screen.check(apk, dx)

    assert [r["status"] for r in results] == ["NOT_DETECTED"]


def test_never_returns_an_empty_list():
    apk = FakeApk()

    assert exported_screen.check(apk, FakeAnalysis()) != []
