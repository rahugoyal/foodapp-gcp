from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyDocument:
    """Unified representation of a policy loaded from any format (.md, .pdf, DB)."""

    policy_id: str
    title: str
    content: str
    source_path: str
    source_format: str  # "md" or "pdf"


class BasePolicyStore(ABC):
    """Contract every policy knowledge backend must implement."""

    @abstractmethod
    def list_policies(self) -> list[PolicyDocument]:
        """Return all loaded policy documents."""

    @abstractmethod
    def get_by_id(self, policy_id: str) -> PolicyDocument | None:
        """Fetch a single policy by its ID."""

    @abstractmethod
    def search(self, query: str, top_k: int = 2) -> list[PolicyDocument]:
        """Return the top_k most relevant policies for a customer question."""