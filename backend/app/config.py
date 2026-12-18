"""Application settings, loaded from environment variables (and the root .env file).

The app refuses to start if required settings are missing or invalid, so a
misconfigured deployment fails loudly instead of running half-broken.
"""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> repo root is two levels above "app"
ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

_VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str  # required, no default on purpose
    jwt_secret: str = Field(min_length=32)  # required, no default on purpose
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=60, gt=0)

    # Deterministic risk-engine thresholds (all configurable via env, never hardcoded in routers)
    risk_attendance_min: float = 75.0
    risk_attendance_drop_points: float = 15.0
    risk_marks_drop_percent: float = 20.0
    risk_marks_min_percent: float = 40.0
    risk_cgpa_drop: float = 0.5
    risk_backlog_min: int = 2

    @field_validator("database_url")
    @classmethod
    def _normalise_database_url(cls, v: str) -> str:
        # Accept the common "postgresql://" form but always use the psycopg v3 driver.
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg://" + v[len("postgresql://"):]
        if not v.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL (postgresql+psycopg://...)")
        return v

    @field_validator("log_level")
    @classmethod
    def _check_log_level(cls, v: str) -> str:
        v = v.upper()
        if v not in _VALID_LOG_LEVELS:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(_VALID_LOG_LEVELS)}")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
