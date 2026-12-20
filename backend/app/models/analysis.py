from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from app.models.common import utc_now


class Evaluation(BaseModel):
    """Validated structured output produced by the LLM."""

    model_config = ConfigDict(extra="forbid")

    match_score: int = Field(ge=0, le=100)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    experience_summary: str = Field(min_length=1)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    recommendation: str = Field(min_length=1)


class AnalysisIn(BaseModel):
    """Request schema for running a resume-to-job match analysis."""

    resume_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)


class AnalysisDocument(BaseModel):
    """MongoDB document shape for the `analyses` collection."""

    resume_id: str
    job_id: str
    llm_score: int = Field(ge=0, le=100)
    semantic_score: float | None = Field(default=None, ge=0.0, le=1.0)
    final_score: int = Field(ge=0, le=100)
    evaluation: Evaluation
    created_at: datetime = Field(default_factory=utc_now)


class AnalysisOut(BaseModel):
    """API response schema for a match analysis."""

    id: str
    resume_id: str
    job_id: str
    candidate_name: str | None = None
    job_title: str | None = None
    llm_score: int
    semantic_score: float | None = None
    final_score: int
    evaluation: Evaluation
    cached: bool = False
    created_at: datetime
