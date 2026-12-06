"""Application settings, read once from environment variables (see .env.example)."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration. The only place environment variables are read."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://cinematch:cinematch@db:5432/cinematch"
    redis_url: str = "redis://redis:6379/0"
    jwt_secret: str = "change-me"  # noqa: S105  # dev-only default; set JWT_SECRET in prod
    jwt_access_minutes: int = 15
    jwt_refresh_days: int = 7
    auth_rate_limit_per_minute: int = 5
    tmdb_api_key: str = ""
    model_registry_path: str = "/app/model_registry"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Accept a comma-separated string, as written in .env."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
