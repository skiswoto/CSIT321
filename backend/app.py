"""The Touchstone API (PRD 6.3; shapes in docs/api_contract.md).

Run it from the repository root with:  uvicorn backend.app:app --reload
"""

import json
import secrets
import shutil
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from backend import config, pipeline, runner, store, validation
from backend.job import APK, REPORT, SOURCE

CHUNK = 1024 * 1024


@asynccontextmanager
async def lifespan(_app):
    store.init()
    store.fail_unfinished_jobs()
    yield


app = FastAPI(title="Touchstone API", version=config.TOOL_VERSION, lifespan=lifespan)


@app.post("/api/jobs", status_code=201)
def create_job(apk: UploadFile = File(...), source: UploadFile | str | None = File(None), authorised: str = Form("false")):
    """Upload an APK (and optionally its source) and start a job. A rejected upload creates no job."""
    # A blank source field means no source. Some clients, such as the /docs
    # page, send it as empty text rather than leaving it out.
    if not isinstance(source, UploadFile) or not source.filename:
        source = None
    try:
        validation.check_names(apk.filename, source.filename if source else None, authorised == "true")
    except validation.Rejected as rejected:
        raise HTTPException(400, str(rejected))

    job_id = "job_" + secrets.token_hex(8)  # unguessable (NFR-SEC-04)
    folder = config.JOBS_DIR / job_id
    folder.mkdir(parents=True)
    try:
        save(apk, folder / APK, "APK")
        validation.check_apk(folder / APK)
        if source:
            save(source, folder / SOURCE, "source archive")
            validation.check_source(folder / SOURCE)
    except validation.Rejected as rejected:
        shutil.rmtree(folder)
        raise HTTPException(400, str(rejected))

    store.create_job(job_id, apk.filename, source is not None, pipeline.STAGE_NAMES)
    runner.submit(job_id)
    return {"job_id": job_id}


@app.get("/api/jobs")
def list_jobs():
    return store.list_jobs()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = found(job_id)
    body = {"job_id": job_id, "status": job["status"], "stages": store.get_stages(job_id)}
    if job["error"]:
        body["error"] = job["error"]
    return body


@app.get("/api/jobs/{job_id}/report")
def get_report(job_id: str):
    job = found(job_id)
    if job["status"] in ("PENDING", "RUNNING"):
        raise HTTPException(409, "The report is not ready yet.")
    path = pipeline.job_for(job_id).path(REPORT)
    if not path.exists():
        raise HTTPException(500, "The report could not be produced for this job.")
    report = json.loads(path.read_text())
    report["status"] = job["status"]
    report["stages"] = store.get_stages(job_id)
    return report


@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: str):
    """Delete a finished job: its database rows and its folder, uploads included (NFR-SEC-06)."""
    job = found(job_id)
    if job["status"] in ("PENDING", "RUNNING"):
        raise HTTPException(409, "This job is still running. Delete it once it has finished.")
    store.delete_job(job_id)
    shutil.rmtree(config.JOBS_DIR / job_id, ignore_errors=True)


def found(job_id):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(404, f"Job {job_id} was not found.")
    return job


def save(upload, path, what):
    """Copy an upload to disk, stopping as soon as it passes the size limit."""
    size = 0
    with open(path, "wb") as out:
        while chunk := upload.file.read(CHUNK):
            size += len(chunk)
            validation.check_size(size, what)
            out.write(chunk)
