from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pymongo.errors import PyMongoError
from app.config import settings
from app.db import close_db, ping_db
from app.models import JobIn
from app.routers.resumes import router as resumes_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    close_db()


app = FastAPI(title="AI Resume Analyzer", lifespan=lifespan)
app.include_router(resumes_router)


@app.get("/health")
def health():
    return {"status": "ok", "model": settings.llm_model}


@app.get("/health/db")
def health_db():
    try:
        db_name = ping_db()
    except PyMongoError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database unavailable: {exc}",
        ) from exc
    return {"status": "ok", "database": db_name}


@app.post("/validate/job", tags=["validation"])
def validate_job_schema(job: JobIn):
    """Temporary validation check endpoint for Part 6 schema verification."""
    return {"valid": True, "job": job}
