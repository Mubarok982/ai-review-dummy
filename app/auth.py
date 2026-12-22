from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from typing import Any

from app.db import utc_now_iso, write_transaction

PBKDF2_ITERATIONS = 200_000


class AuthError(Exception):
    """Kesalahan autentikasi atau token tidak valid."""


class ConflictError(Exception):
    """Konflik data seperti username duplikat atau saldo refund habis."""


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(raw: str) -> bytes:
    padding = "=" * (-len(raw) % 4)
    return base64.urlsafe_b64decode(raw + padding)


def hash_password(password: str, salt_hex: str | None = None) -> str:
    if not password or len(password) < 8:
        raise ValueError("Password minimal 8 karakter.")
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iter_str, salt_hex, expected_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
    except (ValueError, TypeError):
        return False

    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(digest.hex(), expected_hex)


def create_access_token(
    *,
    user_id: int,
    username: str,
    role: str,
    secret: str,
    ttl_seconds: int,
) -> str:
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "exp": int(time.time()) + ttl_seconds,
    }
    encoded_payload = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), encoded_payload.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded_payload}.{_b64url_encode(sig)}"


def verify_access_token(token: str, secret: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 2:
        raise AuthError("Format token tidak valid.")
    encoded_payload, encoded_sig = parts
    expected_sig = hmac.new(
        secret.encode("utf-8"),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    if not hmac.compare_digest(_b64url_encode(expected_sig), encoded_sig):
        raise AuthError("Signature token tidak valid.")
    try:
        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise AuthError("Payload token rusak.") from exc
    if int(payload.get("exp", 0)) < int(time.time()):
        raise AuthError("Token sudah kedaluwarsa.")
    return payload


def create_user(
    conn: sqlite3.Connection,
    *,
    username: str,
    password: str,
    role: str = "user",
) -> dict[str, Any]:
    clean_user = username.strip().lower()
    if role not in ("user", "admin"):
        raise ValueError("Role tidak valid.")
    password_hash = hash_password(password)
    try:
        with write_transaction(conn):
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                (clean_user, password_hash, role, utc_now_iso()),
            )
            user_id = cur.lastrowid
    except sqlite3.IntegrityError as exc:
        raise ConflictError(f"Username '{clean_user}' sudah terdaftar.") from exc
    return {"id": user_id, "username": clean_user, "role": role}


def authenticate_user(
    conn: sqlite3.Connection,
    *,
    username: str,
    password: str,
) -> dict[str, Any] | None:
    clean_user = username.strip().lower()
    row = conn.execute(
        "SELECT id, username, password_hash, role FROM users WHERE username = ?",
        (clean_user,),
    ).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return None
    return {"id": row["id"], "username": row["username"], "role": row["role"]}


def ensure_seed_admin(conn: sqlite3.Connection, username: str | None, password: str | None) -> None:
    if not username or not password:
        return
    clean_user = username.strip().lower()
    existing = conn.execute("SELECT id FROM users WHERE username = ?", (clean_user,)).fetchone()
    if existing:
        return
    create_user(conn, username=clean_user, password=password, role="admin")
