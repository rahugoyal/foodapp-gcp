from typing import Any

from pydantic import BaseModel, Field


class A2ATaskResponse(BaseModel):
    """Normalized result returned from a remote A2A agent."""

    task_id: str
    state: str
    agent_name: str
    reply: str
    metadata: dict[str, Any] = Field(default_factory=dict)
