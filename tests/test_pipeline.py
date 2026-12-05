from backend import pipeline, store
from backend.job import StageResult


def stage(state, reason=None):
    return lambda job: StageResult(state, reason)


def boom(job):
    raise RuntimeError("bug")


def make_job(job_id, stages):
    store.create_job(job_id, "app.apk", False, [name for name, _run, _needs in stages])
    pipeline.job_for(job_id).folder.mkdir(parents=True)


def states(job_id):
    return [(s["name"], s["state"], s.get("reason")) for s in store.get_stages(job_id)]


def test_all_stages_succeed(data_dir):
    stages = [("a", stage("SUCCESS"), []), ("b", stage("SUCCESS"), ["a"])]
    make_job("j1", stages)

    assert pipeline.run_job("j1", stages) == "SUCCESS"
    assert [s for _n, s, _r in states("j1")] == ["SUCCESS", "SUCCESS"]


def test_a_failed_stage_skips_its_dependants_but_not_the_report(data_dir):
    stages = [
        ("submit_and_validate", stage("FAILED", "bad manifest"), []),
        ("static_inspection", stage("SUCCESS"), ["submit_and_validate"]),
        ("findings", stage("SUCCESS"), []),
        ("report", stage("SUCCESS"), []),
    ]
    make_job("j2", stages)

    assert pipeline.run_job("j2", stages) == "FAILED"
    assert states("j2") == [
        ("submit_and_validate", "FAILED", "bad manifest"),
        ("static_inspection", "SKIPPED", "Not run because submit and validate failed."),
        ("findings", "SUCCESS", None),
        ("report", "SUCCESS", None),
    ]
    assert store.get_job("j2")["error"] == "bad manifest"


def test_stages_after_a_skipped_stage_share_its_reason(data_dir):
    stages = [
        ("environment_setup", stage("SKIPPED", "not available"), []),
        ("runtime_tests", stage("SUCCESS"), ["environment_setup"]),
        ("timing_analysis", stage("SUCCESS"), ["runtime_tests"]),
    ]
    make_job("j3", stages)

    assert pipeline.run_job("j3", stages) == "PARTIAL"
    assert {r for _n, _s, r in states("j3")} == {"not available"}


def test_an_error_in_a_stage_fails_only_that_stage(data_dir):
    stages = [("a", boom, []), ("report", stage("SUCCESS"), [])]
    make_job("j4", stages)

    assert pipeline.run_job("j4", stages) == "FAILED"
    assert states("j4") == [("a", "FAILED", "An internal error stopped this stage."), ("report", "SUCCESS", None)]


def test_unfinished_jobs_fail_after_a_restart(data_dir):
    make_job("j5", [("a", stage("SUCCESS"), [])])

    assert store.fail_unfinished_jobs() == ["j5"]
    assert store.get_job("j5")["status"] == "FAILED"
