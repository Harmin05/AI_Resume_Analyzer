from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from app.models.common import utc_now


class ExperienceItem(BaseModel):
    """Single work experience entry extracted from a resume."""

    model_config = ConfigDict(extra="forbid")

    company: str | None = None
    role: str | None = None
    duration: str | None = None
    summary: str | None = None


class EducationItem(BaseModel):
    """Single education entry extracted from a resume."""

    model_config = ConfigDict(extra="forbid")

    institution: str | None = None
    degree: str | None = None
    year: str | None = None


class ProjectItem(BaseModel):
    """Single project entry extracted from a resume."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    description: str | None = None
    technologies: list[str] = Field(default_factory=list)


class RegexBaseline(BaseModel):
    """Deterministic non-AI extraction results."""

    email: str | None = None
    phone: str | None = None
    links: list[str] = Field(default_factory=list)
    skills_found: list[str] = Field(default_factory=list)


class ParsedResume(BaseModel):
    """Merged candidate profile parsed from the resume."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    links: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)


class ResumeDocument(BaseModel):
    """MongoDB document shape for the `resumes` collection."""

    filename: str = Field(min_length=1)
    content_type: str = "application/pdf"
    file_size_bytes: int = Field(ge=1)
    raw_text: str = Field(min_length=1)
    baseline: RegexBaseline = Field(default_factory=RegexBaseline)
    parsed: ParsedResume = Field(default_factory=ParsedResume)
    embedding: list[float] | None = None
    created_at: datetime = Field(default_factory=utc_now)


class ResumeOut(BaseModel):
    """API response schema for a single resume."""

    id: str
    filename: str
    content_type: str
    file_size_bytes: int
    raw_text: str
    baseline: RegexBaseline
    parsed: ParsedResume
    created_at: datetime


class ResumeSummaryOut(BaseModel):
    """Lightweight API response schema for resume listings."""

    id: str
    filename: str
    candidate_name: str | None = None
    email: str | None = None
    skills: list[str] = Field(default_factory=list)
    created_at: datetime
