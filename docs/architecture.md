# Architecture & Scope — AI Resume Analyzer & Job Matcher

## 1. Goal & Target Features
Build an end-to-end web application where recruiters or hiring managers can:
1. Upload candidate resumes (PDF).
2. Extract structured candidate information (hybrid regex + LLM).
3. Create, edit, and save job descriptions.
4. Analyze candidate-to-job fit using an LLM and semantic embeddings.
5. Receive consistent, schema-validated JSON evaluations (`0–100` score, matched/missing skills, strengths, gaps, recommendation).
6. Compare and filter ranked candidates per job on an interactive dashboard.

---

## 2. User Flow & Data Flow (60-Second Overview)

```
+------------------+       POST /resumes (PDF)        +----------------------------+
|                  | -------------------------------> | FastAPI Backend            |
|  React Frontend  |                                  |  1. Validate PDF & size    |
|  (Vite + Tailwind| <------------------------------- |  2. Extract text (plumber) |
|   + Recharts)    |    Structured Candidate JSON     |  3. Regex + LLM parse      |
|                  |                                  +-------------+--------------+
|  Pages:          |                                                | save to `resumes`
|  - Upload (/)    |       POST /jobs                               v
|  - Jobs (/jobs)  | -------------------------------> +----------------------------+
|  - Results       |       POST /analyses             | MongoDB                    |
|  - Dashboard     | -------------------------------> |  - resumes                 |
+--------+---------+                                  |  - jobs                    |
         ^                                            |  - analyses (cached pair)  |
         |        Ranked Scores + Insights            |  - usage_logs              |
         +------------------------------------------- +-------------+--------------+
                                                                    ^
                                                                    | prompt + embeddings
                                                                    v
                                                      +----------------------------+
                                                      | LLM Provider (Google Gemini|
                                                      | via services/llm_service)  |
                                                      +----------------------------+
```

### Step-by-Step Flow
1. **Upload & Extract:** User uploads a PDF resume → Backend validates MIME type and size → `pdfplumber` extracts text → Regex baseline extracts email, phone, URLs, and known skills → LLM structures full profile (name, skills, experience, education, projects) → Merged profile is saved in `resumes`.
2. **Job Setup:** User enters a job title and description (plus optional required skills) → Saved in `jobs` (with optional LLM skill extraction and embedding generation).
3. **Match Analysis:** User picks a resume and job → Backend checks `analyses` cache (`resume_id + job_id`) → If not cached (or `?force=true`), computes semantic similarity via embeddings, sends resume + job to LLM with prompt-injection guards, validates response against the `Evaluation` Pydantic schema, computes blended score (`0.6 * llm_score + 0.4 * semantic * 100`), logs token usage/latency in `usage_logs`, and persists to `analyses`.
4. **Dashboard:** User selects a job → Views candidates ranked by score, filters by minimum score or skill, and inspects score distribution and common missing skills charts.

---

## 3. Technology Stack & Architectural Decisions

| Layer | Choice | Rationale |
|---|---|---|
| **Frontend** | React (Vite), Tailwind CSS, React Router, Recharts | Fast dev loop, clean SPA routing, quick data visualization for the dashboard. |
| **Backend** | Python FastAPI + Pydantic v2 | Automatic request/response validation, clean async support, built-in Swagger UI (`/docs`). |
| **Database** | MongoDB (`pymongo`) | Natural fit for nested parsed resumes, flexible evaluation JSON, and array-stored embeddings. |
| **LLM & Embeddings Provider** | **Google Gemini** (via `google-genai` SDK) | Single provider keeps scope tight and provides both structured JSON generation and text embeddings. |

### Provider & Configuration Decision
- **Chosen Provider:** **Google Gemini** (defaulting to a Gemini Flash model configured in `.env`, e.g., `LLM_MODEL`, with `LLM_API_KEY` never committed to Git).
- **Isolation:** All LLM and embedding API calls live strictly inside `backend/app/services/llm_service.py`. Model names and keys live exclusively in `.env` and are loaded via `pydantic-settings` (`app/config.py`), making provider or model swaps a one-file change.
- **Hybrid Extraction:** Deterministic regex + curated skill matching runs before/alongside the LLM so contact details are accurate and a non-AI fallback always exists.

---

## 4. Out of Scope (v1.0)
To ensure the project remains finishable and well-tested, the following are explicitly **excluded** from v1.0 (tracked as future work):
- User authentication, accounts, and role-based access control (login/signup).
- Billing, subscriptions, or payment processing.
- OCR for scanned/image-only PDFs (only text-based PDFs are supported; scanned PDFs return a clear error).
- Multi-language resume parsing and localization (English resumes/JDs only).
- Bulk multi-file/ZIP resume uploads and background task queues (Celery/Redis).
- Dedicated external vector database (Pinecone/Qdrant) — MongoDB arrays suffice at v1.0 scale.
