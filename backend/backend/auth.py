"""Cookie sessions and role policy. Passwords use Argon2id; session IDs are hashed.

Anonymous users have a browser session, not an account. API callers first GET
/api/auth/session and send its csrf_token as X-CSRF-Token on every mutation.
"""

import hashlib
import re
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Header, HTTPException, Request, Response

from backend import config, store

COOKIE = "touchstone_session"
PASSWORDS = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
DUMMY_HASH = PASSWORDS.hash(secrets.token_urlsafe(32))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
 id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
 name TEXT NOT NULL, password_hash TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('registered','admin')),
 disabled INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
 token_hash TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id),
 guest_id TEXT NOT NULL, csrf_token TEXT NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usage_events (
 id INTEGER PRIMARY KEY, owner_key TEXT NOT NULL, ip_key TEXT,
 access_role TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS usage_owner_date ON usage_events(owner_key, created_at);
CREATE INDEX IF NOT EXISTS usage_ip_date ON usage_events(ip_key, created_at);
CREATE TABLE IF NOT EXISTS auth_attempts (
 bucket TEXT PRIMARY KEY, started_at TEXT NOT NULL, count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
 id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, actor TEXT NOT NULL,
 action TEXT NOT NULL, target TEXT NOT NULL, detail TEXT NOT NULL DEFAULT ''
);
"""


def init():
    with store.connect() as db:
        db.executescript(SCHEMA)


def utcnow():
    return datetime.now(timezone.utc)


def stamp(value=None):
    return (value or utcnow()).isoformat(timespec="seconds").replace("+00:00", "Z")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


@dataclass
class Principal:
    token_hash: str
    csrf_token: str
    guest_id: str
    user: dict | None = None

    @property
    def role(self):
        return self.user["role"] if self.user else "guest"

    @property
    def owner_key(self):
        return "user:" + self.user["id"] if self.user else "guest:" + self.guest_id


def public_user(user):
    return {
        k: user[k] for k in ("id", "email", "name", "role", "disabled", "created_at")
    }


def issue(response, user=None, guest_id=None):
    token = secrets.token_urlsafe(32)
    principal = Principal(
        digest(token),
        secrets.token_urlsafe(32),
        guest_id or secrets.token_hex(24),
        user,
    )
    seconds = config.SESSION_HOURS * 3600 if user else 30 * 24 * 3600
    with store.connect() as db:
        db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, ?)",
            (
                principal.token_hash,
                user["id"] if user else None,
                principal.guest_id,
                principal.csrf_token,
                stamp(utcnow() + timedelta(seconds=seconds)),
            ),
        )
    response.set_cookie(
        COOKIE,
        token,
        max_age=seconds,
        httponly=True,
        secure=config.SECURE_COOKIES,
        samesite="lax",
        path="/",
    )
    return principal


def current(
    request: Request,
    response: Response,
    _csrf_token: str | None = Header(
        default=None,
        alias="X-CSRF-Token",
        description="Required on mutations. Obtain it from GET /api/auth/session.",
    ),
):
    token = request.cookies.get(COOKIE, "")
    principal = None
    with store.connect() as db:
        row = (
            db.execute(
                "SELECT * FROM sessions WHERE token_hash = ? AND expires_at > ?",
                (digest(token), stamp()),
            ).fetchone()
            if token
            else None
        )
        if row:
            user = (
                db.execute(
                    "SELECT * FROM users WHERE id = ?", (row["user_id"],)
                ).fetchone()
                if row["user_id"]
                else None
            )
            if row["user_id"] and (not user or user["disabled"]):
                db.execute(
                    "DELETE FROM sessions WHERE token_hash = ?", (row["token_hash"],)
                )
            else:
                principal = Principal(
                    row["token_hash"],
                    row["csrf_token"],
                    row["guest_id"],
                    dict(user) if user else None,
                )
    if principal:
        return principal
    # A revoked cookie must produce a 401 on API calls so the interface clears
    # its old account state. Only the session bootstrap may replace it.
    if token and request.url.path != "/api/auth/session":
        raise HTTPException(
            401,
            "Your session expired or was revoked. Refresh the page and sign in again.",
        )
    return issue(response)


def mutation(request, principal):
    supplied = request.headers.get("x-csrf-token", "")
    if not supplied or not secrets.compare_digest(supplied, principal.csrf_token):
        raise HTTPException(
            403, "The session changed or expired. Refresh the page and try again."
        )
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site requests are not allowed.")
    origin = request.headers.get("origin")
    if origin:
        expected = (
            config.PUBLIC_ORIGIN
            or f"{request.url.scheme}://{request.headers.get('host', '')}"
        )
        if origin.rstrip("/") != expected:
            raise HTTPException(403, "This request came from an unrecognised origin.")


def admin(principal):
    if principal.role != "admin":
        raise HTTPException(403, "An administrator account is required.")


def member(principal):
    if principal.role == "guest":
        raise HTTPException(403, "Sign in to a registered account to use this feature.")


def visible(job, principal):
    if job is None or (
        principal.role != "admin" and job["owner_key"] != principal.owner_key
    ):
        raise HTTPException(404, "Assessment not found.")
    if (
        job.get("expires_at")
        and job["expires_at"] <= stamp()
        and job["status"] not in ("PENDING", "RUNNING")
    ):
        raise HTTPException(404, "This assessment has expired.")
    return job


def validate_account(name, email, password):
    name, email = name.strip(), email.strip().lower()
    if not 1 <= len(name) <= 80:
        raise HTTPException(400, "Enter a name with 1 to 80 characters.")
    if len(email) > 254 or not re.fullmatch(
        r"[^@\s]{1,64}@[^@\s.]+(?:\.[^@\s.]+)+", email
    ):
        raise HTTPException(400, "Enter a valid email address.")
    if not 12 <= len(password) <= 128:
        raise HTTPException(400, "Use a password with 12 to 128 characters.")
    return name, email


def create_user(name, email, password, role="registered"):
    name, email = validate_account(name, email, password)
    user_id = "usr_" + secrets.token_hex(12)
    password_hash = PASSWORDS.hash(password)
    try:
        with store.connect() as db:
            db.execute(
                "INSERT INTO users (id,email,name,password_hash,role,created_at) VALUES (?,?,?,?,?,?)",
                (user_id, email, name, password_hash, role, stamp()),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(
            409, "An account could not be created with those details. Try signing in."
        )
    with store.connect() as db:
        return dict(
            db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        )


def authenticate(email, password):
    with store.connect() as db:
        row = db.execute(
            "SELECT * FROM users WHERE email = ? COLLATE NOCASE", (email.strip(),)
        ).fetchone()
    try:
        ok = PASSWORDS.verify(row["password_hash"] if row else DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        ok = False
    if not row or not ok or row["disabled"]:
        raise HTTPException(
            401, "The email or password is incorrect, or the account is unavailable."
        )
    if PASSWORDS.check_needs_rehash(row["password_hash"]):
        with store.connect() as db:
            db.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (PASSWORDS.hash(password), row["id"]),
            )
    return dict(row)


def revoke(principal):
    with store.connect() as db:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (principal.token_hash,))


def ip_key(request):
    # Hash only the socket peer, never untrusted forwarded headers. A deployment
    # behind a trusted proxy must configure the ASGI server's proxy allow-list.
    return digest(request.client.host if request.client else "unknown")


def throttle(request, email="", action="login"):
    buckets = [f"{action}:ip:{ip_key(request)}"]
    if email:
        buckets.append(f"{action}:email:{digest(email.strip().lower())}")
    cutoff = stamp(utcnow() - timedelta(minutes=15))
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        for bucket in buckets:
            row = db.execute(
                "SELECT * FROM auth_attempts WHERE bucket = ?", (bucket,)
            ).fetchone()
            if row and row["started_at"] > cutoff and row["count"] >= 20:
                raise HTTPException(
                    429, "Too many attempts. Please try again in 15 minutes."
                )
        for bucket in buckets:
            db.execute(
                "INSERT INTO auth_attempts VALUES (?, ?, 1) ON CONFLICT(bucket) DO UPDATE SET "
                "count = CASE WHEN started_at <= ? THEN 1 ELSE count + 1 END, "
                "started_at = CASE WHEN started_at <= ? THEN excluded.started_at ELSE started_at END",
                (bucket, stamp(), cutoff, cutoff),
            )


def quota(db, principal, request, reserve=False):
    day = stamp(utcnow().replace(hour=0, minute=0, second=0, microsecond=0))
    used = db.execute(
        "SELECT count(*) FROM usage_events WHERE owner_key = ? AND created_at >= ?",
        (principal.owner_key, day),
    ).fetchone()[0]
    limit = (
        None
        if principal.role == "admin"
        else (
            config.GUEST_DAILY_LIMIT
            if principal.role == "guest"
            else config.REGISTERED_DAILY_LIMIT
        )
    )
    ip_used = (
        db.execute(
            "SELECT count(*) FROM usage_events WHERE ip_key = ? AND access_role = 'guest' AND created_at >= ?",
            (ip_key(request), day),
        ).fetchone()[0]
        if principal.role == "guest"
        else 0
    )
    effective = max(used, ip_used)
    if reserve:
        if limit is not None and effective >= limit:
            raise HTTPException(
                429,
                f"Your daily upload limit ({limit}) has been reached. It resets at midnight UTC.",
            )
        db.execute(
            "INSERT INTO usage_events(owner_key,ip_key,access_role,created_at) VALUES (?,?,?,?)",
            (principal.owner_key, ip_key(request), principal.role, stamp()),
        )
    return {
        "used": effective,
        "limit": limit,
        "remaining": max(0, limit - effective) if limit is not None else None,
        "resets_at": stamp(
            utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            + timedelta(days=1)
        ),
    }


def describe(principal, request):
    with store.connect() as db:
        usage = quota(db, principal, request)
    return {
        "role": principal.role,
        "user": public_user(principal.user) if principal.user else None,
        "csrf_token": principal.csrf_token,
        "workspace_key": principal.owner_key,
        "permissions": {
            "source_upload": principal.role != "guest",
            "delete_jobs": principal.role != "guest",
            "rerun_jobs": principal.role != "guest",
            "admin": principal.role == "admin",
            "analysis": "static" if principal.role == "guest" else "full",
        },
        "usage": usage,
        "retention_days": 1
        if principal.role == "guest"
        else config.REGISTERED_RETENTION_DAYS,
        "registered_retention_days": config.REGISTERED_RETENTION_DAYS,
        "runtime_available": principal.role != "guest",
        "agent_available": False,
    }


def audit(actor, action, target="", detail=""):
    with store.connect() as db:
        db.execute(
            "INSERT INTO audit_events(created_at,actor,action,target,detail) VALUES (?,?,?,?,?)",
            (stamp(), actor, action, target, detail),
        )
