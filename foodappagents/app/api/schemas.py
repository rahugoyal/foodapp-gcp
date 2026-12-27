from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    thread_id: str | None = None


class ChatResponse(BaseModel):
    trace_id: str
    thread_id: str
    status: Literal["completed", "awaiting_approval", "blocked"]
    reply: str
    pending_actions: list[dict[str, Any]] = Field(default_factory=list)


class ApprovalRequest(BaseModel):
    thread_id: str
    decision: Literal["approve", "reject"]