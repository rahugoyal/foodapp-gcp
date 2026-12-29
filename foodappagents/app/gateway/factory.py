from functools import lru_cache

from langchain_core.language_models.chat_models import BaseChatModel

from app.core.config import get_settings
from app.gateway.base import BaseLLMProvider, ModelTier
from app.gateway.groq_client import GroqProvider
from app.gateway.litellm_client import LiteLLMProvider


@lru_cache(maxsize=1)
def get_provider() -> BaseLLMProvider:
    """Create and cache the active LLM provider based on Settings."""
    settings = get_settings()
    if settings.llm_provider == "litellm":
        return LiteLLMProvider(settings)
    if settings.llm_provider == "groq":
        return GroqProvider(settings)
    raise ValueError(f"Unsupported llm_provider: {settings.llm_provider}")


def get_chat_model(
    tier: ModelTier = "default",
    temperature: float = 0.2,
) -> BaseChatModel:
    """Single function agents call to get a chat model."""
    return get_provider().get_chat_model(tier=tier, temperature=temperature)