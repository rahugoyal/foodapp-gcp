from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

from app.agents.classifier import IntentType


class SupportState(TypedDict, total=False):
    """Shared state flowing through every node in the V2 support graph."""

    messages: Annotated[list[BaseMessage], add_messages]
    intent: IntentType
    is_safe: bool
    confidence: float
    triage_reason: str