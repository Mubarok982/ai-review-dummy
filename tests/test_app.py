from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import create_user
from app.batch_processor import reconcile_pending_refunds
from app.db import get_connection, utc_now_iso
from app.main import create_app


@pytest.fixture()
def client_and_db(tmp_path: Path):
    db_file = tmp_path / "test.db"
    app = create_app(db_path=db_file, token_secret="unit-test-secret-only-not-for-prod")
    with TestClient(app) as client:
        yield client, db_file


def _auth_header(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_register_login_and_order_isolation(client_and_db):
    client, _ = client_and_db
    assert client.post("/api/auth/register", json={"username": "alice", "password": "password123"}).status_code == 201
    assert client.post("/api/auth/register", json={"username": "budi", "password": "password123"}).status_code == 201

    alice_h = _auth_header(client, "alice", "password123")
    budi_h = _auth_header(client, "budi", "password123")

    created = client.post("/api/orders", json={"item_name": "Kopi Susu", "amount_idr": 50000}, headers=alice_h)
    assert created.status_code == 201
    order_id = created.json()["id"]

    assert len(client.get("/api/orders", headers=alice_h).json()) == 1
    assert len(client.get("/api/orders", headers=budi_h).json()) == 0

    forbidden = client.post(
        f"/api/orders/{order_id}/refund",
        json={"amount_idr": 10000, "idempotency_key": "budi-try-1"},
        headers=budi_h,
    )
    assert forbidden.status_code == 403


def test_refund_idempotency_and_concurrent_double_refund(client_and_db):
    client, db_file = client_and_db
    client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
    alice_h = _auth_header(client, "alice", "password123")

    order_id = client.post(
        "/api/orders",
        json={"item_name": "Laptop Stand", "amount_idr": 100000},
        headers=alice_h,
    ).json()["id"]

    first = client.post(
        f"/api/orders/{order_id}/refund",
        json={"amount_idr": 40000, "idempotency_key": "req-idem-001"},
        headers=alice_h,
    )
    replay = client.post(
        f"/api/orders/{order_id}/refund",
        json={"amount_idr": 40000, "idempotency_key": "req-idem-001"},
        headers=alice_h,
    )
    assert first.status_code == 200 and first.json()["idempotent_replay"] is False
    assert replay.status_code == 200 and replay.json()["idempotent_replay"] is True

    def send_refund(idx: int) -> int:
        res = client.post(
            f"/api/orders/{order_id}/refund",
            json={"amount_idr": 60000, "idempotency_key": f"race-key-{idx}"},
            headers=alice_h,
        )
        return res.status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = list(pool.map(send_refund, range(5)))

    assert codes.count(200) == 1, codes

    conn = get_connection(db_file)
    try:
        row = conn.execute("SELECT refunded_idr, status FROM orders WHERE id = ?", (order_id,)).fetchone()
        assert row["refunded_idr"] == 100000
        assert row["status"] == "refunded"
    finally:
        conn.close()


def test_batch_reconcile_logs_failures_and_completes_valid_items(client_and_db, caplog):
    client, db_file = client_and_db
    conn = get_connection(db_file)
    try:
        user = create_user(conn, username="ops_admin", password="strongpassword99", role="admin")
        now = utc_now_iso()
        cur = conn.execute(
            "INSERT INTO orders (user_id, item_name, amount_idr, refunded_idr, status, created_at, updated_at) VALUES (?, ?, ?, 0, 'paid', ?, ?)",
            (user["id"], "Keyboard", 150000, now, now),
        )
        order_id = cur.lastrowid
        conn.execute(
            "INSERT INTO refund_logs (order_id, actor_id, amount_idr, idempotency_key, status, created_at) VALUES (?, ?, 50000, 'pend-ok-1', 'pending', ?)",
            (order_id, user["id"], now),
        )
        conn.execute(
            "INSERT INTO refund_logs (order_id, actor_id, amount_idr, idempotency_key, status, created_at) VALUES (?, ?, 999999, 'pend-bad-1', 'pending', ?)",
            (order_id, user["id"], now),
        )

        with caplog.at_level(logging.ERROR):
            summary = reconcile_pending_refunds(conn)

        assert summary["processed"] == 1
        assert summary["failed"] == 1
        assert any("melebihi sisa" in e["error"] for e in summary["errors"])
        assert "Gagal merekonsiliasi refund_log" in caplog.text
    finally:
        conn.close()

    admin_h = _auth_header(client, "ops_admin", "strongpassword99")
    assert client.post("/api/batch/reconcile", headers=admin_h).status_code == 200
