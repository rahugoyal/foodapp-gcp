from typing import Any

from pydantic import BaseModel, Field


class AgentSkill(BaseModel):
    id: str
    description: str


class AgentCard(BaseModel):
    """Standard A2A discovery document fetched from /.well-known/agent.json."""

    name: str
    description: str
    version: str
    protocol: str
    skills: list[AgentSkill] = Field(default_factory=list)
    endpoint: str = "/a2a"


class A2ATaskResponse(BaseModel):
    """Normalized result returned from a remote A2A agent."""

    task_id: str
    state: str
    agent_name: str
    reply: str
    metadata: dict[str, Any] = Field(default_factory=dict)