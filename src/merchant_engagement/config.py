from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: str = Field(default="ollama", alias="LLM_PROVIDER")

    ollama_base_url: str = Field(
        default="http://localhost:11434",
        alias="OLLAMA_BASE_URL",
    )
    ollama_model: str = Field(default="qwen2.5-coder:7b", alias="OLLAMA_MODEL")

    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-5-mini", alias="OPENAI_MODEL")

    langsmith_tracing: bool = Field(default=False, alias="LANGSMITH_TRACING")
    langsmith_api_key: str = Field(default="", alias="LANGSMITH_API_KEY")
    langsmith_project: str = Field(
        default="merchant-engagement-seperate",
        alias="LANGSMITH_PROJECT",
    )

    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    sqlite_db_path: Path = Field(
        default=Path("data/merchant_engagement.sqlite3"),
        alias="SQLITE_DB_PATH",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def checkpointer_db_path(self) -> Path:
        return self.sqlite_db_path.with_name(f"{self.sqlite_db_path.stem}_checkpoints.sqlite3")

    def ensure_dirs(self) -> None:
        self.sqlite_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.checkpointer_db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
