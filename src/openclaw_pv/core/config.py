"""Configuration management for OpenClaw Planning + Verification System."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="OPV_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    db_url: str = Field(
        default="sqlite+aiosqlite:///./data/opv.db",
        description="Database connection URL",
    )

    # LLM Provider
    llm_provider: Literal["openai", "ollama", "anthropic"] = Field(
        default="ollama",
        description="LLM provider for planning/verification",
    )
    llm_model: str = Field(
        default="qwen3:8b-no-think",
        description="Model name for LLM provider",
    )
    llm_base_url: str = Field(
        default="http://127.0.0.1:11434",
        description="Base URL for LLM API",
    )
    llm_api_key: str = Field(
        default="",
        description="API key for LLM provider",
    )

    # Execution
    max_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Maximum correction retry attempts",
    )
    quality_threshold: float = Field(
        default=8.5,
        ge=0.0,
        le=10.0,
        description="Minimum quality score to pass verification",
    )
    verify_code: bool = Field(
        default=True,
        description="Enable code verification (syntax, tests, linting)",
    )
    verify_research: bool = Field(
        default=True,
        description="Enable research verification (sources, claims)",
    )
    verify_docs: bool = Field(
        default=True,
        description="Enable documentation verification",
    )

    # Paths
    data_dir: Path = Field(
        default=Path("./data"),
        description="Data directory for database and artifacts",
    )
    logs_dir: Path = Field(
        default=Path("./logs"),
        description="Logs directory",
    )
    artifacts_dir: Path = Field(
        default=Path("./artifacts"),
        description="Execution artifacts directory",
    )

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="Logging level",
    )
    log_format: Literal["text", "json"] = Field(
        default="text",
        description="Log format",
    )

    # Progress Display
    show_progress: bool = Field(
        default=True,
        description="Show progress updates",
    )
    progress_update_interval: float = Field(
        default=1.0,
        description="Progress update interval in seconds",
    )

    # Security
    allow_destructive_actions: bool = Field(
        default=False,
        description="Allow destructive actions without confirmation",
    )
    require_confirmation_for: list[str] = Field(
        default_factory=lambda: [
            "file_deletion",
            "database_deletion",
            "production_deployment",
            "infrastructure_changes",
        ],
        description="Actions requiring explicit confirmation",
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure directories exist
        for dir_path in [self.data_dir, self.logs_dir, self.artifacts_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)


_settings: Settings | None = None


def get_settings() -> Settings:
    """Get global settings instance (singleton)."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Reset settings (mainly for testing)."""
    global _settings
    _settings = None
