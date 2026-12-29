from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyDocument:
    """Full policy loaded from any format (.md, .pdf, DB)."""

    policy_id: str
    title: str
    content: str
    source_path: str
    source_format: str  # "md" or "pdf"
    policy_version: str = "v1.0"
    effective_date: str = "2026-12-01"


@dataclass(frozen=True)
class PolicyChunk:
    """A single searchable section inside a PolicyDocument."""

    policy_id: str
    title: str
    section: str
    content: str
    source_format: str
    score: float = 0.0
    policy_version: str = "v1.0"
    effective_date: str = "2026-12-01"


class BasePolicyStore(ABC):
    """Contract every policy knowledge backend (BM25, Vector, Hybrid) implements."""

    @abstractmethod
    def list_policies(self) -> list[PolicyDocument]:
        """Return all loaded policy documents."""

    @abstractmethod
    def get_by_id(self, policy_id: str) -> PolicyDocument | None:
        """Fetch a single policy by its ID."""

    @abstractmethod
    def search(self, query: str, top_k: int = 2) -> list[PolicyDocument]:
        """Return top_k matching full documents."""

    @abstractmethod
    def search_chunks(self, query: str, top_k: int = 3) -> list[PolicyChunk]:
        """Return top_k most relevant section chunks (used by RAG tools)."""