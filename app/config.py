from __future__ import annotations

import logging
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)
BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    app_env: str
    db_path: Path
    migrations_path: Path
    token_secret: str
    token_ttl_seconds: int
    seed_admin_username: str | None
    seed_admin_password: str | None
    log_level: str


def load_settings(
    *,
    db_path: str | Path | None = None,
    token_secret: str | None = None,
) -> Settings:
    app_env = os.environ.get("APP_ENV", "dev").strip().lower()
    raw_db = db_path or os.environ.get("DB_PATH", str(BASE_DIR / "data" / "app.db"))
    resolved_secret = (token_secret or os.environ.get("TOKEN_SECRET", "")).strip()

    if not resolved_secret:
        if app_env == "prod":
            raise RuntimeError("TOKEN_SECRET wajib diset di environment saat APP_ENV=prod.")
        resolved_secret = secrets.token_urlsafe(32)
        logger.warning("TOKEN_SECRET belum diset; memakai secret sementara untuk mode %s.", app_env)

    try:
        ttl = int(os.environ.get("TOKEN_TTL_SECONDS", "3600"))
    except ValueError:
        ttl = 3600

    admin_user = os.environ.get("SEED_ADMIN_USERNAME", "").strip() or None
    admin_pass = os.environ.get("SEED_ADMIN_PASSWORD", "").strip() or None

    return Settings(
        app_env=app_env,
        db_path=Path(raw_db),
        migrations_path=BASE_DIR / "migrations" / "001_init.sql",
        token_secret=resolved_secret,
        token_ttl_seconds=max(60, ttl),
        seed_admin_username=admin_user,
        seed_admin_password=admin_pass,
        log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    )
