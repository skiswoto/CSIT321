# API contract

What the backend sends and receives, for whoever replaces the mock calls in `frontend/src/api/`. The shapes here are taken from the frontend's mock API (`frontend/src/api/types.ts` and `mockApi.ts`), which follows PRD 6.3 (endpoints), 5.1.4 (findings) and 5.1.5 (states). If this file and `types.ts` ever disagree, `types.ts` is what the pages actually use: raise it with Shawn.

The backend (`backend/app.py`) implements these endpoints. The response bodies are fixed by the frontend; run the backend and open http://localhost:8000/docs to try them.

## Demo data or the real backend

Every page gets its data through `frontend/src/api/index.ts`, which uses `mockApi.ts` (demonstration data) or `realApi.ts` (these endpoints). `npm run dev` uses the mock; `npm run dev:real` uses the backend, through the dev server's `/api` proxy to port 8000.

| Function | Endpoint |
|---|---|
| `createJob(request)` | `POST /api/jobs` |
| `getJob(jobId)` | `GET /api/jobs/{job_id}` |
| `getReport(jobId)` | `GET /api/jobs/{job_id}/report` |
| `listJobs()` | `GET /api/jobs` |
| `deleteJob(jobId)` | `DELETE /api/jobs/{job_id}` |

Errors: when the backend refuses a request it answers with an HTTP error status and `{ "detail": "<reason for the developer>" }`. The real module throws `ApiError(detail)`, as the mock does, so the pages show the reason.

## `POST /api/jobs`

Upload an APK and start a job. Sent as `multipart/form-data`:

| Field | Type | Required |
|---|---|---|
| `apk` | file (`.apk`) | yes |
| `source` | file (`.zip`) | no |
| `authorised` | `"true"` | yes: the developer confirms they own the app or may test it |

Response `201`:

```json
{ "job_id": "job_0004" }
```

A rejected file creates no job and returns `400` with the reason, for example `"This is an .aab bundle. Upload a universal APK built from it."` There is no build-type field: the backend reads it from the manifest (DECISIONS T33).

## `GET /api/jobs/{job_id}`

Progress of one job. The frontend polls it while the job runs.

```json
{
  "job_id": "job_0004",
  "status": "RUNNING",
  "stages": [
    { "name": "submit_and_validate", "state": "SUCCESS", "started_at": "2026-12-01T10:00:00Z", "ended_at": "2026-12-01T10:00:02Z" },
    { "name": "static_inspection", "state": "RUNNING", "started_at": "2026-12-01T10:00:02Z" },
    { "name": "environment_setup", "state": "PENDING" },
    { "name": "runtime_tests", "state": "PENDING" },
    { "name": "timing_analysis", "state": "PENDING" },
    { "name": "findings", "state": "PENDING" },
    { "name": "report", "state": "PENDING" }
  ]
}
```

- `status` and each `state`: `PENDING`, `RUNNING`, `SUCCESS`, `PARTIAL`, `FAILED` or `SKIPPED`.
- `stages` always has these seven names, in this order.
- `reason` is present on a stage that is `FAILED`, `PARTIAL` or `SKIPPED`. Until Session 2, stages 3 to 5 are `SKIPPED` with a reason.
- `error` is present on the job when `status` is `FAILED`.
- Unknown `job_id`: `404`.

## `GET /api/jobs/{job_id}/report`

The full report, available once the job has a final state (`SUCCESS`, `PARTIAL` or `FAILED`). Before that: `409` with `"The report is not ready yet."`

```json
{
  "schema_version": "1.0",
  "job_id": "job_0004",
  "status": "PARTIAL",
  "created_at": "2026-12-01T10:00:00Z",
  "consent_confirmed": true,
  "apk": {
    "sha256": "…",
    "input_type": "apk",
    "package": "com.fyp2608.biov",
    "version_name": "1.0",
    "min_sdk": 28,
    "target_sdk": 35
  },
  "environment": null,
  "stages": [ "same seven stage objects as GET /api/jobs/{job_id}" ],
  "analysis_limits": { "obfuscated": false, "native_libs": 0, "dynamic_class_loading": false },
  "findings": [ "Finding objects, below" ],
  "summary": {
    "by_severity": { "CRITICAL": 0, "HIGH": 1, "MEDIUM": 0, "LOW": 0, "INFO": 1 },
    "by_status": { "DETECTED": 2, "NOT_DETECTED": 2, "INCONCLUSIVE": 0, "NEEDS_DYNAMIC_CONFIRMATION": 0, "NOT_APPLICABLE": 0 },
    "by_technique": { "static": 4, "dynamic": 0, "inferred": 0 }
  },
  "remediations": { "SB-02": "Remediation object, below" }
}
```

- `build_type` is `"debug_or_test"`, `"release_like"`, or `null` when the manifest could not be read (DECISIONS T33). The frontend does not show it yet.
- `apk.source_sha256` is present only when source was uploaded; `input_type` is then `"apk_and_source"`.
- `package`, `version_name`, `min_sdk` and `target_sdk` are `null` when the APK could not be read; so is `analysis_limits`.
- `environment` is `null` when stage 3 did not run (every job until Session 2).
- `summary` is counted by the backend; the frontend only shows it. `by_severity` counts `DETECTED` findings only.
- `remediations` holds only the templates this report's findings refer to.

### Finding

```json
{
  "rule_id": "SB-02",
  "title": "Biometric prompt not bound to a cryptographic key",
  "status": "DETECTED",
  "validation_level": "Potential",
  "severity": "HIGH",
  "confidence": "high",
  "technique": "static",
  "evidence": { "file": "com/fyp2608/biov/LaunchPromptActivity", "method": "showPrompt", "snippet": "prompt.authenticate(info)" },
  "affected_component": "com.fyp2608.biov.LaunchPromptActivity",
  "impact": "…",
  "remediation_id": "SB-02",
  "tool": "touchstone",
  "tool_version": "0.1.0",
  "rule_set_version": "0.1.0"
}
```

| Field | Values | When present |
|---|---|---|
| `status` | `DETECTED`, `NOT_DETECTED`, `INCONCLUSIVE`, `NEEDS_DYNAMIC_CONFIRMATION`, `NOT_APPLICABLE` | always |
| `validation_level` | `Potential`, `Needs validation`, `Confirmed`, `Not assessed` | always |
| `severity` | `INFO`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` | `DETECTED` |
| `confidence` | `high`, `medium`, `low` | always |
| `technique` | `static`, `dynamic`, `inferred` | always |
| `evidence` | static: `{ file?, method?, snippet? }`; timing: see `TimingEvidence` in `types.ts` | `DETECTED` |
| `affected_component`, `impact` | text | `DETECTED`, when known |
| `reason`, `next_step` | text | `INCONCLUSIVE`, `NOT_APPLICABLE`, `NEEDS_DYNAMIC_CONFIRMATION` |
| `remediation_id` | a key of `remediations` | `DETECTED`, `NEEDS_DYNAMIC_CONFIRMATION` |

### Remediation

```json
{
  "remediation_id": "SB-02",
  "explanation": "Why the pattern is a problem.",
  "secure_pattern": "The fix, as a short code sketch.",
  "reference": "Documentation, including the OWASP MASVS reference.",
  "retest": "How to check the fix worked.",
  "ai_assisted": true,
  "reviewed": true
}
```

## `GET /api/jobs`

The jobs list for the upload page. PRD 6.3 does not define this shape yet, so it is a proposal.

```json
[
  { "job_id": "job_0004", "status": "RUNNING", "app_name": "app-debug.apk" }
]
```

## `DELETE /api/jobs/{job_id}`

Deletes a finished job: its stages, findings and report, and the uploaded files. Returns `204 No Content`. A job that is still `PENDING` or `RUNNING` returns `409` with a `detail`; an unknown job returns `404`.
