import litellm
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_litellm import ChatLiteLLM

from app.core.config import Settings
from app.core.logging import get_logger
from app.gateway.base import BaseLLMProvider, ModelTier

logger = get_logger(__name__)

# Ignore provider-specific optional parameters when routing/falling back across providers
litellm.drop_params = True


class LiteLLMProvider(BaseLLMProvider):
    """Unified multi-provider LLM Gateway using LiteLLM (Groq, Gemini, OpenAI, Ollama, etc.)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _build_model(
        self,
        model_name: str,
        temperature: float,
        fallback_names: list[str] | None = None,
    ) -> ChatLiteLLM:
        kwargs = {"fallbacks": fallback_names} if fallback_names else {}
        return ChatLiteLLM(
            model=model_name,
            temperature=temperature,
            timeout=self._settings.llm_timeout_seconds,
            max_retries=self._settings.llm_max_retries,
            model_kwargs=kwargs,
        )

    def get_chat_model(
        self,
        tier: ModelTier = "default",
        temperature: float = 0.2,
    ) -> BaseChatModel:
        primary_name = (
            self._settings.litellm_fast_model
            if tier == "fast"
            else self._settings.litellm_model
        )
        fallback_names = [
            m.strip()
            for m in self._settings.litellm_fallback_models.split(",")
            if m.strip() and m.strip() != primary_name
        ]

        logger.info(
            "llm_model_initialized",
            extra={
                "extra_data": {
                    "provider": "litellm",
                    "model": primary_name,
                    "fallbacks": fallback_names,
                    "tier": tier,
                    "temperature": temperature,
                }
            },
        )
        return self._build_model(primary_name, temperature, fallback_names)
