"""Application settings, read once from environment variables (see .env.example)."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

MIN_JWT_SECRET_LENGTH = 32
DEV_JWT_SECRET = "change-me"  # noqa: S105  # dev-only default; refused in production


class Settings(BaseSettings):
    """All runtime configuration. The only place environment variables are read."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://cinematch:cinematch@db:5432/cinematch"
    redis_url: str = "redis://redis:6379/0"
    jwt_secret: str = DEV_JWT_SECRET
    jwt_access_minutes: int = 15
    jwt_refresh_days: int = 7
    auth_rate_limit_per_minute: int = 5
    auth_session_rate_limit_per_minute: int = 30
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

    @model_validator(mode="after")
    def _require_strong_secret_in_production(self) -> "Settings":
        """Refuse to start in production with the dev default or a short JWT secret."""
        if self.app_env == "production" and (
            self.jwt_secret == DEV_JWT_SECRET or len(self.jwt_secret) < MIN_JWT_SECRET_LENGTH
        ):
            raise ValueError(
                f"JWT_SECRET must be set to a random value of at least {MIN_JWT_SECRET_LENGTH} "
                "characters in production (e.g. `openssl rand -hex 32`)."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
