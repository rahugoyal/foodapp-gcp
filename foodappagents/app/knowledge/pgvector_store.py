"""Phase 3.3 — Optional Neon/Postgres pgvector store for policy chunks.

Enabled when `POLICY_VECTOR_BACKEND=pgvector` and `DATABASE_URL` is set.
Falls back cleanly to InMemoryVectorStore when not configured so offline
evals and CI never require a live database.
"""

from __future__ import annotations

import hashlib
from typing import Any

from app.core.logging import get_logger
from app.knowledge.base import PolicyChunk

logger = get_logger(__name__)

EMBEDDING_DIM = 384  # BAAI/bge-small-en-v1.5

_DDL = f"""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS policy_chunks (
    chunk_id       TEXT PRIMARY KEY,
    policy_id      TEXT NOT NULL,
    policy_version TEXT NOT NULL DEFAULT 'v1.0',
    effective_date TEXT NOT NULL DEFAULT '2026-12-01',
    title          TEXT NOT NULL,
    section        TEXT NOT NULL,
    content        TEXT NOT NULL,
    parent_content TEXT,
    source_format  TEXT NOT NULL,
    embedding      vector({EMBEDDING_DIM}) NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_policy_chunks_version
    ON policy_chunks (policy_id, policy_version);
"""


def _chunk_id(chunk: PolicyChunk) -> str:
    raw = f"{chunk.policy_id}|{chunk.policy_version}|{chunk.section}|{chunk.content}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


class PgVectorPolicyStore:
    """Persistent cosine-similarity vector store backed by Neon/Postgres pgvector."""

    def __init__(self, database_url: str, embeddings: Any) -> None:
        import psycopg2  # Lazy import so memory mode needs zero psycopg2

        self._psycopg2 = psycopg2
        self._database_url = database_url
        self._embeddings = embeddings
        self._ensure_schema()

    def _connect(self):
        return self._psycopg2.connect(self._database_url)

    def _ensure_schema(self) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(_DDL)
            conn.commit()

    def sync_chunks(self, chunks: list[PolicyChunk], parent_map: dict[str, str] | None = None) -> int:
        """Embed & insert only chunks not already stored (idempotent across restarts)."""
        if not chunks:
            return 0

        ids = [_chunk_id(c) for c in chunks]
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT chunk_id FROM policy_chunks WHERE chunk_id = ANY(%s)",
                (ids,),
            )
            existing = {row[0] for row in cur.fetchall()}

            to_insert = [
                (cid, c) for cid, c in zip(ids, chunks) if cid not in existing
            ]
            if not to_insert:
                logger.info("pgvector_sync_skipped", extra={"extra_data": {"cached": len(existing)}})
                return 0

            texts = [f"{c.policy_id} {c.title} | {c.section}\n{c.content}" for _, c in to_insert]
            vectors = self._embeddings.embed_documents(texts)

            for (cid, c), vec in zip(to_insert, vectors):
                parent_text = (parent_map or {}).get(cid, c.content)
                cur.execute(
                    """
                    INSERT INTO policy_chunks
                        (chunk_id, policy_id, policy_version, effective_date,
                         title, section, content, parent_content, source_format, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
                    ON CONFLICT (chunk_id) DO NOTHING
                    """,
                    (
                        cid,
                        c.policy_id,
                        c.policy_version,
                        c.effective_date,
                        c.title,
                        c.section,
                        c.content,
                        parent_text,
                        c.source_format,
                        _vector_literal(vec),
                    ),
                )
            conn.commit()
            logger.info("pgvector_synced", extra={"extra_data": {"inserted": len(to_insert)}})
            return len(to_insert)

    def search_chunks(self, query: str, top_k: int = 5) -> list[PolicyChunk]:
        q_vec = _vector_literal(self._embeddings.embed_query(query))
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT policy_id, title, section,
                       COALESCE(parent_content, content) AS content,
                       source_format, policy_version, effective_date,
                       1 - (embedding <=> %s::vector) AS score
                FROM policy_chunks
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (q_vec, q_vec, top_k),
            )
            rows = cur.fetchall()

        return [
            PolicyChunk(
                policy_id=r[0],
                title=r[1],
                section=r[2],
                content=r[3],
                source_format=r[4],
                policy_version=r[5],
                effective_date=r[6],
                score=round(float(r[7]), 4),
            )
            for r in rows
        ]
