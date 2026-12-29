import re
from functools import lru_cache

from rank_bm25 import BM25Okapi
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from app.core.config import get_settings
from app.core.logging import get_logger
from app.knowledge.base import BasePolicyStore, PolicyChunk, PolicyDocument
from app.knowledge.file_store import LocalFilePolicyStore

logger = get_logger(__name__)

# Built-in Stage 1: split by Markdown section headers (keeps heading metadata!)
_HEADER_SPLITTER = MarkdownHeaderTextSplitter(
    headers_to_split_on=[
        ("#", "h1"),
        ("##", "h2"),
        ("###", "h3"),
    ],
    strip_headers=False,
)

# Built-in Stage 2: break large sections & plain PDFs cleanly with overlap
_TEXT_SPLITTER = RecursiveCharacterTextSplitter(
    chunk_size=600,
    chunk_overlap=80,
    separators=["\n\n", "\n", ". ", " ", ""],
)


def _tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens (BM25 expects a list, NOT a set, so term frequency counts!)."""
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1]


def _chunk_document(doc: PolicyDocument) -> list[PolicyChunk]:
    """Two-stage LangChain chunking: headers first, then recursive size/overlap."""
    header_docs = _HEADER_SPLITTER.split_text(doc.content)
    final_docs = _TEXT_SPLITTER.split_documents(header_docs)

    chunks: list[PolicyChunk] = []
    for i, d in enumerate(final_docs):
        text = d.page_content.strip()
        if len(text) < 20:
            continue
        meta = d.metadata
        section = meta.get("h3") or meta.get("h2") or meta.get("h1") or f"Part {i + 1}"
        chunks.append(
            PolicyChunk(
                policy_id=doc.policy_id,
                title=doc.title,
                section=section,
                content=text,
                source_format=doc.source_format,
                policy_version=doc.policy_version,
                effective_date=doc.effective_date,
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