from abc import ABC, abstractmethod
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel

# "fast"    -> cheap/low-latency model (Supervisor routing, simple checks)
# "default" -> stronger reasoning model (Specialists, tool calling, refunds)
ModelTier = Literal["fast", "default"]


class BaseLLMProvider(ABC):
    """Contract every LLM provider (Groq, OpenAI, Gemini) must implement."""

    @abstractmethod
    def get_chat_model(
        self,
        tier: ModelTier = "default",
        temperature: float = 0.2,
    ) -> BaseChatModel:
        """Return a LangChain chat model ready for .invoke() and .bind_tools()."""