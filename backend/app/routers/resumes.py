from pathlib import Path
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pymongo.errors import PyMongoError
from app.config import settings
from app.db import get_db
from app.models.resume import ParsedResume, RegexBaseline, ResumeDocument, ResumeOut
from app.services.llm_service import LLMServiceError
from app.services.pdf_service import PDFExtractionError, extract_text
from app.services.prompt_service import build_resume_request, load_resume_system_instruction
from app.services.regex_extractor import extract_baseline
from app.services.structured_output import StructuredOutputError, generate_validated

router = APIRouter(prefix="/resumes", tags=["resumes"])


def _save_resume(document: ResumeDocument) -> str:
    """Persist a validated resume document and return its MongoDB ID."""
    result = get_db().resumes.insert_one(document.model_dump(mode="python"))
    return str(result.inserted_id)


def _merge_profile(parsed: ParsedResume, baseline: RegexBaseline) -> ParsedResume:
    """Combine model extraction with deterministic contact and skills results."""

    def unique(values: list[str]) -> list[str]:
        merged: list[str] = []
        seen: set[str] = set()
        for value in values:
            key = value.casefold()
            if key not in seen:
                seen.add(key)
                merged.append(value)
        return merged

    return ParsedResume(
        **{
            **parsed.model_dump(),
            "email": baseline.email or parsed.email,
            "phone": baseline.phone or parsed.phone,
            "links": unique([*baseline.links, *parsed.links]),
            "skills": unique([*baseline.skills_found, *parsed.skills]),
        }
    )


@router.post("", response_model=ResumeOut, status_code=201)
async def upload_resume(file: UploadFile = File(...)):
    """Extract, parse, merge, and persist an uploaded PDF resume."""
    filename = file.filename or "resume.pdf"
    if file.content_type != "application/pdf" or Path(filename).suffix.lower() != ".pdf":
        raise HTTPException(status_code=415, detail="Only PDF files are allowed")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    # Read 1 byte past the limit so oversized files fail fast without buffering unbounded memory.
    data = await file.read(max_bytes + 1)

    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large (max {settings.max_upload_mb} MB)",
        )
    if not data.lstrip().startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="Invalid PDF file signature")

    try:
        raw_text = extract_text(data)
    except PDFExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    baseline = extract_baseline(raw_text)

    try:
        parsed_by_llm = await run_in_threadpool(
            generate_validated,
            build_resume_request(raw_text),
            ParsedResume,
            system_instruction=load_resume_system_instruction(),
        )
    except (LLMServiceError, StructuredOutputError) as exc:
        raise HTTPException(
            status_code=502,
            detail="Resume parsing service failed to return a valid profile. Please retry.",
        ) from exc

    parsed = _merge_profile(parsed_by_llm, baseline)
    document = ResumeDocument(
        filename=filename,
        content_type="application/pdf",
        file_size_bytes=len(data),
        raw_text=raw_text,
        baseline=baseline,
        parsed=parsed,
    )

    try:
        resume_id = await run_in_threadpool(_save_resume, document)
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503,
            detail="Resume was parsed but could not be saved because the database is unavailable.",
        ) from exc

    return ResumeOut(id=resume_id, **document.model_dump(mode="python"))
