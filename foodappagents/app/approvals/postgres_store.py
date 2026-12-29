"""Phase 4.1 — Durable Neon/Postgres Approval, Refund-Claim & Idempotency Store.

Automatically used by `get_approval_store()` when `DATABASE_URL` is configured
so Cloud Run container restarts never lose pending HITL approvals, 7-day repeat
refund history, or idempotency keys.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from app.core.logging import get_logger

logger = get_logger(__name__)
ApprovalStatus = Literal["PENDING", "APPROVED", "REJECTED"]

_DDL = """
CREATE TABLE IF NOT EXISTS agent_approvals (
    approval_id     TEXT PRIMARY KEY,
    thread_id       TEXT NOT NULL,
    user_id         TEXT NOT NULL,
    pending_actions JSONB NOT NULL,
    status          TEXT NOT NULL DEFAULT 'PENDING',
    decided_by      TEXT,
    created_at      TIMESTAMPTZ NOT NULL,
    decided_at      TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_agent_approvals_status
    ON agent_approvals (status, created_at DESC);

CREATE TABLE IF NOT EXISTS agent_refund_claims (
    id         BIGSERIAL PRIMARY KEY,
    user_id    TEXT NOT NULL,
    order_id   TEXT NOT NULL,
    payment_id TEXT NOT NULL,
    amount     DOUBLE PRECISION NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_refund_claims_user
    ON agent_refund_claims (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS agent_idempotency_keys (
    idem_key    TEXT PRIMARY KEY,
    action      TEXT NOT NULL,
    result_json JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL
);
"""


class PostgresApprovalStore:
    """Drop-in Postgres replacement for SQLite ApprovalStore."""

    def __init__(self, database_url: str) -> None:
        import psycopg2
        from psycopg2.extras import RealDictCursor

        self._psycopg2 = psycopg2
        self._cursor_cls = RealDictCursor
        self._database_url = database_url
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(_DDL)
            conn.commit()
        logger.info("approval_store_backend_selected", extra={"extra_data": {"backend": "postgres"}})

    def _connect(self):
        return self._psycopg2.connect(self._database_url)

    def create(
        self,
        thread_id: str,
        user_id: str,
        pending_actions: list[dict[str, Any]],
    ) -> str:
        approval_id = f"APR-{uuid.uuid4().hex[:8].upper()}"
        now = datetime.now(timezone.utc)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO agent_approvals
                    (approval_id, thread_id, user_id, pending_actions, status, created_at)
                VALUES (%s, %s, %s, %s::jsonb, 'PENDING', %s)
                """,
                (approval_id, thread_id, user_id, json.dumps(pending_actions), now),
            )
            conn.commit()
        return approval_id

    def get(self, approval_id: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor(cursor_factory=self._cursor_cls) as cur:
            cur.execute("SELECT * FROM agent_approvals WHERE approval_id = %s", (approval_id,))
            row = cur.fetchone()
        if not row:
            return None
        data = dict(row)
        data["created_at"] = str(data["created_at"])
        if data.get("decided_at"):
            data["decided_at"] = str(data["decided_at"])
        return data

    def list_pending(self) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor(cursor_factory=self._cursor_cls) as cur:
            cur.execute(
                "SELECT * FROM agent_approvals WHERE status = 'PENDING' ORDER BY created_at DESC"
            )
            rows = cur.fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["created_at"] = str(item["created_at"])
            results.append(item)
        return results

    def mark_decided(self, approval_id: str, status: ApprovalStatus, decided_by: str) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE agent_approvals SET status = %s, decided_by = %s, decided_at = %s
                WHERE approval_id = %s
                """,
                (status, decided_by, datetime.now(timezone.utc), approval_id),
            )
            conn.commit()

    def record_refund_claim(
        self,
        user_id: str,
        order_id: str,
        payment_id: str,
        amount: float,
    ) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO agent_refund_claims (user_id, order_id, payment_id, amount, created_at)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, order_id, payment_id, amount, datetime.now(timezone.utc)),
            )
            conn.commit()

    def count_recent_refund_claims(self, user_id: str, days: int = 7) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM agent_refund_claims WHERE user_id = %s AND created_at >= %s",
                (user_id, cutoff),
            )
            executed = cur.fetchone()[0]
            cur.execute(
                """
                SELECT COUNT(*) FROM agent_approvals
                WHERE user_id = %s
                  AND status = 'PENDING'
                  AND created_at >= %s
                  AND pending_actions::text LIKE '%%"request_refund"%%'
                """,
                (user_id, cutoff),
            )
            pending = cur.fetchone()[0]
        return int(executed) + int(pending)

    def get_idempotent_result(self, idem_key: str) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT result_json FROM agent_idempotency_keys WHERE idem_key = %s",
                (idem_key,),
            )
            row = cur.fetchone()
        return row[0] if row else None

    def save_idempotent_result(self, idem_key: str, action: str, result: dict[str, Any]) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO agent_idempotency_keys (idem_key, action, result_json, created_at)
                VALUES (%s, %s, %s::jsonb, %s)
                ON CONFLICT (idem_key) DO UPDATE SET result_json = EXCLUDED.result_json
                """,
                (idem_key, action, json.dumps(result), datetime.now(timezone.utc)),
            )
            conn.commit()
