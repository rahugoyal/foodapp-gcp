from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq
from pydantic import SecretStr

from app.core.config import Settings
from app.core.logging import get_logger
from app.gateway.base import BaseLLMProvider, ModelTier

logger = get_logger(__name__)


class GroqProvider(BaseLLMProvider):
    """Groq adapter implementing BaseLLMProvider via LangChain's ChatGroq."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def get_chat_model(
        self,
        tier: ModelTier = "default",
        temperature: float = 0.2,
    ) -> BaseChatModel:
        model_name = (
            self._settings.groq_fast_model
            if tier == "fast"
            else self._settings.groq_model
        )
        logger.info(
            "llm_model_initialized",
            extra={
                "extra_data": {
                    "provider": "groq",
                    "model": model_name,
                    "tier": tier,
                    "temperature": temperature,
                }
            },
        )
        return ChatGroq(
            api_key=SecretStr(self._settings.groq_api_key),
            model=model_name,
            temperature=temperature,
            timeout=self._settings.llm_timeout_seconds,
            max_retries=self._settings.llm_max_retries,
        )