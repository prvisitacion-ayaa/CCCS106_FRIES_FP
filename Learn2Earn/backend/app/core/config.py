"""Application configuration."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
PROJECT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Environment-backed application settings."""
    database_url: str

    secret_key: str
    access_token_expire_minutes: int = 30
    algorithm: str = "HS256"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    brevo_api_key: str | None = None
    brevo_sender_email: str | None = None
    brevo_sender_name: str = "Learn2Earn"
    storage_dir: Path = Path(__file__).resolve().parents[2] / "storage" / "uploads"
    tigris_bucket_name: str | None = None
    tigris_access_key_id: str | None = None
    tigris_secret_access_key: str | None = None
    tigris_endpoint_url: str | None = None
    tigris_region: str = "auto"

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ENV_FILE, BACKEND_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()