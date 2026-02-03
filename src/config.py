"""
Configuration management using Pydantic Settings.
Loads from environment variables and .env file.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ==========================================================================
    # Search API Keys
    # ==========================================================================
    exa_api_key: SecretStr = Field(..., description="Exa API key")
    brave_api_key: SecretStr | None = Field(None, description="Brave Search API key")

    # ==========================================================================
    # LLM Configuration
    # ==========================================================================
    llm_provider: Literal["openai", "anthropic"] = Field(
        "openai", description="LLM provider for evaluation"
    )
    llm_model: str = Field("gpt-4-turbo-preview", description="Model to use for evaluation")
    openai_api_key: SecretStr | None = Field(None, description="OpenAI API key")
    anthropic_api_key: SecretStr | None = Field(None, description="Anthropic API key")

    # ==========================================================================
    # Alerting
    # ==========================================================================
    slack_webhook_url: str | None = Field(None, description="Slack webhook URL")
    alert_threshold_percent: float = Field(
        10.0, description="Alert if score drops by this percentage"
    )

    # ==========================================================================
    # Evaluation Settings
    # ==========================================================================
    queries_per_category: int = Field(10, description="Queries per category")
    results_per_query: int = Field(10, description="Results to fetch per query")
    max_concurrency: int = Field(5, description="Max concurrent API requests")
    request_timeout: int = Field(30, description="Request timeout in seconds")

    # ==========================================================================
    # Database
    # ==========================================================================
    database_path: Path = Field(Path("data/evaluations.db"), description="SQLite database path")

    # ==========================================================================
    # Dashboard
    # ==========================================================================
    dashboard_port: int = Field(8501, description="Streamlit server port")

    def get_llm_api_key(self) -> str:
        """Get the appropriate LLM API key based on provider."""
        if self.llm_provider == "openai":
            if not self.openai_api_key:
                raise ValueError("OpenAI API key required when using OpenAI provider")
            return self.openai_api_key.get_secret_value()
        else:
            if not self.anthropic_api_key:
                raise ValueError("Anthropic API key required when using Anthropic provider")
            return self.anthropic_api_key.get_secret_value()

    @property
    def providers_to_evaluate(self) -> list[str]:
        """List of search providers to evaluate."""
        providers = ["exa"]
        if self.brave_api_key:
            providers.append("brave")
        return providers


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Export for convenience
settings = get_settings()
