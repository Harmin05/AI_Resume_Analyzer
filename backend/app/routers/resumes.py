from pathlib import Path
from fastapi import APIRouter, File, HTTPException, UploadFile
from app.config import settings
from app.services.pdf_service import PDFExtractionError, extract_text
from app.services.regex_extractor import extract_baseline

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("")
async def upload_resume(file: UploadFile = File(...)):
    """Accept a PDF resume upload, extract text, and run rule-based baseline extraction."""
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

    return {
        "filename": filename,
        "content_type": file.content_type,
        "file_size_bytes": len(data),
        "text_length": len(raw_text),
        "text_preview": raw_text[:500],
        "raw_text": raw_text,
        "baseline": baseline.model_dump(),
        "status": "extracted",
    }
