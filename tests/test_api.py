import os
import zipfile

import pytest
from fastapi.testclient import TestClient

from backend import app as app_module, pipeline, runner


@pytest.fixture
def client(data_dir, monkeypatch):
    monkeypatch.setattr(runner, "submit", pipeline.run_job)  # run jobs straight away in tests
    with TestClient(app_module.app) as c:
        yield c


def fake_apk(tmp_path):
    """A zip with the right file names but no real Android content."""
    path = tmp_path / "fake.apk"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("AndroidManifest.xml", "not a binary manifest")
        z.writestr("classes.dex", "not dex")
    return path


def upload(client, path, name="app.apk", authorised="true"):
    with open(path, "rb") as f:
        return client.post("/api/jobs", files={"apk": (name, f)}, data={"authorised": authorised})


def test_rejected_upload_creates_no_job(client, tmp_path):
    r = upload(client, fake_apk(tmp_path), name="app.aab")

    assert r.status_code == 400
    assert ".aab" in r.json()["detail"]
    assert client.get("/api/jobs").json() == []


def test_missing_declaration_is_rejected(client, tmp_path):
    r = upload(client, fake_apk(tmp_path), authorised="false")

    assert r.status_code == 400


def test_blank_source_field_means_no_source(client, tmp_path):
    # The /docs page sends an optional file field as empty text.
    with open(fake_apk(tmp_path), "rb") as f:
        r = client.post("/api/jobs", files={"apk": ("app.apk", f)}, data={"authorised": "true", "source": ""})

    assert r.status_code == 201
    report = client.get(f"/api/jobs/{r.json()['job_id']}/report").json()
    assert report["apk"]["input_type"] == "apk"


def test_delete_removes_the_job_and_its_folder(client, tmp_path):
    job_id = upload(client, fake_apk(tmp_path)).json()["job_id"]

    assert client.delete(f"/api/jobs/{job_id}").status_code == 204
    assert client.get(f"/api/jobs/{job_id}").status_code == 404
    assert client.get("/api/jobs").json() == []
    assert not (app_module.config.JOBS_DIR / job_id).exists()


def test_running_job_cannot_be_deleted(client, tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "submit", lambda job_id: None)  # leave the job PENDING
    job_id = upload(client, fake_apk(tmp_path)).json()["job_id"]

    assert client.delete(f"/api/jobs/{job_id}").status_code == 409
    assert client.get(f"/api/jobs/{job_id}").status_code == 200


def test_unknown_job_is_404(client):
    assert client.get("/api/jobs/job_nope").status_code == 404


def test_unreadable_apk_still_gets_a_report(client, tmp_path):
    job_id = upload(client, fake_apk(tmp_path)).json()["job_id"]

    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == "FAILED"
    assert [s["state"] for s in job["stages"]] == ["FAILED", "SKIPPED", "SKIPPED", "SKIPPED", "SKIPPED", "SUCCESS", "SUCCESS"]

    report = client.get(f"/api/jobs/{job_id}/report").json()
    assert report["status"] == "FAILED"
    assert report["analysis_limits"] is None
    assert report["apk"]["sha256"]
    assert all(f["status"] == "INCONCLUSIVE" for f in report["findings"])
    assert report["summary"]["by_status"]["INCONCLUSIVE"] == len(report["findings"])


BIOV_APK = "testapps/bio-v/app/build/outputs/apk/debug/app-debug.apk"


@pytest.mark.skipif(not os.path.exists(BIOV_APK), reason="Bio-V debug APK not built")
def test_bio_v_end_to_end(client):
    job_id = upload(client, BIOV_APK).json()["job_id"]

    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == "PARTIAL"  # stages 3 to 5 are not performed yet

    report = client.get(f"/api/jobs/{job_id}/report").json()
    assert report["apk"]["package"] == "com.fyp2608.biov"
    assert report["build_type"] == "debug_or_test"
    assert report["analysis_limits"]["obfuscated"] is False
    sb01 = next(f for f in report["findings"] if f["rule_id"] == "SB-01")
    assert sb01["status"] == "DETECTED"
