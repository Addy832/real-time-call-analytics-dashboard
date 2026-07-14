"""Application settings.

Centralised so the DB location, CORS origins, and simulator cadence are
configurable via environment without touching code. pydantic-settings gives us
typed, validated config for free.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", extra="ignore")

    # File-based SQLite keeps the demo zero-setup. The repository layer isolates
    # DB access so swapping to Postgres later is a one-file (this line) change.
    database_url: str = "sqlite:///./call_analytics.db"

    # Frontend dev server origin — CORS is intentionally narrow, not "*".
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Simulator cadence. The base interval is jittered ±50% (see simulator.py)
    # so the live feed doesn't look robotic in the demo.
    sim_interval_seconds: float = 4.0

    # Turn the background simulator off in tests so it doesn't write rows mid-assert.
    enable_simulator: bool = True


settings = Settings()
