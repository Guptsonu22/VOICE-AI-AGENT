from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve workspace root cleanly whether invoked from /app, backend/, or project root
_THIS_FILE = Path(__file__).resolve()
_BACKEND_DIR = _THIS_FILE.parents[2]
_PROJECT_ROOT = _BACKEND_DIR.parent if (_BACKEND_DIR.parent / "data").exists() else _BACKEND_DIR


class Settings(BaseSettings):
    """Application settings loaded from environment variables and root .env file."""

    model_config = SettingsConfigDict(
        env_file=str(_PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Shramii Voice AI Agent"
    app_env: str = "development"
    log_level: str = "INFO"
    backend_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM settings
    llm_provider: str = "openai"
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    llm_temperature: float = 0.0
    llm_timeout_seconds: float = 15.0

    # Security & Rate Limiting (API_AUTH_KEY optional in local dev; enforced when non-empty)
    api_auth_key: str = ""
    rate_limit_per_minute: int = 240
    max_request_body_bytes: int = 1_048_576

    # LangSmith observability (supports both modern LANGSMITH_* and legacy LANGCHAIN_* variables)
    langchain_tracing_v2: bool = True
    langchain_api_key: str = ""
    langchain_project: str = "shramii-voice-ai-agent"
    langchain_endpoint: str = "https://api.smith.langchain.com"
    langsmith_tracing: bool | None = None
    langsmith_api_key: str = ""
    langsmith_project: str = ""
    langsmith_endpoint: str = ""
    langsmith_workspace_id: str = Field(
        default="",
        validation_alias=AliasChoices("LANGSMITH_WORKSPACE_ID", "LANGCHAIN_WORKSPACE_ID", "LANGCHAIN_TENANT_ID"),
    )

    @model_validator(mode="after")
    def _sync_langsmith_aliases(self) -> Settings:
        """Resolve modern LANGSMITH_* and legacy LANGCHAIN_* settings with non-empty priority."""
        if self.langsmith_tracing is not None:
            self.langchain_tracing_v2 = bool(self.langsmith_tracing)
        resolved_key = self.langsmith_api_key.strip() or self.langchain_api_key.strip()
        self.langchain_api_key = resolved_key
        self.langsmith_api_key = resolved_key
        resolved_project = self.langsmith_project.strip() or self.langchain_project.strip() or "shramii-voice-ai-agent"
        self.langchain_project = resolved_project
        self.langsmith_project = resolved_project
        resolved_endpoint = self.langsmith_endpoint.strip() or self.langchain_endpoint.strip() or "https://api.smith.langchain.com"
        self.langchain_endpoint = resolved_endpoint
        self.langsmith_endpoint = resolved_endpoint
        return self

    # PostgreSQL
    postgres_host: str = "localhost"
    postgres_port: int = 5433
    postgres_db: str = "shramii_voice_agent"
    postgres_user: str = "shramii"
    postgres_password: str = "shramii_dev_pass"
    database_url: str = Field(
        default="postgresql://shramii:shramii_dev_pass@localhost:5433/shramii_voice_agent"
    )

    # MongoDB
    mongo_host: str = "localhost"
    mongo_port: int = 27017
    mongo_db: str = "shramii_voice_agent"
    mongodb_uri: str = "mongodb://localhost:27017"

    @property
    def project_root(self) -> Path:
        return _PROJECT_ROOT

    @property
    def data_dir(self) -> Path:
        return _PROJECT_ROOT / "data"

    @property
    def database_sql_dir(self) -> Path:
        return _PROJECT_ROOT / "database"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.backend_cors_origins.split(",") if o.strip()]

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.strip())

    @property
    def langsmith_enabled(self) -> bool:
        return bool(self.langchain_tracing_v2 and self.langchain_api_key and self.langchain_api_key.strip())

    def apply_langsmith_env(self) -> None:
        """Synchronize both LANGSMITH_* and LANGCHAIN_* env vars for LangChain/LangGraph."""
        os.environ["LANGCHAIN_PROJECT"] = self.langchain_project
        os.environ["LANGSMITH_PROJECT"] = self.langchain_project
        os.environ["LANGCHAIN_ENDPOINT"] = self.langchain_endpoint
        os.environ["LANGSMITH_ENDPOINT"] = self.langchain_endpoint
        if self.langsmith_enabled:
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGSMITH_TRACING"] = "true"
            os.environ["LANGCHAIN_API_KEY"] = self.langchain_api_key
            os.environ["LANGSMITH_API_KEY"] = self.langchain_api_key
            if self.langsmith_workspace_id.strip():
                os.environ["LANGSMITH_WORKSPACE_ID"] = self.langsmith_workspace_id.strip()
        else:
            # Avoid noisy LangSmith upload errors when no API key is configured
            os.environ["LANGCHAIN_TRACING_V2"] = "false"
            os.environ["LANGSMITH_TRACING"] = "false"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.apply_langsmith_env()
    return settings
