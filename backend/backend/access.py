"""Assessment ownership, atomic upload quotas and retention maintenance."""

import shutil
from datetime import timedelta

from backend import auth, config, pipeline, store


def create(job_id, name, has_source, principal, request):
    expiry = auth.stamp(
        auth.utcnow()
        + timedelta(
            days=1 if principal.role == "guest" else config.REGISTERED_RETENTION_DAYS
        )
    )
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        auth.quota(db, principal, request, reserve=True)
        db.execute(
            "INSERT INTO jobs(job_id,status,app_name,created_at,consent,has_source,owner_key,access_role,expires_at) "
            "VALUES (?,'PENDING',?,?,1,?,?,?,?)",
            (
                job_id,
                name,
                auth.stamp(),
                int(has_source),
                principal.owner_key,
                principal.role,
                expiry,
            ),
        )
        db.executemany(
            "INSERT INTO stages(job_id,position,name,state) VALUES (?,?,?,'PENDING')",
            [(job_id, i, name) for i, name in enumerate(pipeline.STAGE_NAMES)],
        )
    auth.audit(principal.owner_key, "assessment.created", job_id, principal.role)


def list_jobs(principal):
    with store.connect() as db:
        rows = db.execute(
            "SELECT j.*, u.email AS owner_email FROM jobs j LEFT JOIN users u ON j.owner_key = 'user:' || u.id "
            "WHERE (j.expires_at IS NULL OR j.expires_at > ? OR j.status IN ('PENDING','RUNNING')) "
            + ("" if principal.role == "admin" else "AND j.owner_key = ? ")
            + "ORDER BY j.created_at DESC",
            (auth.stamp(),)
            if principal.role == "admin"
            else (auth.stamp(), principal.owner_key),
        ).fetchall()
    return [
        {
            "job_id": r["job_id"],
            "status": r["status"],
            "app_name": r["app_name"],
            "created_at": r["created_at"],
            "expires_at": r["expires_at"],
            "access_role": r["access_role"],
            **(
                {
                    "owner_label": r["owner_email"]
                    or ("Guest browser" if r["owner_key"] else "Legacy assessment")
                }
                if principal.role == "admin"
                else {}
            ),
        }
        for r in rows
    ]


def maintenance(actor="system"):
    """Expire finished jobs. The same policy covers admins and registered users.

    Old jobs with no owner/expiry use the registered retention period. They
    are never assigned to whoever first opens the browser after upgrading.
    """
    legacy_cutoff = auth.stamp(
        auth.utcnow() - timedelta(days=config.REGISTERED_RETENTION_DAYS)
    )
    with store.connect() as db:
        rows = db.execute(
            "SELECT job_id FROM jobs WHERE status NOT IN ('PENDING','RUNNING') AND "
            "((expires_at IS NOT NULL AND expires_at <= ?) OR (expires_at IS NULL AND created_at <= ?))",
            (auth.stamp(), legacy_cutoff),
        ).fetchall()
    deleted = 0
    for row in rows:
        store.delete_job(row["job_id"])
        shutil.rmtree(config.JOBS_DIR / row["job_id"], ignore_errors=True)
        auth.audit(actor, "assessment.expired", row["job_id"])
        deleted += 1
    with store.connect() as db:
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (auth.stamp(),))
        db.execute(
            "DELETE FROM usage_events WHERE created_at < ?",
            (auth.stamp(auth.utcnow() - timedelta(days=2)),),
        )
        db.execute(
            "DELETE FROM auth_attempts WHERE started_at < ?",
            (auth.stamp(auth.utcnow() - timedelta(days=1)),),
        )
        db.execute(
            "DELETE FROM audit_events WHERE created_at < ?",
            (auth.stamp(auth.utcnow() - timedelta(days=90)),),
        )
    return deleted
