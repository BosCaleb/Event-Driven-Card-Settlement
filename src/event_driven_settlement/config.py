"""Environment-driven configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - local dependency may not be installed during early tests
    def load_dotenv() -> bool:
        return False


def _as_int(name: str, default: int) -> int:
    value = os.getenv(name, str(default))
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer") from exc


@dataclass(slots=True, frozen=True)
class Settings:
    """Application configuration for Lambda and local execution."""

    app_env: str
    log_level: str
    aws_region: str
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    db_sslmode: str
    s3_endpoint_url: str | None
    aws_access_key_id: str | None
    aws_secret_access_key: str | None
    local_s3_root: str | None

    @property
    def database_dsn(self) -> str:
        """Return the PostgreSQL connection string."""
        return (
            f"host={self.db_host} "
            f"port={self.db_port} "
            f"dbname={self.db_name} "
            f"user={self.db_user} "
            f"password={self.db_password} "
            f"sslmode={self.db_sslmode}"
        )

    @classmethod
    def from_env(cls) -> "Settings":
        """Load settings from process environment and .env."""
        load_dotenv()
        return cls(
            app_env=os.getenv("APP_ENV", "local"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            aws_region=os.getenv("AWS_REGION", "eu-west-1"),
            db_host=os.getenv("DB_HOST", "localhost"),
            db_port=_as_int("DB_PORT", 5432),
            db_name=os.getenv("DB_NAME", "fintech_events"),
            db_user=os.getenv("DB_USER", "postgres"),
            db_password=os.getenv("DB_PASSWORD", "postgres"),
            db_sslmode=os.getenv("DB_SSLMODE", "prefer"),
            s3_endpoint_url=os.getenv("S3_ENDPOINT_URL"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            local_s3_root=os.getenv("LOCAL_S3_ROOT"),
        )

