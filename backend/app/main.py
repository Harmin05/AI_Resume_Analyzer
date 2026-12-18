from fastapi import FastAPI

app = FastAPI(title="AI Resume Analyzer")


@app.get("/health")
def health():
    return {"status": "ok"}
