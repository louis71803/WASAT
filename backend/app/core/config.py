"""Application configuration powered by Pydantic BaseSettings and pathlib.Path."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE_PATH = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Centralized configuration for W.A.S.A.T. backend."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "W.A.S.A.T."
    app_version: str = "0.24.3"
    wasat_env: str = Field(default="development", validation_alias="WASAT_ENV")
    wasat_host: str = Field(default="0.0.0.0", validation_alias="WASAT_HOST")
    wasat_port: int = Field(default=8000, validation_alias="WASAT_PORT")
    wasat_db_path: Path = Field(
        default=Path("data/wasat.db"),
        validation_alias="WASAT_DB_PATH",
    )
    wasat_timezone: str = Field(default="Asia/Taipei", validation_alias="WASAT_TIMEZONE")
    wasat_secret_key: str = Field(default="", validation_alias="WASAT_SECRET_KEY")

    firefly_base_url: str = Field(
        default="http://localhost:18080",
        validation_alias="FIREFLY_BASE_URL",
    )
    firefly_api_token: str = Field(default="", validation_alias="FIREFLY_API_TOKEN")

    llm_provider_mode: Literal["openai_compatible", "litellm"] = Field(
        default="openai_compatible",
        validation_alias="LLM_PROVIDER_MODE",
    )
    llm_base_url: str = Field(
        default="https://api.openai.com/v1",
        validation_alias="LLM_BASE_URL",
    )
    llm_api_key: str = Field(default="", validation_alias="LLM_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", validation_alias="LLM_MODEL")

    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        validation_alias="CORS_ORIGINS",
    )

    @property
    def resolved_db_path(self) -> Path:
        """Return an absolute Path to the SQLite database file."""
        if self.wasat_db_path.is_absolute():
            return self.wasat_db_path
        return PROJECT_ROOT / self.wasat_db_path

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
