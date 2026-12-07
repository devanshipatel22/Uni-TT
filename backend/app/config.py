import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "storage" / "uploads"
TEMPLATE_DIR = BASE_DIR / "storage" / "templates"
EXPORT_DIR = BASE_DIR / "storage" / "exports"

for d in (UPLOAD_DIR, TEMPLATE_DIR, EXPORT_DIR):
    d.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    APP_NAME: str = "University Timetable Management & Automated Scheduling Portal"
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'timetable.db').as_posix()}"
    )
    SECRET_KEY: str = os.getenv(
        "SECRET_KEY", "uni-tt-portal-dev-secret-key-change-in-prod-2026"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    GOOGLE_REDIRECT_URI: str = os.getenv(
        "GOOGLE_REDIRECT_URI", "http://127.0.0.1:8010/api/import-export/gsheets/callback"
    )

    class Config:
        env_file = ".env"


settings = Settings()
