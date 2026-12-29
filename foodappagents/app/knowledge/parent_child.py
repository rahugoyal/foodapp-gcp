"""Phase 3.4 — Parent-Child context expansion & optional reranker.

- Parent-Child: search on small precise child chunks, return the richer parent
  section context to the LLM (deduplicated by policy_id + section).
- Reranker: lightweight zero-RAM lexical overlap boost by default, or optional
  `fastembed` Cross-Encoder when `ENABLE_CROSS_ENCODER=true`.
"""

from __future__ import annotations

import re
from dataclasses import replace

from app.core.logging import get_logger
from app.knowledge.base import PolicyChunk

logger = get_logger(__name__)


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1}


def expand_to_parent(
    chunks: list[PolicyChunk],
    all_chunks: list[PolicyChunk],
    max_parent_chars: int = 1200,
) -> list[PolicyChunk]:
    """Expand matched child chunks with sibling chunks from the same policy section."""
    by_section: dict[tuple[str, str], list[str]] = {}
    for c in all_chunks:
        key = (c.policy_id, c.section)
        by_section.setdefault(key, []).append(c.content)

    seen: set[tuple[str, str]] = set()
    expanded: list[PolicyChunk] = []
    for c in chunks:
        key = (c.policy_id, c.section)
        if key in seen:
            continue
        seen.add(key)
        merged = "\n\n".join(by_section.get(key, [c.content]))
        if len(merged) > max_parent_chars:
            merged = merged[:max_parent_chars].rsplit(" ", 1)[0] + "..."
        expanded.append(replace(c, content=merged))
    return expanded


def rerank_chunks(
    query: str,
    chunks: list[PolicyChunk],
    top_k: int = 3,
    use_cross_encoder: bool = False,
) -> list[PolicyChunk]:
    """Rerank candidate chunks using optional Cross-Encoder or lightweight overlap boost."""
    if len(chunks) <= 1:
        return chunks[:top_k]

    if use_cross_encoder:
        try:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            model = TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2")
            docs = [f"{c.title} | {c.section}\n{c.content}" for c in chunks]
            scores = list(model.rerank(query, docs))
            ranked = sorted(
                zip(chunks, scores),
                key=lambda item: item[1],
                reverse=True,
            )[:top_k]
            return [replace(c, score=round(float(s), 4)) for c, s in ranked]
        except Exception as exc:
            logger.warning("cross_encoder_fallback", extra={"extra_data": {"error": str(exc)}})

    # Zero-RAM lexical overlap rerank blended with original RRF score
    q_toks = _tokens(query)
    if not q_toks:
        return chunks[:top_k]

    scored: list[tuple[float, PolicyChunk]] = []
    for c in chunks:
        c_toks = _tokens(f"{c.title} {c.section} {c.content}")
        overlap = len(q_toks & c_toks) / len(q_toks)
        blended = round((0.65 * c.score) + (0.35 * overlap), 4)
        scored.append((blended, replace(c, score=blended)))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [c for _, c in scored[:top_k]]
