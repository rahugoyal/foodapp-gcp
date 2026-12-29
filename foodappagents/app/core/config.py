import os
from functools import lru_cache
from pathlib import Path
from typing import Literal, cast

from dotenv import load_dotenv
from pydantic import BaseModel, Field, model_validator

# Project root: foodappagents/
BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


class Settings(BaseModel):
    # Environment
    environment: Literal["development", "staging", "production"] = Field(
        default_factory=lambda: cast(
            Literal["development", "staging", "production"],
            os.getenv("ENVIRONMENT", "development").lower(),
        )
    )
    service_name: str = "foodappagents"
    service_version: str = "1.0.0"

    # Auth (must match foodappbackend user-service)
    jwt_secret: str = Field(
        default_factory=lambda: os.getenv("JWT_SECRET", "")
    )
    jwt_algorithm: str = "HS256"

    # LLM Gateway
    llm_provider: Literal["groq", "litellm", "gemini", "mock"] = Field(
        default_factory=lambda: cast(
            Literal["groq", "litellm", "gemini", "mock"],
            os.getenv("LLM_PROVIDER", "groq").lower(),
        )
    )
    groq_api_key: str = Field(
        default_factory=lambda: os.getenv("GROQ_API_KEY", "")
    )
    groq_model: str = Field(
        default_factory=lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    )
    groq_fast_model: str = Field(
        default_factory=lambda: os.getenv("GROQ_FAST_MODEL", "openai/gpt-oss-20b")
    )
    litellm_model: str = Field(
        default_factory=lambda: os.getenv("LITELLM_MODEL", "groq/openai/gpt-oss-120b")
    )
    litellm_fast_model: str = Field(
        default_factory=lambda: os.getenv("LITELLM_FAST_MODEL", "groq/qwen/qwen3.8-27b")
    )
    litellm_fallback_models: str = Field(
        default_factory=lambda: os.getenv(
            "LITELLM_FALLBACK_MODELS",
            "groq/openai/gpt-oss-120b,groq/openai/gpt-oss-20b",
        )
    )
    llm_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("LLM_TIMEOUT_SECONDS", "20")),
        gt=0,
    )
    llm_max_retries: int = Field(
        default_factory=lambda: int(os.getenv("LLM_MAX_RETRIES", "2")),
        ge=0,
        le=5,
    )

    # Backend Gateway (Nginx)
    backend_gateway_url: str = Field(
        default_factory=lambda: os.getenv(
            "BACKEND_GATEWAY_URL", "http://localhost:8081"
        ).rstrip("/")
    )
    backend_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("BACKEND_TIMEOUT_SECONDS", "10")),
        gt=0,
    )

    # Remote A2A agent URL (local port 8010 now; swap to Cloud Run URL later)
    restaurant_agent_url: str = Field(
        default_factory=lambda: os.getenv(
            "RESTAURANT_AGENT_URL", "http://localhost:8010"
        ).rstrip("/")
    )

    # Admin approval key (local dev; replace with RBAC JWT role in production)
    admin_api_key: str = Field(
        default_factory=lambda: os.getenv("ADMIN_API_KEY", "dev-admin-key-change-me")
    )

    # Policy knowledge base & hard limits
    # Keep numbers synced with docs/policies/02_refund_and_payment_policy.md
    policies_dir: Path = BASE_DIR / "docs" / "policies"
    pdfs_dir: Path = BASE_DIR / "docs" / "pdfs"
    policy_vector_backend: Literal["memory", "pgvector"] = Field(
        default_factory=lambda: cast(
            Literal["memory", "pgvector"],
            os.getenv("POLICY_VECTOR_BACKEND", "memory").lower(),
        )
    )
    database_url: str = Field(default_factory=lambda: os.getenv("DATABASE_URL", ""))
    enable_parent_child_rag: bool = Field(
        default_factory=lambda: os.getenv("ENABLE_PARENT_CHILD_RAG", "false").lower() == "true"
    )
    enable_cross_encoder: bool = Field(
        default_factory=lambda: os.getenv("ENABLE_CROSS_ENCODER", "false").lower() == "true"
    )

    # Redis (for 5-day persistent chat history across logout/restart)
    redis_host: str = Field(default_factory=lambda: os.getenv("REDIS_HOST", "localhost"))
    redis_port: int = Field(default_factory=lambda: int(os.getenv("REDIS_PORT", "6379")))
    redis_password: str | None = Field(default_factory=lambda: os.getenv("REDIS_PASSWORD") or None)
    redis_ssl: bool = Field(
        default_factory=lambda: os.getenv("REDIS_SSL", "false").lower() == "true"
    )
    chat_history_ttl_days: int = Field(
        default_factory=lambda: int(os.getenv("CHAT_HISTORY_TTL_DAYS", "5")),
        gt=0,
    )

    auto_refund_max_amount: float = Field(
        default_factory=lambda: float(os.getenv("AUTO_REFUND_MAX_AMOUNT", "300")),
        ge=0,
    )
    repeat_claim_window_days: int = Field(
        default_factory=lambda: int(os.getenv("REPEAT_CLAIM_WINDOW_DAYS", "7")),
        gt=0,
    )

    @model_validator(mode="after")
    def validate_required_secrets(self) -> "Settings":
        # Never allow empty/default JWT secret in production
        if not self.jwt_secret:
            if self.environment == "production":
                raise ValueError("JWT_SECRET must be set in production")
            self.jwt_secret = "local-dev-change-me-in-production"

        # Fail fast if selected LLM provider is missing its key
        if self.llm_provider == "groq" and not self.groq_api_key:
            raise ValueError("GROQ_API_KEY is required when LLM_PROVIDER=groq")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton Settings instance."""
    return Settings()
