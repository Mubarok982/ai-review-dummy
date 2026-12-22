from __future__ import annotations

import logging
import sqlite3
from typing import Any

from app.db import utc_now_iso, write_transaction

logger = logging.getLogger(__name__)


def reconcile_pending_refunds(conn: sqlite3.Connection) -> dict[str, Any]:
    """Memproses refund_logs berstatus 'pending' dengan logging penuh per item."""
    pending_rows = conn.execute(
        """
        SELECT id, order_id, amount_idr, idempotency_key
        FROM refund_logs
        WHERE status = 'pending'
        ORDER BY id ASC
        """
    ).fetchall()

    processed = 0
    failed = 0
    errors: list[dict[str, Any]] = []

    for row in pending_rows:
        log_id = row["id"]
        try:
            with write_transaction(conn):
                order = conn.execute(
                    "SELECT id, amount_idr, refunded_idr FROM orders WHERE id = ?",
                    (row["order_id"],),
                ).fetchone()
                if not order:
                    raise ValueError(f"Order #{row['order_id']} tidak ditemukan.")

                remaining = order["amount_idr"] - order["refunded_idr"]
                if row["amount_idr"] > remaining:
                    raise ValueError(
                        f"Refund pending ({row['amount_idr']}) melebihi sisa order ({remaining})."
                    )

                new_refunded = order["refunded_idr"] + row["amount_idr"]
                new_status = "refunded" if new_refunded >= order["amount_idr"] else "partial_refund"
                conn.execute(
                    "UPDATE orders SET refunded_idr = ?, status = ?, updated_at = ? WHERE id = ?",
                    (new_refunded, new_status, utc_now_iso(), order["id"]),
                )
                conn.execute(
                    "UPDATE refund_logs SET status = 'completed', error_message = NULL WHERE id = ?",
                    (log_id,),
                )
                processed += 1
        except Exception as exc:
            failed += 1
            logger.exception("Gagal merekonsiliasi refund_log id=%s", log_id)
            with write_transaction(conn):
                conn.execute(
                    "UPDATE refund_logs SET status = 'failed', error_message = ? WHERE id = ?",
                    (str(exc)[:300], log_id),
                )
            errors.append({"refund_log_id": log_id, "error": str(exc)})

    return {"total_pending": len(pending_rows), "processed": processed, "failed": failed, "errors": errors}
