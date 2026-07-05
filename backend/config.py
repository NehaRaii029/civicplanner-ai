"""
config.py — Civic Planner AI
=============================================================
Centralized configuration loaded from environment variables
with validated defaults.  Used by the application factory in
app.py and injected into services via Flask's app.config.
=============================================================
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load backend/.env explicitly so startup works from any launch directory.
load_dotenv(BASE_DIR / ".env")


def _database_path() -> str:
    raw_path = os.getenv("DATABASE_PATH")
    if not raw_path:
        return str(BASE_DIR / "db" / "civic_planner.db")
    if raw_path == ":memory:":
        return raw_path
    path = Path(raw_path)
    return str(path if path.is_absolute() else BASE_DIR / path)


class Config:
    """Base configuration — every setting is drawn from env vars with
    a sensible fallback so the app can start without a .env file."""

    # -- Flask core ----------------------------------------------------------
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-insecure-key-change-me")
    FLASK_ENV: str = os.getenv("FLASK_ENV", "development")
    FLASK_DEBUG: str = os.getenv("FLASK_DEBUG", "0")
    DEBUG: bool = FLASK_DEBUG == "1"

    # -- Database ------------------------------------------------------------
    DATABASE_PATH: str = _database_path()

    # -- OpenStreetMap -------------------------------------------------------
    NOMINATIM_BASE_URL: str = os.getenv(
        "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
    )
    OVERPASS_BASE_URL: str = os.getenv(
        "OVERPASS_BASE_URL", "https://overpass-api.de/api/interpreter"
    )
    OSM_USER_AGENT: str = os.getenv(
        "OSM_USER_AGENT", "CivicPlannerAI/1.0 (contact@civicplanner.dev)"
    )
    OSM_TIMEOUT: int = int(os.getenv("OSM_TIMEOUT", "30"))
    OSM_SEARCH_RADIUS: int = int(os.getenv("OSM_SEARCH_RADIUS", "3000"))

    # -- Cache ---------------------------------------------------------------
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
    CACHE_MAX_ENTRIES: int = int(os.getenv("CACHE_MAX_ENTRIES", "500"))

    # -- Rate Limiting -------------------------------------------------------
    RATE_LIMIT_DEFAULT: str = os.getenv("RATE_LIMIT_DEFAULT", "60/minute")
    RATE_LIMIT_ANALYZE: str = os.getenv("RATE_LIMIT_ANALYZE", "10/minute")

    # -- CORS ----------------------------------------------------------------
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:5500,http://localhost:5500",
        ).split(",")
    ]

    # -- Gemini Developer API -----------------------------------------------
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    GEMINI_TEMPERATURE: float = float(os.getenv("GEMINI_TEMPERATURE", "0.2"))
    GEMINI_MAX_TOKENS: int = int(os.getenv("GEMINI_MAX_TOKENS", "4096"))
    GEMINI_MAX_RETRIES: int = int(os.getenv("GEMINI_MAX_RETRIES", "3"))


class DevelopmentConfig(Config):
    DEBUG = Config.DEBUG


class ProductionConfig(Config):
    DEBUG = False


class TestingConfig(Config):
    TESTING = True
    DATABASE_PATH = ":memory:"
    DEBUG = False


# Map name → class for the factory to look up.
config_by_name: dict[str, type[Config]] = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
