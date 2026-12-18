"""Authentication helpers: scrypt password hashing and SQLite/MySQL-backed bearer sessions."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import get_db

bearer_scheme = HTTPBearer(auto_error=False)

ALLOWED_EMPLOYEE_IDS: frozenset[str] = frozenset({
    "23281A0581",
    "23281A05B0",
    "23281A05C0",
    "23281A05B9",
})


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_password(password: str, salt: str | None = None) -> str:
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=bytes.fromhex(salt_hex),
        n=16384,
        r=8,
        p=1,
        dklen=32,
    )
    return f"scrypt${salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, _ = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        candidate = hash_password(password, salt=salt_hex)
        return hmac.compare_digest(candidate, stored_hash)
    except Exception:
        return False


def create_session(user_id: int, db_path: Path | None = None) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = (now + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_db(db_path) as conn:
        conn.execute(
            "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (token, user_id, expires, now.strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
    return token


def ensure_default_demo_user(db_path: Path | None = None) -> None:
    """Keep initialization hook clean without occupying whitelisted Employee IDs."""
    return None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )

    token = credentials.credentials.strip()
    now_iso = _now_iso()
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.employee_id, u.full_name, u.email, u.role,
                   u.avatar_data, u.theme_mode, u.created_at, s.expires_at
            FROM sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session. Please sign in again.",
        )
    if row["expires_at"] < now_iso:
        with get_db() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )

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
