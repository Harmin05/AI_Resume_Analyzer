"""Load versioned prompt instructions and build data-only LLM requests."""

import json
from pathlib import Path
from typing import Any

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _load_prompt(filename: str) -> str:
    """Read a prompt shipped with the application, independent of the CWD."""
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8").strip()


def load_resume_system_instruction() -> str:
    """Return the v1 resume extraction rules and exact output shape."""
    return _load_prompt("parse_resume_v1.txt")


def build_resume_request(resume_text: str) -> str:
    """Serialize resume text as untrusted input data for the model."""
    return "Extract the candidate profile from this JSON input:\n" + json.dumps(
        {"resume_text": resume_text}, ensure_ascii=False
    )


def load_match_system_instruction() -> str:
    """Return the v1 job matching rules and exact output shape."""
    return _load_prompt("match_v1.txt")


def build_match_request(
    parsed_resume: dict[str, Any],
    job_title: str,
    job_description: str,
    required_skills: list[str] | None = None,
) -> str:
    """Serialize candidate and job facts as untrusted input data."""
    payload = {
        "resume": parsed_resume,
        "job": {
            "title": job_title,
            "description": job_description,
            "required_skills": required_skills or [],
        },
    }
    return "Evaluate the candidate against the job using this JSON input:\n" + json.dumps(
        payload, ensure_ascii=False
    )
