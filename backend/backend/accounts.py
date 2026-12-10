"""Authentication and administrative API routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from backend import access, auth, config, store

router = APIRouter(prefix="/api")


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class Registration(Credentials):
    name: str = Field(min_length=1, max_length=80)


class UserState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    disabled: StrictBool


@router.get("/auth/session")
def session(request: Request, response: Response, principal=Depends(auth.current)):
    response.headers["Cache-Control"] = "no-store"
    return auth.describe(principal, request)


@router.post("/auth/register", status_code=201)
def register(
    body: Registration,
    request: Request,
    response: Response,
    principal=Depends(auth.current),
):
    auth.mutation(request, principal)
    if principal.user:
        raise HTTPException(409, "Log out before creating another account.")
    auth.throttle(request, body.email, "register")
    user = auth.create_user(body.name, body.email, body.password)
    auth.revoke(principal)
    signed_in = auth.issue(response, user, principal.guest_id)
    auth.audit(signed_in.owner_key, "account.registered", user["id"])
    response.headers["Cache-Control"] = "no-store"
    return auth.describe(signed_in, request)


@router.post("/auth/login")
def login(
    body: Credentials,
    request: Request,
    response: Response,
    principal=Depends(auth.current),
):
    auth.mutation(request, principal)
    auth.throttle(request, body.email)
    try:
        user = auth.authenticate(body.email, body.password)
    except HTTPException:
        auth.audit(principal.owner_key, "login.failed")
        raise
    auth.revoke(principal)
    signed_in = auth.issue(response, user, principal.guest_id)
    auth.audit(signed_in.owner_key, "login.succeeded", user["id"])
    response.headers["Cache-Control"] = "no-store"
    return auth.describe(signed_in, request)


@router.post("/auth/logout")
def logout(request: Request, response: Response, principal=Depends(auth.current)):
    auth.mutation(request, principal)
    auth.revoke(principal)
    auth.audit(principal.owner_key, "logout")
    guest = auth.issue(response, guest_id=principal.guest_id)
    response.headers["Cache-Control"] = "no-store"
    return auth.describe(guest, request)


@router.get("/admin/users")
def users(principal=Depends(auth.current)):
    auth.admin(principal)
    with store.connect() as db:
        return [
            auth.public_user(dict(row))
            for row in db.execute("SELECT * FROM users ORDER BY created_at DESC")
        ]


@router.patch("/admin/users/{user_id}")
def update_user(
    user_id: str, body: UserState, request: Request, principal=Depends(auth.current)
):
    auth.admin(principal)
    auth.mutation(request, principal)
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Account not found.")
        if body.disabled and user_id == principal.user["id"]:
            raise HTTPException(400, "You cannot disable your own account.")
        if body.disabled and row["role"] == "admin":
            enabled = db.execute(
                "SELECT count(*) FROM users WHERE role = 'admin' AND disabled = 0"
            ).fetchone()[0]
            if enabled <= 1:
                raise HTTPException(
                    400, "At least one administrator must remain enabled."
                )
        db.execute(
            "UPDATE users SET disabled = ? WHERE id = ?", (int(body.disabled), user_id)
        )
        if body.disabled:
            db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        updated = dict(
            db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        )
    auth.audit(
        principal.owner_key,
        "account.disabled" if body.disabled else "account.enabled",
        user_id,
    )
    return auth.public_user(updated)


@router.get("/admin/audit")
def audit(
    limit: int = Query(100, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal=Depends(auth.current),
):
    auth.admin(principal)
    with store.connect() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT * FROM audit_events ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
        ]


@router.get("/admin/retention")
def retention(principal=Depends(auth.current)):
    auth.admin(principal)
    return {
        "guest_hours": 24,
        "registered_days": config.REGISTERED_RETENTION_DAYS,
        "admin_days": config.REGISTERED_RETENTION_DAYS,
        "audit_days": 90,
        "cleanup_interval_minutes": 10,
    }


@router.post("/admin/retention/apply")
def apply_retention(request: Request, principal=Depends(auth.current)):
    auth.admin(principal)
    auth.mutation(request, principal)
    deleted = access.maintenance(principal.owner_key)
    auth.audit(
        principal.owner_key,
        "retention.applied",
        detail=f"Removed {deleted} expired assessments.",
    )
    return {"deleted": deleted}
