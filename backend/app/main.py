from fastapi import FastAPI
from app.config import settings

app = FastAPI(title="AI Resume Analyzer")


@app.get("/health")
def health():
    return {"status": "ok", "model": settings.llm_model}
