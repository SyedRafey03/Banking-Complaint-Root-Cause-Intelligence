"""Authentication routes: Employee ID Whitelist Sign Up, Login, Current User, and Logout."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from ..auth import (
    ALLOWED_EMPLOYEE_IDS,
    bearer_scheme,
    create_session,
    get_current_user,
    hash_password,
    verify_password,
)
from ..db import get_db

router = APIRouter(prefix="/api/auth", tags=["auth"])


class SignUpRequest(BaseModel):
    employee_id: str = Field(..., min_length=4, max_length=32)
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=160)
    role: str = Field(default="Operations & Risk Manager", min_length=2, max_length=80)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    avatar_data: str | None = None
    clear_avatar: bool = False
    theme_mode: Literal["light", "dark"] | None = None


_IMAGE_DATA_URL_RE = re.compile(r"^data:image/(png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=]+$")


def _serialize_user(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "employee_id": row["employee_id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "avatar_data": row["avatar_data"],
        "theme_mode": row["theme_mode"] or "light",
        "created_at": row["created_at"],
    }


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@router.post("/signup", status_code=201)
def signup(payload: SignUpRequest) -> dict[str, Any]:
    emp_id = payload.employee_id.strip().upper()
    if emp_id not in ALLOWED_EMPLOYEE_IDS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Employee ID '{emp_id}' is not authorized to sign up. "
                "Please contact your administrator for an approved Employee ID."
            ),
        )

    email_norm = payload.email.strip().lower()
    if "@" not in email_norm or "." not in email_norm.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    now_iso = _now_iso()
    with get_db() as conn:
        existing_emp = conn.execute(
            "SELECT id FROM users WHERE employee_id = ?", (emp_id,)
        ).fetchone()
        if existing_emp:
            raise HTTPException(
                status_code=409,
                detail=f"Employee ID '{emp_id}' is already registered. Only one signup per Employee ID is allowed.",
            )

        existing_email = conn.execute(
            "SELECT id FROM users WHERE email = ?", (email_norm,)
        ).fetchone()
        if existing_email:
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists.",
            )

        cur = conn.execute(
            """
            INSERT INTO users (employee_id, full_name, email, role, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                emp_id,
                payload.full_name.strip(),
                email_norm,
                payload.role.strip(),
                hash_password(payload.password),
                now_iso,
            ),
        )
        user_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("user", emp_id, "SIGNUP", email_norm, f"Registered Employee {emp_id} ({payload.role.strip()})", now_iso),
        )
        user_row = conn.execute(
            """
            SELECT id, employee_id, full_name, email, role, avatar_data, theme_mode, created_at
            FROM users WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

    token = create_session(user_id)
    return {"token": token, "user": _serialize_user(user_row)}


@router.post("/login")
def login(payload: LoginRequest) -> dict[str, Any]:
    emp_id = payload.identifier.strip().upper()

    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE employee_id = ?",
            (emp_id,),
        ).fetchone()
        if not row or not verify_password(payload.password, row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Employee ID or password.",
            )
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                "user",
                str(row["employee_id"] or row["id"]),
                "LOGIN",
                row["email"],
                "User signed in",
                _now_iso(),
            ),
        )

    token = create_session(int(row["id"]))
    return {"token": token, "user": _serialize_user(row)}


@router.get("/me")
def me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"user": current_user}


@router.patch("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    updates: list[str] = []
    params: list[Any] = []

    if payload.full_name is not None:
        cleaned_name = payload.full_name.strip()
        if len(cleaned_name) < 2:
            raise HTTPException(status_code=400, detail="Employee name must be at least 2 characters.")
        updates.append("full_name = ?")
        params.append(cleaned_name)

    if payload.clear_avatar:
        updates.append("avatar_data = ?")
        params.append(None)
    elif payload.avatar_data is not None:
        avatar = payload.avatar_data.strip()
        if len(avatar) > 1_500_000:
            raise HTTPException(status_code=400, detail="Profile picture is too large (max ~1 MB).")
        if not _IMAGE_DATA_URL_RE.match(avatar):
            raise HTTPException(
                status_code=400,
                detail="Unsupported profile picture format. Please upload a PNG, JPG, WEBP, or GIF image.",
            )
        updates.append("avatar_data = ?")
        params.append(avatar)

    if payload.theme_mode is not None:
        updates.append("theme_mode = ?")
        params.append(payload.theme_mode)

    if not updates:
        raise HTTPException(status_code=400, detail="No profile fields provided to update.")

    params.append(user_id)
    now_iso = _now_iso()
    with get_db() as conn:
        conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                "user",
                str(current_user.get("employee_id") or user_id),
                "PROFILE_UPDATE",
                current_user["email"],
                f"Updated profile fields: {', '.join(u.split(' = ')[0] for u in updates)}",
                now_iso,
            ),
        )
        row = conn.execute(
            """
            SELECT id, employee_id, full_name, email, role, avatar_data, theme_mode, created_at
            FROM users WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

    return {"user": _serialize_user(row)}


@router.post("/logout")
def logout(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict[str, str]:
    if credentials and credentials.credentials:
        with get_db() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (credentials.credentials.strip(),))
    return {"status": "signed_out"}
