from functools import lru_cache

from fastembed import TextEmbedding
from langchain_classic.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore

from app.core.config import get_settings
from app.core.logging import get_logger
from app.knowledge.base import BasePolicyStore, PolicyChunk, PolicyDocument
from app.knowledge.bm25_store import BM25PolicyStore, _tokenize
from app.knowledge.file_store import LocalFilePolicyStore
from app.knowledge.parent_child import expand_to_parent, rerank_chunks

logger = get_logger(__name__)


class _LocalFastEmbed(Embeddings):
    """Minimal LangChain Embeddings wrapper over fastembed.TextEmbedding."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        self._model = TextEmbedding(model_name=model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vec.tolist() for vec in self._model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._model.embed([text]))).tolist()


class HybridPolicyStore(BasePolicyStore):
    """Hybrid RAG store using LangChain built-in retrievers + EnsembleRetriever (RRF)."""

    def __init__(
        self,
        bm25_store: BM25PolicyStore,
        model_name: str = "BAAI/bge-small-en-v1.5",
        pool_size: int = 12,
    ) -> None:
        self._bm25 = bm25_store
        self._chunks: list[PolicyChunk] = bm25_store._chunks

        docs = [
            Document(
                page_content=f"{c.policy_id} {c.title} | {c.section}\n{c.content}",
                metadata={
                    "policy_id": c.policy_id,
                    "policy_version": c.policy_version,
                    "effective_date": c.effective_date,
                    "title": c.title,
                    "section": c.section,
                    "source_format": c.source_format,
                    "raw_content": c.content,
                },
            )
            for c in self._chunks
        ]

        if docs:
            bm25_retriever = BM25Retriever.from_documents(
                docs,
                k=pool_size,
                preprocess_func=_tokenize,
            )
            embeddings = _LocalFastEmbed(model_name=model_name)
            vector_store = InMemoryVectorStore.from_documents(docs, embeddings)
            vector_retriever = vector_store.as_retriever(search_kwargs={"k": pool_size})
            # Built-in Weighted Reciprocal Rank Fusion (RRF)
            self._retriever: EnsembleRetriever | None = EnsembleRetriever(
                retrievers=[bm25_retriever, vector_retriever],
                weights=[0.45, 0.55],
                c=60,
            )
        else:
            self._retriever = None

        logger.info(
            "hybrid_index_built",
            extra={
                "extra_data": {
                    "chunks": len(self._chunks),
                    "model": model_name,
                    "retriever": "EnsembleRetriever(RRF)",
                }
            },
        )

    def list_policies(self) -> list[PolicyDocument]:
        return self._bm25.list_policies()

    def get_by_id(self, policy_id: str) -> PolicyDocument | None:
        return self._bm25.get_by_id(policy_id)

    def search(self, query: str, top_k: int = 2) -> list[PolicyDocument]:
        return self._bm25.search(query, top_k=top_k)

    def search_chunks(self, query: str, top_k: int = 3) -> list[PolicyChunk]:
        if not self._retriever:
            return []

        settings = get_settings()
        fetch_k = max(top_k * 2, 6) if settings.enable_cross_encoder else top_k
        docs = self._retriever.invoke(query)[:fetch_k]
        chunks = [
            PolicyChunk(
                policy_id=str(d.metadata.get("policy_id", "")),
                title=str(d.metadata.get("title", "")),
                section=str(d.metadata.get("section", "")),
                content=str(d.metadata.get("raw_content", d.page_content)),
                source_format=d.metadata.get("source_format", "md"),
                score=round(1.0 / (rank + 1), 4),
                policy_version=str(d.metadata.get("policy_version", "v1.0")),
                effective_date=str(d.metadata.get("effective_date", "2026-12-01")),
            )
            for rank, d in enumerate(docs)
        ]

        # Phase 3.4: optional parent-child expansion & reranking
        if settings.enable_parent_child_rag:
            chunks = expand_to_parent(chunks, self._chunks)
        if settings.enable_cross_encoder or settings.enable_parent_child_rag:
            chunks = rerank_chunks(
                query,
                chunks,
                top_k=top_k,
                use_cross_encoder=settings.enable_cross_encoder,
            )
        return chunks[:top_k]


@lru_cache(maxsize=1)
def get_hybrid_policy_store() -> BasePolicyStore:
    """Cached singleton Hybrid store (optional pgvector + parent-child + cross-encoder)."""
    settings = get_settings()
    base = LocalFilePolicyStore(
        policies_dir=settings.policies_dir,
        pdfs_dir=settings.pdfs_dir,
    )
    bm25 = BM25PolicyStore(base)
    if settings.policy_vector_backend == "pgvector" and settings.database_url:
        try:
            from app.knowledge.pgvector_store import PgVectorPolicyStore

            pg = PgVectorPolicyStore(settings.database_url, _LocalFastEmbed())
            pg.sync_chunks(bm25._chunks)
            logger.info("policy_store_backend_selected", extra={"extra_data": {"backend": "pgvector"}})
            return _PgHybridAdapter(bm25, pg)
        except Exception as exc:
            logger.warning("pgvector_fallback_to_memory", extra={"extra_data": {"error": str(exc)}})
    return HybridPolicyStore(bm25)


class _PgHybridAdapter(BasePolicyStore):
    """Combines BM25PolicyStore + persistent Neon pgvector store."""

    def __init__(self, bm25_store: BM25PolicyStore, pg_store: object) -> None:
        self._bm25 = bm25_store
        self._pg = pg_store

    def list_policies(self) -> list[PolicyDocument]:
        return self._bm25.list_policies()

    def get_by_id(self, policy_id: str) -> PolicyDocument | None:
        return self._bm25.get_by_id(policy_id)

    def search(self, query: str, top_k: int = 2) -> list[PolicyDocument]:
        return self._bm25.search(query, top_k=top_k)

    def search_chunks(self, query: str, top_k: int = 3) -> list[PolicyChunk]:
        settings = get_settings()
        candidates = self._pg.search_chunks(query, top_k=max(top_k * 2, 6))
        if settings.enable_parent_child_rag:
            candidates = expand_to_parent(candidates, self._bm25._chunks)
        return rerank_chunks(
            query,
            candidates,
            top_k=top_k,
            use_cross_encoder=settings.enable_cross_encoder,
        )
