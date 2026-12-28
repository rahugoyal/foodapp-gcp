"""Exact + Semantic FAQ cache (public, non-user-specific answers ONLY).

Safety rule (Design Doc §8 & §9):
  - NEVER cache private user data (orders, payments, cart, profile, refunds).
  - Include `policy_version` in keys so policy updates invalidate stale entries.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

import numpy as np
from fastembed import TextEmbedding

from app.core.chat_history import _get_redis
from app.core.logging import get_logger

logger = get_logger(__name__)

POLICY_VERSION = "v1"
EXACT_PREFIX = f"faq_exact:{POLICY_VERSION}:"
SEMANTIC_KEY = f"faq_semantic:{POLICY_VERSION}"
CACHE_TTL_SECONDS = 24 * 60 * 60  # 24 hours
SIMILARITY_THRESHOLD = 0.88
MAX_SEMANTIC_ENTRIES = 200


def normalize_query(text: str) -> str:
    """Lowercase, strip punctuation/extra spaces for reliable exact cache hits."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


class FaqCache:
    """Two-tier public FAQ cache: Redis exact match -> local fastembed semantic match."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        self._embedder: TextEmbedding | None = None
        self._model_name = model_name

    def _embed(self, text: str) -> list[float]:
        if self._embedder is None:
            self._embedder = TextEmbedding(model_name=self._model_name)
        vec = np.array(next(iter(self._embedder.embed([text]))), dtype=np.float32)
        norm = max(float(np.linalg.norm(vec)), 1e-10)
        return (vec / norm).tolist()

    def get(self, query: str) -> tuple[str | None, str | None]:
        """Return (answer, hit_type) where hit_type is 'exact' | 'semantic' | None."""
        norm = normalize_query(query)
        if not norm:
            return None, None

        # 1. Exact Redis match (<2ms, 0 tokens)
        try:
            r = _get_redis()
            exact = r.get(f"{EXACT_PREFIX}{norm}")
            if exact:
                logger.info("faq_cache_hit", extra={"extra_data": {"kind": "exact", "query": norm[:80]}})
                return exact, "exact"

            # 2. Semantic match via cosine similarity (<20ms, 0 tokens)
            raw_entries = r.hgetall(SEMANTIC_KEY)
            if not raw_entries:
                return None, None

            q_vec = np.array(self._embed(norm), dtype=np.float32)
            best_score = 0.0
            best_answer: str | None = None
            for raw_val in raw_entries.values():
                entry: dict[str, Any] = json.loads(raw_val)
                e_vec = np.array(entry["vec"], dtype=np.float32)
                score = float(e_vec @ q_vec)
                if score > best_score:
                    best_score = score
                    best_answer = str(entry["answer"])

            if best_answer and best_score >= SIMILARITY_THRESHOLD:
                logger.info(
                    "faq_cache_hit",
                    extra={
                        "extra_data": {
                            "kind": "semantic",
                            "score": round(best_score, 3),
                            "query": norm[:80],
                        }
                    },
                )
                return best_answer, "semantic"
        except Exception as exc:
            logger.warning("faq_cache_read_failed", extra={"extra_data": {"error": str(exc)}})

        return None, None

    def set(self, query: str, answer: str) -> None:
        """Store a public policy FAQ answer in both exact and semantic Redis caches."""
        norm = normalize_query(query)
        if not norm or not answer.strip():
            return
        try:
            r = _get_redis()
            r.setex(f"{EXACT_PREFIX}{norm}", CACHE_TTL_SECONDS, answer.strip())

            # Cap semantic hash size to keep Redis memory tiny
            if r.hlen(SEMANTIC_KEY) >= MAX_SEMANTIC_ENTRIES:
                r.delete(SEMANTIC_KEY)

            payload = {"query": norm, "answer": answer.strip(), "vec": self._embed(norm)}
            r.hset(SEMANTIC_KEY, norm, json.dumps(payload))
            r.expire(SEMANTIC_KEY, CACHE_TTL_SECONDS)
        except Exception as exc:
            logger.warning("faq_cache_write_failed", extra={"extra_data": {"error": str(exc)}})


@lru_cache(maxsize=1)
def get_faq_cache() -> FaqCache:
    return FaqCache()
