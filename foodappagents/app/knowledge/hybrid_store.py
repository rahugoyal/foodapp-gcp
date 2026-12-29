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

        docs = self._retriever.invoke(query)[:top_k]
        return [
            PolicyChunk(
                policy_id=str(d.metadata.get("policy_id", "")),
                title=str(d.metadata.get("title", "")),
                section=str(d.metadata.get("section", "")),
                content=str(d.metadata.get("raw_content", d.page_content)),
                source_format=d.metadata.get("source_format", "md"),
                score=round(1.0 / (rank + 1), 4),
            )
            for rank, d in enumerate(docs)
        ]


@lru_cache(maxsize=1)
def get_hybrid_policy_store() -> BasePolicyStore:
    """Cached singleton Hybrid (LangChain BM25Retriever + InMemoryVectorStore + EnsembleRetriever RRF)."""
    settings = get_settings()
    base = LocalFilePolicyStore(
        policies_dir=settings.policies_dir,
        pdfs_dir=settings.pdfs_dir,
    )
    return HybridPolicyStore(BM25PolicyStore(base))
