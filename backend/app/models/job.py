from datetime import datetime
from pydantic import BaseModel, Field, field_validator
from app.models.common import utc_now


class JobIn(BaseModel):
    """Request schema for creating or updating a job description."""

    title: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=30, max_length=15000)
    required_skills: list[str] = Field(default_factory=list)

    @field_validator("title", "description", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("required_skills", mode="before")
    @classmethod
    def normalize_skills(cls, value: list[str] | None) -> list[str]:
        if not value:
            return []
        return [s.strip() for s in value if isinstance(s, str) and s.strip()]


class JobDocument(BaseModel):
    """MongoDB document shape for the `jobs` collection."""

    title: str
    description: str
    required_skills: list[str] = Field(default_factory=list)
    embedding: list[float] | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class JobOut(BaseModel):
    """API response schema for a job description."""

    id: str
    title: str
    description: str
    required_skills: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
