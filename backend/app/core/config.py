from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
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

    # Real-time fan-out. "memory" serves one process (development, tests). "redis" is required when more than one
    # API process or worker runs, so an event published in one process reaches sockets held by another.
    realtime_backend: Literal["memory", "redis"] = "memory"
    redis_url: str = "redis://localhost:6379/0"
    # Seconds between background job runs (expiry, offer sweep, email delivery).
    worker_interval_seconds: int = Field(default=15, ge=5, le=3600)

    # Email. "log" writes messages to the application log instead of sending them (development).
    email_backend: Literal["log", "smtp"] = "log"
    email_from: str = "ZOMIRA <no-reply@zomira.local>"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None

    # Signs access tokens (HS256). Required, no default: generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
    jwt_secret_key: str = Field(..., min_length=32)
    access_token_ttl_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_ttl_days: int = Field(default=30, ge=1, le=90)
    # Secure cookies are sent only over HTTPS. Modern browsers also accept them on http://localhost.
    auth_cookie_secure: bool = True

    # JSON list, e.g. CORS_ORIGINS='["http://localhost:5173"]'
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Object storage for menu images. "local" writes to MEDIA_LOCAL_DIR and serves files through the API
    # (development only). "s3" uses any S3-compatible service (AWS S3, MinIO, Cloudflare R2, ...).
    storage_backend: Literal["local", "s3"] = "local"
    media_local_dir: str = "media"
    s3_bucket: str | None = None
    s3_region: str = "ap-south-1"
    # Set for S3-compatible services other than AWS, e.g. http://minio:9000
    s3_endpoint_url: str | None = None
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    # Browser-facing base URL for stored objects. The key is appended, e.g. https://cdn.example.com/menu/...
    media_public_base_url: str = "/api/media"

    # "json" writes one JSON object per line with the request id, for log collectors. "text" is for local reading.
    log_format: Literal["text", "json"] = "text"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Sign-in rate limits. Every attempt counts, successful or not. Limits apply per client IP and per email address
    # over a fixed window. Accounts are also locked after repeated wrong passwords (see docs/AUTHENTICATION.md).
    login_rate_window_seconds: int = Field(default=900, ge=60, le=86400)
    login_max_attempts_per_ip: int = Field(default=30, ge=1, le=10000)
    login_max_attempts_per_email: int = Field(default=10, ge=1, le=1000)

    # Checkout pricing. These are placeholders until finance confirms the rates (see docs/PRD.md).
    # The delivery fee is flat and waived when the food subtotal (before discount) reaches the threshold.
    delivery_fee: Decimal = Field(default=Decimal("40.00"), ge=0, le=500)
    free_delivery_threshold: Decimal = Field(default=Decimal("500.00"), ge=0)
    # GST charged on the food value after discount.
    food_gst_percent: Decimal = Field(default=Decimal("5.00"), ge=0, le=28)

    # Payments. Razorpay keys come from the Razorpay dashboard (test mode first). Online checkout is offered only
    # when the key pair is set. The webhook secret is set separately in the dashboard's webhook settings.
    razorpay_key_id: str | None = None
    razorpay_key_secret: SecretStr | None = None
    razorpay_webhook_secret: SecretStr | None = None
    razorpay_api_base_url: str = "https://api.razorpay.com/v1"
    # Cash on delivery is offered only when enabled, and only for orders up to the limit.
    cod_enabled: bool = True
    cod_max_amount: Decimal = Field(default=Decimal("2000.00"), ge=0)
    # An order that is still awaiting online payment after this many minutes is closed and its stock released.
    payment_timeout_minutes: int = Field(default=15, ge=5, le=120)

    # Delivery assignment. An offer that the partner does not answer within the timeout moves to the next partner.
    delivery_offer_timeout_seconds: int = Field(default=120, ge=30, le=900)
    # After this many offers a delivery is marked assignment_failed and stops being offered.
    delivery_max_offers: int = Field(default=5, ge=1, le=20)
    # A partner holds at most this many open deliveries (accepted, picked up or on the way) plus pending offers.
    delivery_max_active_per_partner: int = Field(default=2, ge=1, le=5)
    # Partners whose last known location is further than this from the restaurant are not offered the order.
    delivery_search_radius_km: float = Field(default=10.0, gt=0, le=50)
    # "haversine" is the development fallback: straight-line distance, not road distance. See app/integrations/maps.
    distance_provider: Literal["haversine"] = "haversine"

    @model_validator(mode="after")
    def _check_email(self) -> "Settings":
        if self.email_backend == "smtp" and not self.smtp_host:
            raise ValueError("SMTP_HOST is required when EMAIL_BACKEND=smtp.")
        if self.realtime_backend == "redis" and not self.redis_url:
            raise ValueError("REDIS_URL is required when REALTIME_BACKEND=redis.")
        return self

    @model_validator(mode="after")
    def _check_production(self) -> "Settings":
        """Production refuses settings that are only safe for development. The app does not start with them."""
        if self.app_env != "production":
            return self
        problems: list[str] = []
        if not self.auth_cookie_secure:
            problems.append("AUTH_COOKIE_SECURE must be true.")
        if "change-me" in self.jwt_secret_key:
            problems.append("JWT_SECRET_KEY is still a placeholder value.")
        if any(origin.startswith("http://") or "localhost" in origin for origin in self.cors_origins):
            problems.append("CORS_ORIGINS must list only public https origins.")
        if self.realtime_backend != "redis":
            problems.append("REALTIME_BACKEND must be redis (several processes run in production).")
        if self.email_backend != "smtp":
            problems.append("EMAIL_BACKEND must be smtp.")
        if self.storage_backend != "s3":
            problems.append("STORAGE_BACKEND must be s3.")
        if self.log_format != "json":
            problems.append("LOG_FORMAT must be json.")
        if problems:
            raise ValueError("Invalid production configuration: " + " ".join(problems))
        return self

    @model_validator(mode="after")
    def _check_s3(self) -> "Settings":
        if self.storage_backend == "s3" and not self.s3_bucket:
            raise ValueError("S3_BUCKET is required when STORAGE_BACKEND=s3.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # database_url is supplied by the environment
