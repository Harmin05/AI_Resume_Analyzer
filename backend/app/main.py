from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pymongo.errors import PyMongoError
from app.config import settings
from app.db import close_db, ping_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    close_db()


app = FastAPI(title="AI Resume Analyzer", lifespan=lifespan)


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
