"""Environment-backed configuration for the Learn2Earn API."""

from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Validated backend settings loaded from environment or .env files."""

    app_env: str = "development"
    database_url: str
    secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = Field(default=30, ge=5, le=1440)
    algorithm: str = "HS256"
    cors_origins: str = ""
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    brevo_api_key: str | None = None
    brevo_sender_email: str | None = None
    brevo_sender_name: str = "Learn2Earn"
    storage_dir: Path = BACKEND_DIR / "storage" / "uploads"
    max_upload_mb: int = Field(default=100, ge=1, le=500)
    tigris_bucket_name: str | None = None
    tigris_access_key_id: str | None = None
    tigris_secret_access_key: str | None = None
    tigris_endpoint_url: str | None = None
    tigris_region: str = "auto"

    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize common hosted PostgreSQL URLs for psycopg 3."""
        value = value.strip()
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://"):]
        if not value:
            raise ValueError("DATABASE_URL cannot be empty.")
        return value

    @field_validator("app_env")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test, or production.")
        return value

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.app_env == "production":
            if self.secret_key.lower().startswith(("change-me", "replace-me", "your-")):
                raise ValueError("Set a unique SECRET_KEY before production deployment.")
            if self.database_url.startswith("sqlite"):
                raise ValueError("Production deployment must use a persistent database.")
        configured = (
            self.tigris_bucket_name,
            self.tigris_access_key_id,
            self.tigris_secret_access_key,
            self.tigris_endpoint_url,
        )
        if any(configured) and not all(configured):
            raise ValueError("Tigris storage configuration is incomplete.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        """Return explicitly configured browser origins."""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
