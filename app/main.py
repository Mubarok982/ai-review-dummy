from __future__ import annotations

import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.auth import (
    AuthError,
    ConflictError,
    authenticate_user,
    create_access_token,
    create_user,
    ensure_seed_admin,
    verify_access_token,
)
from app.batch_processor import reconcile_pending_refunds
from app.config import BASE_DIR, load_settings
from app.db import get_connection, init_db
from app.order_service import NotFoundError, create_order, list_orders, list_refund_logs, process_refund

FRONTEND_DIR = BASE_DIR / "frontend"
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,50}$")


class CredentialsRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)


class OrderCreateRequest(BaseModel):
    item_name: str = Field(min_length=1, max_length=120)
    amount_idr: int = Field(gt=0, le=1_000_000_000)


class RefundRequest(BaseModel):
    amount_idr: int = Field(gt=0, le=1_000_000_000)
    idempotency_key: str = Field(min_length=4, max_length=128)


def create_app(
    *,
    db_path: str | Path | None = None,
    token_secret: str | None = None,
) -> FastAPI:
    settings = load_settings(db_path=db_path, token_secret=token_secret)
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db(settings.db_path, settings.migrations_path)
        conn = get_connection(settings.db_path)
        try:
            ensure_seed_admin(conn, settings.seed_admin_username, settings.seed_admin_password)
        finally:
            conn.close()
        yield

    app = FastAPI(title="Order & Refund Sandbox API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings

    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    def get_current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Header Bearer token wajib ada.")
        token = authorization[7:].strip()
        try:
            payload = verify_access_token(token, settings.token_secret)
        except AuthError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
        return {"id": int(payload["sub"]), "username": payload["username"], "role": payload["role"]}

    @app.get("/", include_in_schema=False)
    def serve_dashboard() -> FileResponse:
        index_file = FRONTEND_DIR / "index.html"
        if not index_file.exists():
            raise HTTPException(status_code=404, detail="Frontend belum tersedia.")
        return FileResponse(str(index_file))

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "env": settings.app_env}

    @app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
    def register(body: CredentialsRequest) -> dict[str, Any]:
        if not USERNAME_RE.match(body.username.strip()):
            raise HTTPException(status_code=400, detail="Username hanya boleh huruf, angka, titik, underscore, atau strip.")
        conn = get_connection(settings.db_path)
        try:
            user = create_user(conn, username=body.username, password=body.password, role="user")
        except ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        finally:
            conn.close()
        return user

    @app.post("/api/auth/login")
    def login(body: CredentialsRequest) -> dict[str, Any]:
        conn = get_connection(settings.db_path)
        try:
            user = authenticate_user(conn, username=body.username, password=body.password)
        finally:
            conn.close()
        if not user:
            raise HTTPException(status_code=401, detail="Username atau password salah.")
        token = create_access_token(
            user_id=user["id"],
            username=user["username"],
            role=user["role"],
            secret=settings.token_secret,
            ttl_seconds=settings.token_ttl_seconds,
        )
        return {"access_token": token, "token_type": "bearer", "user": user}

    @app.get("/api/orders")
    def get_orders(actor: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
        conn = get_connection(settings.db_path)
        try:
            return list_orders(conn, actor=actor)
        finally:
            conn.close()

    @app.post("/api/orders", status_code=status.HTTP_201_CREATED)
    def add_order(body: OrderCreateRequest, actor: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        conn = get_connection(settings.db_path)
        try:
            return create_order(conn, user_id=actor["id"], item_name=body.item_name, amount_idr=body.amount_idr)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        finally:
            conn.close()

    @app.post("/api/orders/{order_id}/refund")
    def refund_order(
        order_id: int,
        body: RefundRequest,
        actor: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        conn = get_connection(settings.db_path)
        try:
            return process_refund(
                conn,
                order_id=order_id,
                actor=actor,
                amount_idr=body.amount_idr,
                idempotency_key=body.idempotency_key,
            )
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        finally:
            conn.close()

    @app.get("/api/refunds")
    def get_refunds(actor: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
        conn = get_connection(settings.db_path)
        try:
            return list_refund_logs(conn, actor=actor)
        finally:
            conn.close()

    @app.post("/api/batch/reconcile")
    def run_reconcile(actor: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if actor["role"] != "admin":
            raise HTTPException(status_code=403, detail="Hanya admin yang boleh menjalankan rekonsiliasi batch.")
        conn = get_connection(settings.db_path)
        try:
            return reconcile_pending_refunds(conn)
        finally:
            conn.close()

    return app


app = create_app()
