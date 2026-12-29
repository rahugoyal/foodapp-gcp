import json
import sqlite3
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from app.core.config import BASE_DIR

ApprovalStatus = Literal["PENDING", "APPROVED", "REJECTED"]
DB_PATH = BASE_DIR / "approvals.db"


class ApprovalStore:
    """Persistent SQLite queue for Human-in-the-Loop approvals (swap to Postgres in prod)."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS approvals (
                approval_id TEXT PRIMARY KEY,
                thread_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                pending_actions TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING',
                decided_by TEXT,
                created_at TEXT NOT NULL,
                decided_at TEXT
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS refund_claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                order_id TEXT NOT NULL,
                payment_id TEXT NOT NULL,
                amount REAL NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS idempotency_keys (
                idem_key TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def create(
        self,
        thread_id: str,
        user_id: str,
        pending_actions: list[dict[str, Any]],
    ) -> str:
        approval_id = f"APR-{uuid.uuid4().hex[:8].upper()}"
        self._conn.execute(
            """
            INSERT INTO approvals (approval_id, thread_id, user_id, pending_actions, status, created_at)
            VALUES (?, ?, ?, ?, 'PENDING', ?)
            """,
            (
                approval_id,
                thread_id,
                user_id,
                json.dumps(pending_actions),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self._conn.commit()
        return approval_id

    def get(self, approval_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM approvals WHERE approval_id = ?", (approval_id,)
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["pending_actions"] = json.loads(data["pending_actions"])
        return data

    def list_pending(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM approvals WHERE status = 'PENDING' ORDER BY created_at DESC"
        ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["pending_actions"] = json.loads(item["pending_actions"])
            results.append(item)
        return results

    def mark_decided(self, approval_id: str, status: ApprovalStatus, decided_by: str) -> None:
        self._conn.execute(
            """
            UPDATE approvals SET status = ?, decided_by = ?, decided_at = ?
            WHERE approval_id = ?
            """,
            (status, decided_by, datetime.now(timezone.utc).isoformat(), approval_id),
        )
        self._conn.commit()

    def record_refund_claim(
        self,
        user_id: str,
        order_id: str,
        payment_id: str,
        amount: float,
    ) -> None:
        """Record an executed refund so 7-day repeat-claim checks work across restarts."""
        self._conn.execute(
            """
            INSERT INTO refund_claims (user_id, order_id, payment_id, amount, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_id,
                order_id,
                payment_id,
                amount,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self._conn.commit()

    def count_recent_refund_claims(self, user_id: str, days: int = 7) -> int:
        """Count executed refunds + pending refund approvals for a user in the last N days."""
        from datetime import timedelta

        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        executed = self._conn.execute(
            """
            SELECT COUNT(*) FROM refund_claims
            WHERE user_id = ? AND created_at >= ?
            """,
            (user_id, cutoff),
        ).fetchone()[0]
        pending = self._conn.execute(
            """
            SELECT COUNT(*) FROM approvals
            WHERE user_id = ?
              AND status = 'PENDING'
              AND created_at >= ?
              AND pending_actions LIKE '%"request_refund"%'
            """,
            (user_id, cutoff),
        ).fetchone()[0]
        return int(executed) + int(pending)

    def get_idempotent_result(self, idem_key: str) -> dict[str, Any] | None:
        """Return a previously stored mutation result for this idempotency key, if any."""
        row = self._conn.execute(
            "SELECT result_json FROM idempotency_keys WHERE idem_key = ?",
            (idem_key,),
        ).fetchone()
        return json.loads(row["result_json"]) if row else None

    def save_idempotent_result(self, idem_key: str, action: str, result: dict[str, Any]) -> None:
        """Persist a completed write-mutation result so retries never execute it twice."""
        self._conn.execute(
            """
            INSERT OR REPLACE INTO idempotency_keys (idem_key, action, result_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                idem_key,
                action,
                json.dumps(result),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self._conn.commit()


@lru_cache(maxsize=1)
def get_approval_store() -> ApprovalStore:
    from app.core.config import get_settings
    from app.core.logging import get_logger

    settings = get_settings()
    if settings.database_url:
        try:
            from app.approvals.postgres_store import PostgresApprovalStore

            return PostgresApprovalStore(settings.database_url)  # type: ignore[return-value]
        except Exception as exc:
            get_logger(__name__).warning(
                "approval_store_postgres_fallback",
                extra={"extra_data": {"error": str(exc)}},
            )
    return ApprovalStore()