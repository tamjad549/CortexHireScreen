# Cortex HireScreen

Cortex HireScreen is a lightweight resume-screening app for recruiters. Add a role, upload PDF/DOCX resumes, compare job-fit signals, generate interview questions, export a shortlist, and record hiring decisions.

## Screenshots

Screenshots are not included yet. The application UI is served at `/` and adapts to mobile and desktop screen sizes.

## Features

- Create, select, edit, and delete saved job postings.
- Bulk upload up to 20 PDF or DOCX resumes, 5 MB per file.
- Extract PDF/DOCX text (including DOCX tables); scanned PDFs without selectable text are reported as skipped.
- Match roughly 300 software, data, and AI skills with spaCy `PhraseMatcher` and canonical skill aliases.
- Rank candidates with `BAAI/bge-small-en-v1.5` embeddings via fastembed plus the existing skill-overlap score. Experience years are shown separately and do not change the score.
- Generate interview questions through Anthropic when configured, with a local template fallback.
- Download CSV reports and save pending, shortlisted, or rejected decisions with notes.
- Keep the resume text in memory only for ranking. The JSON store holds job descriptions and candidate names, skills, scores, decisions, and notes; it does not store extracted resume text, email, or phone fields.
- Serve the build-free HTML/CSS/vanilla JS frontend and FastAPI Swagger docs from the same app.

## Architecture

```text
Browser UI (HTML/CSS/vanilla JS)
            │ same origin, JSON + multipart
            ▼
FastAPI app ─── /health, /docs
   ├── Jobs API ────────── JSON store interface
   ├── Resume rank API ─── PDF/DOCX parser → spaCy skills → fastembed
   ├── Candidate API ───── feedback + interview questions
   └── Report API ──────── CSV export
```

The app uses a single Uvicorn worker. Embeddings load lazily in the API process. The Docker image pre-downloads the ONNX model and does not install torch or sentence-transformers.

## API

Interactive API reference: `/docs`. All API routes are under `/api`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET`, `POST` | `/api/jobs` | List or create job postings |
| `GET`, `PUT`, `DELETE` | `/api/jobs/{job_id}` | Read, edit, or delete a posting |
| `POST` | `/api/rank` | Rank uploaded resumes against `job_id` or an inline `job_description` |
| `GET` | `/api/jobs/{job_id}/shortlist` | Get ranked candidates with current review decisions |
| `POST` | `/api/feedback` | Save `job_id`, `candidate_id`, decision (`pending`, `shortlisted`, `rejected`), and optional note |
| `POST`, `GET` | `/api/jobs/{job_id}/feedback` | Save or list review feedback for a posting |
| `POST` | `/api/questions` | Generate candidate interview questions |
| `POST` | `/api/report` | Export a ranking response as CSV; stored decisions and notes are included when `job_id` is supplied |

The rank request is `multipart/form-data`: either `job_id` or `job_description`, plus repeated `files` fields. Responses include candidate IDs, ranking scores, semantic similarity, skills, and experience years. Oversized-only submissions return 413; unsupported or unreadable files are described in the error or `skipped` map.

## Run locally (Windows PowerShell)

```powershell
if (-not (Test-Path .\venv\Scripts\python.exe)) { py -3.14 -m venv venv }
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m uvicorn app.main:app --port 8001
```

Open **http://127.0.0.1:8001/** for the recruiter UI and **http://127.0.0.1:8001/docs** for Swagger. On the first ranking request outside Docker, fastembed downloads the configured model. Set `LLM_API_KEY` in `.env` to enable Anthropic questions. Without a key, template questions are used.

Run tests and syntax checks:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m compileall -q app tests
```

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `development` | Enables the development CORS default |
| `LLM_API_KEY` | empty | Optional Anthropic API key |
| `LLM_MODEL` | `claude-haiku-5-5` | Anthropic model name |
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | fastembed model |
| `MAX_UPLOAD_MB` | `5` | Per-file upload limit |
| `HIRESCREEN_DATA_FILE` | `data/hire_screen.json` | JSON store path |
| `CORS_ORIGINS` | `*` in development, same-origin only otherwise | Comma-separated allowed origins |

Secrets belong in an untracked `.env`; `.env`, resumes, the JSON store, virtual environments, tests, and docs are excluded from the Docker image context as appropriate. In production, set `CORS_ORIGINS` to the specific frontend origins that need cross-origin access.

## Docker

Docker is not installed in the development environment, so the Dockerfile is checked by inspection rather than built locally.

```powershell
docker build -t cortex-hirescreen .
docker run --rm -p 8000:8000 -v cortex-data:/code/storage -e HIRESCREEN_DATA_FILE=/code/storage/hire_screen.json cortex-hirescreen
```

Then open `http://127.0.0.1:8000/`. The image uses `python:3.14-slim`, pre-downloads the embedding model at build time, and starts one worker. Mount storage outside `/code/data` so the bundled skills dictionary remains available.

## Render deploy

The included `render.yaml` defines a free Docker web service with `/health` as the health check. Create the service from the GitHub repository and deploy it through Render. Add `LLM_API_KEY` in the Render dashboard only if live Anthropic questions are needed. Render free web services spin down after 15 minutes without traffic, and their filesystem is ephemeral; jobs and feedback in `data/hire_screen.json` may be lost after a spin-down, restart, or deploy. Free web services do not support persistent disks. Use a paid hosting plan with persistent storage and point `HIRESCREEN_DATA_FILE` at its mounted path if this data must persist.

## Limitations and roadmap

- OCR for scanned PDFs is not included.
- The JSON store is for one app instance; it is not a shared database and has no multi-process locking.
- Experience extraction is a simple text pattern and is informational, not part of the score.
- The API has no authentication; deploy it only in a context appropriate for that limitation.
- Consider shared database storage, authentication, and additional skill dictionary review before broader production use.
