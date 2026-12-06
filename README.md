# Touchstone

**Touchstone: Biometric Authentication Security Assessment Tool.** Final Year Project FYP-26-S4-08 (CSIT321, University of Wollongong, delivered through SIM).

An Android developer uploads their own app as an APK and gets back a security report on its biometric authentication: implementation weaknesses found by static inspection, timing side channels measured at runtime, and a recommended fix for each finding. Rules and statistics decide every finding, never a language model, so the same app always gives the same report.

Honest limits: apps never receive raw biometric templates; emulator timing does not reproduce hardware sensor timing; a statistically significant timing difference is evidence to investigate, not proof of an exploitable vulnerability.

Only analyse apps you built, open-source apps whose licence allows it, or apps whose owner has given permission.

## Layout

| Folder | What is in it |
|---|---|
| `backend/` | The pipeline and the static engine |
| `backend/rules/` | One file per static check, and the list of checks that run (see its README) |
| `remediation/` | Fix advice for each check (`templates.yaml`) |
| `frontend/` | The web app (React and TypeScript) |
| `testapps/` | Android test apps with known weaknesses, such as Bio-V |
| `analysis/` | Spike code from the feasibility work |
| `tests/` | Python tests, run on every pull request |
| `docs/` | The API contract and the code guide |

## Running the tests

Python 3.12, from the repository root:

```sh
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pytest
```

## Running the backend

From the repository root, with the virtual environment set up as above:

```sh
.venv/bin/uvicorn backend.app:app --reload
```

The API runs at http://localhost:8000; its interactive documentation is at http://localhost:8000/docs. Uploads, job folders and the database go in `data/`, which is not committed.

## Running the frontend

Node 20 or later, from `frontend/`: `npm install`, then open http://localhost:5173 after one of:

- `npm run dev:real`: the pages use the backend. Start the backend first (see above); the dev server forwards `/api` requests to it.
- `npm run dev`: the pages use built-in demonstration data, with no backend needed.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Every change goes through a pull request.

## Team
Shawn
Yihong
Yee Ren
Nicholas
Yarzar

this is some text
