"""The job store: jobs, their seven stages, and their findings (PRD 6.4).

Everything that touches the database goes through this module, so moving
from SQLite to PostgreSQL in Increment 2 changes this file only.
"""

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from backend import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id      TEXT PRIMARY KEY,
    status      TEXT NOT NULL,
    app_name    TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    consent     INTEGER NOT NULL,
    has_source  INTEGER NOT NULL,
    error       TEXT
);
CREATE TABLE IF NOT EXISTS stages (
    job_id      TEXT NOT NULL REFERENCES jobs(job_id),
    position    INTEGER NOT NULL,
    name        TEXT NOT NULL,
    state       TEXT NOT NULL,
    reason      TEXT,
    started_at  TEXT,
    ended_at    TEXT,
    PRIMARY KEY (job_id, position)
);
CREATE TABLE IF NOT EXISTS findings (
    job_id      TEXT NOT NULL REFERENCES jobs(job_id),
    rule_id     TEXT NOT NULL,
    status      TEXT NOT NULL,
    data        TEXT NOT NULL,
    PRIMARY KEY (job_id, rule_id)
);
"""


def now():
    """The current time as ISO 8601 in UTC, as the API sends it."""
    return (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )


def connect():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(config.DB_PATH, timeout=30)
    db.row_factory = sqlite3.Row
    return db


def init():
    with connect() as db:
        db.executescript(SCHEMA)
        # Additive migration: old assessments remain visible to admins only.
        columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
        for name, declaration in {
            "owner_key": "TEXT",
            "access_role": "TEXT NOT NULL DEFAULT 'registered'",
            "expires_at": "TEXT",
        }.items():
            if name not in columns:
                db.execute(f"ALTER TABLE jobs ADD COLUMN {name} {declaration}")


def create_job(job_id, app_name, has_source, stage_names):
    """A new job with every stage PENDING."""
    with connect() as db:
        db.execute(
            "INSERT INTO jobs (job_id, status, app_name, created_at, consent, has_source) VALUES (?, 'PENDING', ?, ?, 1, ?)",
            (job_id, app_name, now(), int(has_source)),
        )
        db.executemany(
            "INSERT INTO stages (job_id, position, name, state) VALUES (?, ?, ?, 'PENDING')",
            [(job_id, i, name) for i, name in enumerate(stage_names)],
        )


def get_job(job_id):
    """The job row as a dict, or None if there is no such job."""
    with connect() as db:
        row = db.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
    return dict(row) if row else None


def list_jobs():
    with connect() as db:
        rows = db.execute(
            "SELECT job_id, status, app_name FROM jobs ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_stages(job_id):
    """The seven stages in order, in the API's shape (PRD 5.1.5)."""
    with connect() as db:
        rows = db.execute(
            "SELECT name, state, reason, started_at, ended_at FROM stages WHERE job_id = ? ORDER BY position",
            (job_id,),
        ).fetchall()
    # Leave out empty fields, as the frontend expects (types.ts, Stage).
    return [
        {key: row[key] for key in row.keys() if row[key] is not None} for row in rows
    ]


def set_job_status(job_id, status, error=None):
    with connect() as db:
        db.execute(
            "UPDATE jobs SET status = ?, error = ? WHERE job_id = ?",
            (status, error, job_id),
        )


def start_report_retention(job_id, role):
    """Keep reports for the policy period after processing finishes."""
    days = 1 if role == "guest" else config.REGISTERED_RETENTION_DAYS
    expiry = (
        (datetime.now(timezone.utc) + timedelta(days=days))
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )
    with connect() as db:
        db.execute("UPDATE jobs SET expires_at = ? WHERE job_id = ?", (expiry, job_id))


def start_stage(job_id, name):
    with connect() as db:
        db.execute(
            "UPDATE stages SET state = 'RUNNING', started_at = ? WHERE job_id = ? AND name = ?",
            (now(), job_id, name),
        )


def finish_stage(job_id, name, state, reason=None):
    with connect() as db:
        db.execute(
            "UPDATE stages SET state = ?, reason = ?, ended_at = ? WHERE job_id = ? AND name = ?",
            (state, reason, now(), job_id, name),
        )


def save_findings(job_id, findings):
    with connect() as db:
        db.execute("DELETE FROM findings WHERE job_id = ?", (job_id,))
        db.executemany(
            "INSERT INTO findings (job_id, rule_id, status, data) VALUES (?, ?, ?, ?)",
            [(job_id, f["rule_id"], f["status"], json.dumps(f)) for f in findings],
        )


def delete_job(job_id):
    """Remove a job and everything recorded for it."""
    with connect() as db:
        db.execute("DELETE FROM findings WHERE job_id = ?", (job_id,))
        db.execute("DELETE FROM stages WHERE job_id = ?", (job_id,))
        db.execute("DELETE FROM jobs WHERE job_id = ?", (job_id,))


def fail_unfinished_jobs():
    """Jobs left PENDING or RUNNING by a server restart end as FAILED (NFR-REL-11)."""
    reason = "The server restarted before this job finished. Submit the app again."
    with connect() as db:
        stuck = [
            r["job_id"]
            for r in db.execute(
                "SELECT job_id FROM jobs WHERE status IN ('PENDING', 'RUNNING')"
            )
        ]
        for job_id in stuck:
            db.execute(
                "UPDATE jobs SET status = 'FAILED', error = ? WHERE job_id = ?",
                (reason, job_id),
            )
            db.execute(
                "UPDATE stages SET state = 'FAILED', reason = ?, ended_at = ? "
                "WHERE job_id = ? AND state IN ('PENDING', 'RUNNING')",
                (reason, now(), job_id),
            )
    return stuck
