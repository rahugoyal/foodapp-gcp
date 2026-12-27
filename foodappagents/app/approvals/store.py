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


@lru_cache(maxsize=1)
def get_approval_store() -> ApprovalStore:
    return ApprovalStore()