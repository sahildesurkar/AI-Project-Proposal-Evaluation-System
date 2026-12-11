"""
core/config.py
──────────────
Loads all settings from the .env file.
Pydantic automatically validates types and raises clear errors
if a required variable is missing.
"""

import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str

    # JWT
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Gemini AI (optional — won't crash if missing)
    GEMINI_API_KEY: str = ""

    # Automatic AI Rejection Threshold (Percentage: 60.0%)
    SIMILARITY_REJECTION_THRESHOLD: float = 60.0

    # Similarity thresholds (tune these on your dataset)
    THRESHOLD_UNIQUE: float = 0.40   # below → unique
    THRESHOLD_HIGH: float = 0.60     # 60% or higher → auto-rejected by AI

    # Sentence Transformer model name (from HuggingFace)
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # SMTP Configuration for Email OTP
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@similaritycheck.edu"
    SMTP_USE_TLS: bool = True

    # Uploads
    UPLOAD_DIR: str = "uploads/synopsis"

    # OTP configuration
    OTP_EXPIRE_MINUTES: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 60

    # Tell pydantic to read from .env file (either cwd or backend root)
    model_config = SettingsConfigDict(
        env_file=(
            ".env",
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
        ),
        extra="ignore",
    )


# Single global instance used everywhere
settings = Settings()
