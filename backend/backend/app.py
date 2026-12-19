"""Touchstone API. Run from the repository root: uvicorn backend.app:app --reload."""

import asyncio
import json
import secrets
import shutil
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from starlette.datastructures import UploadFile as StarletteUploadFile

from backend import access, accounts, auth, config, pipeline, runner, store, validation
from backend.job import APK, REPORT, SOURCE
from backend.runtime.device import readiness
from backend.runtime.options import RuntimeOptions
from pydantic import ValidationError

CHUNK = 1024 * 1024


async def retention_worker():
    while True:
        await asyncio.sleep(600)
        await asyncio.to_thread(access.maintenance)


@asynccontextmanager
async def lifespan(_app):
    store.init()
    auth.init()
    store.fail_unfinished_jobs()
    access.maintenance()
    task = asyncio.create_task(retention_worker())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Touchstone API", version=config.TOOL_VERSION, lifespan=lifespan)
app.include_router(accounts.router)


@app.middleware("http")
async def private_api_responses(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.post("/api/jobs", status_code=201)
def create_job(
    request: Request,
    principal=Depends(auth.current),
    apk: UploadFile = File(...),
    source: UploadFile | str | None = File(None),
    authorised: str = Form("false"),
    runtime_options: str | None = Form(None),
):
    auth.mutation(request, principal)
    try:
        options = RuntimeOptions.model_validate_json(runtime_options) if runtime_options is not None else RuntimeOptions(enabled=principal.role != "guest")
    except (ValidationError, ValueError):
        raise HTTPException(400, "Invalid runtime options. Check the trial counts, activity and decision method.")
    if principal.role == "guest" and options.enabled:
        raise HTTPException(403, "Runtime and timing tests require a registered or admin account.")
    if not isinstance(source, StarletteUploadFile) or not source.filename:
        source = None
    if source and principal.role == "guest":
        raise HTTPException(
            403,
            "Source upload is available to registered users and admins. Sign in first.",
        )
    try:
        validation.check_names(
            apk.filename, source.filename if source else None, authorised == "true"
        )
    except validation.Rejected as rejected:
        raise HTTPException(400, str(rejected))

    job_id = "job_" + secrets.token_hex(8)
    folder = config.JOBS_DIR / job_id
    folder.mkdir(parents=True)
    try:
        save(apk, folder / APK, "APK")
        validation.check_apk(folder / APK)
        if source:
            save(source, folder / SOURCE, "source archive")
            validation.check_source(folder / SOURCE)
        access.create(job_id, apk.filename, source is not None, principal, request)
        pipeline.job_for(job_id).write("runtime_options.json", options.model_dump())
    except validation.Rejected as rejected:
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(400, str(rejected))
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    runner.submit(job_id)
    return {"job_id": job_id}


@app.get("/api/jobs")
def list_jobs(principal=Depends(auth.current)):
    return access.list_jobs(principal)


@app.get("/api/runtime/status")
def runtime_status(principal=Depends(auth.current)):
    auth.member(principal)
    return readiness()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str, principal=Depends(auth.current)):
    job = found(job_id, principal)
    body = {
        "job_id": job_id,
        "status": job["status"],
        "stages": store.get_stages(job_id),
        "expires_at": job["expires_at"],
        "access_role": job["access_role"],
    }
    if job["error"]:
        body["error"] = job["error"]
    body["runtime_progress"] = pipeline.job_for(job_id).read("runtime_progress.json")
    return body


@app.get("/api/jobs/{job_id}/report")
def get_report(job_id: str, principal=Depends(auth.current)):
    job = found(job_id, principal)
    if job["status"] in ("PENDING", "RUNNING"):
        raise HTTPException(409, "The report is not ready yet.")
    path = pipeline.job_for(job_id).path(REPORT)
    if not path.exists():
        raise HTTPException(500, "The report could not be produced for this job.")
    report = json.loads(path.read_text())
    report["status"] = job["status"]
    report["stages"] = store.get_stages(job_id)
    report["expires_at"] = job["expires_at"]
    report["analysis_plan"] = "static" if job["access_role"] == "guest" else "full"
    return report


@app.post("/api/jobs/{job_id}/runtime/stop", status_code=202)
def stop_runtime(job_id: str, request: Request, principal=Depends(auth.current)):
    auth.mutation(request, principal)
    auth.member(principal)
    job = found(job_id, principal)
    if job["status"] not in ("PENDING", "RUNNING"):
        raise HTTPException(409, "This assessment has already finished.")
    pipeline.job_for(job_id).write("runtime_cancelled.json", {"cancelled": True})
    auth.audit(principal.owner_key, "runtime.stopped", job_id)
    return {"message": "Runtime testing will stop after the current trial; the static report will still finish."}


@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: str, request: Request, principal=Depends(auth.current)):
    auth.mutation(request, principal)
    auth.member(principal)
    job = found(job_id, principal)
    finished(job)
    store.delete_job(job_id)
    shutil.rmtree(config.JOBS_DIR / job_id, ignore_errors=True)
    auth.audit(principal.owner_key, "assessment.deleted", job_id)


@app.post("/api/jobs/{job_id}/rerun", status_code=201)
def rerun_job(job_id: str, request: Request, principal=Depends(auth.current)):
    auth.mutation(request, principal)
    auth.member(principal)
    job = found(job_id, principal)
    finished(job)
    original = pipeline.job_for(job_id)
    if not original.path(APK).exists():
        raise HTTPException(409, "The original APK is unavailable. Upload it again.")
    new_id = "job_" + secrets.token_hex(8)
    folder = config.JOBS_DIR / new_id
    folder.mkdir(parents=True)
    try:
        shutil.copyfile(original.path(APK), folder / APK)
        has_source = original.path(SOURCE).exists()
        if has_source:
            shutil.copyfile(original.path(SOURCE), folder / SOURCE)
        if original.path("runtime_options.json").exists():
            shutil.copyfile(original.path("runtime_options.json"), folder / "runtime_options.json")
        access.create(new_id, job["app_name"], has_source, principal, request)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    auth.audit(
        principal.owner_key,
        "assessment.rerun",
        new_id,
        f"Original assessment: {job_id}",
    )
    runner.submit(new_id)
    return {"job_id": new_id}


def finished(job):
    if job["status"] in ("PENDING", "RUNNING"):
        raise HTTPException(
            409, "This job is still running. Wait until it has finished."
        )


def found(job_id, principal):
    return auth.visible(store.get_job(job_id), principal)


def save(upload, path, what):
    size = 0
    with open(path, "wb") as out:
        while chunk := upload.file.read(CHUNK):
            size += len(chunk)
            validation.check_size(size, what)
            out.write(chunk)
