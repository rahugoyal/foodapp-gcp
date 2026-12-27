import re
from functools import lru_cache

from rank_bm25 import BM25Okapi

from app.core.config import get_settings
from app.core.logging import get_logger
from app.knowledge.base import BasePolicyStore, PolicyChunk, PolicyDocument
from app.knowledge.file_store import LocalFilePolicyStore

logger = get_logger(__name__)

# Matches Markdown section headers like "## 2. Refund Approval Thresholds"
SECTION_HEADER_RE = re.compile(r"(?m)^(#{1,3}\s+.+)$")


def _tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens (BM25 expects a list, NOT a set, so term frequency counts!)."""
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1]


def _chunk_document(doc: PolicyDocument) -> list[PolicyChunk]:
    """Split a policy document into clean section-level chunks."""
    parts = SECTION_HEADER_RE.split(doc.content)

    # Fallback if a PDF didn't preserve Markdown "##" headings
    if len(parts) <= 1:
        paragraphs = [p.strip() for p in doc.content.split("\n\n") if len(p.strip()) > 30]
        return [
            PolicyChunk(
                policy_id=doc.policy_id,
                title=doc.title,
                section=f"Part {i + 1}",
                content=p,
                source_format=doc.source_format,
            )
            for i, p in enumerate(paragraphs)
        ]

    chunks: list[PolicyChunk] = []
    current_section = doc.title

    for part in parts:
        text = part.strip()
        if not text:
            continue
        if SECTION_HEADER_RE.match(text):
            current_section = text.lstrip("#").strip()
        elif len(text) > 20:
            chunks.append(
                PolicyChunk(
                    policy_id=doc.policy_id,
                    title=doc.title,
                    section=current_section,
                    content=text,
                    source_format=doc.source_format,
                )
            )
    return chunks


class BM25PolicyStore(BasePolicyStore):
    """Production lexical RAG store using section chunking + BM25Okapi."""

    def __init__(self, base_store: LocalFilePolicyStore) -> None:
        self._base = base_store
        self._chunks: list[PolicyChunk] = []

        for doc in self._base.list_policies():
            self._chunks.extend(_chunk_document(doc))

        # Include title & section name in the indexed text so headings boost relevance
        corpus = [
            _tokenize(f"{c.policy_id} {c.title} {c.section} {c.content}")
            for c in self._chunks
        ]
        self._bm25 = BM25Okapi(corpus) if corpus else None

        logger.info(
            "bm25_index_built",
            extra={
                "extra_data": {
                    "docs": len(self._base.list_policies()),
                    "chunks": len(self._chunks),
                }
            },
        )

    def list_policies(self) -> list[PolicyDocument]:
        return self._base.list_policies()

    def get_by_id(self, policy_id: str) -> PolicyDocument | None:
        return self._base.get_by_id(policy_id)

    def search(self, query: str, top_k: int = 2) -> list[PolicyDocument]:
        return self._base.search(query, top_k=top_k)

    def search_chunks(self, query: str, top_k: int = 3) -> list[PolicyChunk]:
        if not self._bm25 or not self._chunks:
            return []

        tokens = _tokenize(query)
        if not tokens:
            return []

        scores = self._bm25.get_scores(tokens)
        ranked_indices = sorted(
            range(len(scores)), key=lambda i: scores[i], reverse=True
        )

        results: list[PolicyChunk] = []
        for idx in ranked_indices[:top_k]:
            score = float(scores[idx])
            if score <= 0:
                continue
            c = self._chunks[idx]
            results.append(
                PolicyChunk(
                    policy_id=c.policy_id,
                    title=c.title,
                    section=c.section,
                    content=c.content,
                    source_format=c.source_format,
                    score=round(score, 3),
                )
            )
        return results


@lru_cache(maxsize=1)
def get_bm25_policy_store() -> BasePolicyStore:
    """Cached singleton BM25 policy store."""
    settings = get_settings()
    base = LocalFilePolicyStore(
        policies_dir=settings.policies_dir,
        pdfs_dir=settings.pdfs_dir,
    )
    return BM25PolicyStore(base)