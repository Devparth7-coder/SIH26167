"""ORBITAL EYE — configuration.

All secrets come from environment variables. Nothing is hardcoded.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ORBITAL EYE"
    version: str = "0.1.0"
    environment: str = "development"

    # Database: SQLite by default (demo mode); PostgreSQL+PostGIS via env in Docker.
    database_url: str = "sqlite:///./orbital_eye.db"

    # Object storage (S3/MinIO) — optional; local filesystem fallback.
    s3_endpoint: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_bucket: str = "orbital-eye"

    # Optional API key protection for write endpoints ("" disables — demo mode).
    api_key: str = ""

    # STAC provider (network-dependent, disabled unless configured).
    stac_api_url: str | None = None

    # Vision model adapter: "heuristic" (always available) or "clip" (requires torch+transformers).
    vision_adapter: str = "heuristic"
    vision_model_name: str = "openai/clip-vit-base-patch32"

    # Rate limiting (per-IP, sliding window)
    rate_limit_per_minute: int = 240

    # Upload constraints
    max_upload_mb: int = 64
    local_data_dir: str = "./data"

    model_config = SettingsConfigDict(env_prefix="ORBITAL_", env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
