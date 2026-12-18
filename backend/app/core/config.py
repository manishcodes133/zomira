from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables (and backend/.env in local development).

    Secrets have no defaults: the application refuses to start without them.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ZOMIRA API"
    app_env: Literal["local", "staging", "production"] = "local"

    # SQLAlchemy URL using the psycopg (v3) driver, e.g. postgresql+psycopg://user:pass@host:5432/db
    database_url: str = Field(..., min_length=1)
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_max_overflow: int = Field(default=10, ge=0, le=100)

    redis_url: str = "redis://localhost:6379/0"

    # Signs access tokens (HS256). Required, no default: generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
    jwt_secret_key: str = Field(..., min_length=32)
    access_token_ttl_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_ttl_days: int = Field(default=30, ge=1, le=90)
    # Secure cookies are sent only over HTTPS. Modern browsers also accept them on http://localhost.
    auth_cookie_secure: bool = True

    # JSON list, e.g. CORS_ORIGINS='["http://localhost:5173"]'
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # database_url is supplied by the environment
