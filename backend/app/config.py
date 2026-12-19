from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or backend/.env."""

    llm_api_key: str = Field(min_length=1)
    llm_model: str = Field(min_length=1)
    mongo_uri: str = Field(min_length=1)
    mongo_db_name: str = "ai_resume_analyzer"
    max_upload_mb: int = Field(default=5, ge=1, le=50)
    frontend_origin: str = "http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=ENV_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
