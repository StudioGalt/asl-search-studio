from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # Allows pure-Python tests before pip install
    load_dotenv = None

BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
DEMO_MEDIA_DIR = DATA_DIR / "demo_media"
THUMBNAILS_DIR = DATA_DIR / "thumbnails"
TEMP_DIR = DATA_DIR / "temp"
LIBRARY_PATH = DATA_DIR / "library.json"

for _directory in (DATA_DIR, UPLOADS_DIR, DEMO_MEDIA_DIR, THUMBNAILS_DIR, TEMP_DIR):
    _directory.mkdir(parents=True, exist_ok=True)

if load_dotenv is not None:
    load_dotenv(BACKEND_DIR / ".env")


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    def __init__(self) -> None:
        self.sign_speak_api_key: str = os.getenv("SIGN_SPEAK_API_KEY", "").strip()
        self.sign_speak_base_url: str = os.getenv(
            "SIGN_SPEAK_BASE_URL", "https://api.sign-speak.com"
        ).rstrip("/")
        # Default to mock mode if explicitly enabled OR if no API key is set yet
        env_mock = os.getenv("SIGN_SPEAK_MOCK_MODE")
        self.mock_mode: bool = (
            _as_bool(env_mock, True) if env_mock is not None else not bool(self.sign_speak_api_key)
        )
        self.public_base_url: str = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
        self.max_upload_duration_seconds: float = float(
            os.getenv("MAX_UPLOAD_DURATION_SECONDS", "600")
        )
        self.max_sign_query_duration_seconds: float = float(
            os.getenv("MAX_SIGN_QUERY_DURATION_SECONDS", "12")
        )
        raw_origins = os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        )
        self.cors_origins: list[str] = [
            origin.strip() for origin in raw_origins.split(",") if origin.strip()
        ]


settings = Settings()
