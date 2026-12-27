import re
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

from app.core.config import get_settings
from app.core.logging import get_logger
from app.knowledge.base import BasePolicyStore, PolicyChunk, PolicyDocument
logger = get_logger(__name__)

# Tiny stop-word list so words like "what", "is", "my" don't skew matching
STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were", "my", "your", "our",
    "i", "me", "to", "for", "of", "in", "on", "at", "can", "will",
    "do", "does", "what", "when", "how", "why", "and", "or", "if",
}


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 1 and w not in STOP_WORDS}


def _read_markdown(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _read_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def _extract_title(content: str, fallback: str) -> str:
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback.replace("_", " ").title()


class LocalFilePolicyStore(BasePolicyStore):
    """Loads both Markdown (.md) and PDF (.pdf) policy docs into memory."""

    def __init__(self, policies_dir: Path, pdfs_dir: Path) -> None:
        self._docs: dict[str, PolicyDocument] = {}
        self._load_directory(policies_dir, "*.md", "md")
        self._load_directory(pdfs_dir, "*.pdf", "pdf")
        logger.info(
            "policy_store_loaded",
            extra={
                "extra_data": {
                    "total_docs": len(self._docs),
                    "policy_ids": sorted(self._docs.keys()),
                }
            },
        )

    def _load_directory(self, directory: Path, pattern: str, fmt: str) -> None:
        if not directory.exists():
            logger.warning("policy_dir_missing", extra={"extra_data": {"path": str(directory)}})
            return

        for path in sorted(directory.glob(pattern)):
            content = _read_markdown(path) if fmt == "md" else _read_pdf(path)
            if not content:
                logger.warning("policy_file_empty", extra={"extra_data": {"path": str(path)}})
                continue

            policy_id = path.stem  # e.g. "02_refund_and_payment_policy"
            self._docs[policy_id] = PolicyDocument(
                policy_id=policy_id,
                title=_extract_title(content, policy_id),
                content=content,
                source_path=str(path),
                source_format=fmt,
            )

    def list_policies(self) -> list[PolicyDocument]:
        return list(self._docs.values())

    def get_by_id(self, policy_id: str) -> PolicyDocument | None:
        return self._docs.get(policy_id)

    def search(self, query: str, top_k: int = 2) -> list[PolicyDocument]:
        query_tokens = _tokenize(query)
        if not query_tokens:
            return []

        scored: list[tuple[int, PolicyDocument]] = []
        for doc in self._docs.values():
            title_tokens = _tokenize(doc.title + " " + doc.policy_id)
            body_tokens = _tokenize(doc.content)

            # Weight title/filename matches 3x higher than body matches
            score = (3 * len(query_tokens & title_tokens)) + len(query_tokens & body_tokens)
            if score > 0:
                scored.append((score, doc))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]

    def search_chunks(self, query: str, top_k: int = 3) -> list[PolicyChunk]:
        """Fallback: return whole matching docs as single chunks (BM25PolicyStore handles section chunking)."""
        return [
            PolicyChunk(
                policy_id=doc.policy_id,
                title=doc.title,
                section=doc.title,
                content=doc.content,
                source_format=doc.source_format,
            )
            for doc in self.search(query, top_k=top_k)
        ]


@lru_cache(maxsize=1)
def get_policy_store() -> BasePolicyStore:
    """Cached singleton PolicyStore (reads all .md + .pdf files once)."""
    settings = get_settings()
    return LocalFilePolicyStore(
        policies_dir=settings.policies_dir,
        pdfs_dir=settings.pdfs_dir,
    )