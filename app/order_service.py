from __future__ import annotations

import sqlite3
from typing import Any

from app.auth import ConflictError
from app.db import utc_now_iso, write_transaction


class NotFoundError(Exception):
    """Resource tidak ditemukan."""


def create_order(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    item_name: str,
    amount_idr: int,
) -> dict[str, Any]:
    if amount_idr <= 0:
        raise ValueError("Nominal order harus lebih besar dari 0.")
    now = utc_now_iso()
    with write_transaction(conn):
        cur = conn.execute(
            """
            INSERT INTO orders (user_id, item_name, amount_idr, refunded_idr, status, created_at, updated_at)
            VALUES (?, ?, ?, 0, 'paid', ?, ?)
            """,
            (user_id, item_name.strip(), amount_idr, now, now),
        )
        order_id = cur.lastrowid
        row = conn.execute(
            """
            SELECT o.id, o.user_id, u.username, o.item_name, o.amount_idr,
                   o.refunded_idr, o.status, o.created_at, o.updated_at
            FROM orders o
            JOIN users u ON u.id = o.user_id
            WHERE o.id = ?
            """,
            (order_id,),
        ).fetchone()
    return dict(row)


def list_orders(conn: sqlite3.Connection, *, actor: dict[str, Any]) -> list[dict[str, Any]]:
    if actor["role"] == "admin":
        rows = conn.execute(
            """
            SELECT o.id, o.user_id, u.username, o.item_name, o.amount_idr,
                   o.refunded_idr, o.status, o.created_at, o.updated_at
            FROM orders o
            JOIN users u ON u.id = o.user_id
            ORDER BY o.id DESC
            """
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT o.id, o.user_id, u.username, o.item_name, o.amount_idr,
                   o.refunded_idr, o.status, o.created_at, o.updated_at
            FROM orders o
            JOIN users u ON u.id = o.user_id
            WHERE o.user_id = ?
            ORDER BY o.id DESC
            """,
            (actor["id"],),
        ).fetchall()
    return [dict(r) for r in rows]


def process_refund(
    conn: sqlite3.Connection,
    *,
    order_id: int,
    actor: dict[str, Any],
    amount_idr: int,
    idempotency_key: str,
) -> dict[str, Any]:
    clean_key = idempotency_key.strip()
    if not clean_key:
        raise ValueError("idempotency_key wajib diisi.")
    if amount_idr <= 0:
        raise ValueError("Nominal refund harus lebih besar dari 0.")

    # Pada PostgreSQL gunakan: SELECT ... FROM orders WHERE id = %s FOR UPDATE;
    with write_transaction(conn):
        existing = conn.execute(
            """
            SELECT id, order_id, amount_idr, idempotency_key, status, created_at
            FROM refund_logs
            WHERE idempotency_key = ?
            """,
            (clean_key,),
        ).fetchone()
        if existing:
            if existing["order_id"] != order_id:
                raise ConflictError("idempotency_key sudah dipakai untuk order lain.")
            order_row = conn.execute(
                "SELECT id, status, amount_idr, refunded_idr FROM orders WHERE id = ?",
                (order_id,),
            ).fetchone()
            return {
                "refund_id": existing["id"],
                "order_id": order_id,
                "amount_idr": existing["amount_idr"],
                "order_status": order_row["status"] if order_row else "unknown",
                "refunded_idr": order_row["refunded_idr"] if order_row else 0,
                "remaining_idr": (order_row["amount_idr"] - order_row["refunded_idr"]) if order_row else 0,
                "idempotency_key": clean_key,
                "idempotent_replay": True,
            }

        order = conn.execute(
            "SELECT id, user_id, amount_idr, refunded_idr, status FROM orders WHERE id = ?",
            (order_id,),
        ).fetchone()
        if not order:
            raise NotFoundError(f"Order #{order_id} tidak ditemukan.")

        if actor["role"] != "admin" and order["user_id"] != actor["id"]:
            raise PermissionError("Tidak diizinkan untuk refund order ini.")

        remaining = order["amount_idr"] - order["refunded_idr"]
        if amount_idr > remaining:
            raise ConflictError(
                f"Nominal refund ({amount_idr}) melebihi sisa yang dapat direfund ({remaining})."
            )

        new_refunded = order["refunded_idr"] + amount_idr
        new_status = "refunded" if new_refunded >= order["amount_idr"] else "partial_refund"
        now = utc_now_iso()

        conn.execute(
            "UPDATE orders SET refunded_idr = ?, status = ?, updated_at = ? WHERE id = ?",
            (new_refunded, new_status, now, order_id),
        )
        cur = conn.execute(
            """
            INSERT INTO refund_logs (order_id, actor_id, amount_idr, idempotency_key, status, created_at)
            VALUES (?, ?, ?, ?, 'completed', ?)
            """,
            (order_id, actor["id"], amount_idr, clean_key, now),
        )

        return {
            "refund_id": cur.lastrowid,
            "order_id": order_id,
            "amount_idr": amount_idr,
            "order_status": new_status,
            "refunded_idr": new_refunded,
            "remaining_idr": order["amount_idr"] - new_refunded,
            "idempotency_key": clean_key,
            "idempotent_replay": False,
        }


def list_refund_logs(
    conn: sqlite3.Connection,
    *,
    actor: dict[str, Any],
) -> list[dict[str, Any]]:
    if actor["role"] == "admin":
        rows = conn.execute(
            """
            SELECT r.id, r.order_id, o.item_name, r.actor_id, u.username AS actor_name,
                   r.amount_idr, r.idempotency_key, r.status, r.error_message, r.created_at
            FROM refund_logs r
            JOIN orders o ON o.id = r.order_id
            JOIN users u ON u.id = r.actor_id
            ORDER BY r.id DESC
            LIMIT 50
            """
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT r.id, r.order_id, o.item_name, r.actor_id, u.username AS actor_name,
                   r.amount_idr, r.idempotency_key, r.status, r.error_message, r.created_at
            FROM refund_logs r
            JOIN orders o ON o.id = r.order_id
            JOIN users u ON u.id = r.actor_id
            WHERE o.user_id = ?
            ORDER BY r.id DESC
            LIMIT 50
            """,
            (actor["id"],),
        ).fetchall()
    return [dict(r) for r in rows]
