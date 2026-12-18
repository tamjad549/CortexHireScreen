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
- Download CSV reports and save pending, reviewed, shortlisted, or rejected decisions with notes.
- Show persisted dashboard totals for processed resumes, shortlisted candidates, average match score, and candidates still pending review.
- Break candidate review into skills match, extracted experience versus an explicit role minimum when present, semantic similarity, and missing skills. The UI explains the score formula; experience remains outside the score.
- Require account sign-in before using hiring APIs. Passwords are stored as scrypt hashes; sessions use signed, HttpOnly, SameSite cookies with production Secure cookies.
- Store accounts, job postings, candidate evaluation metadata, and feedback in a relational database. Every job and candidate operation is scoped to the authenticated owner. Resume text and original files are not stored.
- Serve the build-free HTML/CSS/vanilla JS frontend and FastAPI Swagger docs from the same app.

## Architecture

```text
Browser UI (HTML/CSS/vanilla JS)
            │ same origin, JSON + multipart
            ▼
FastAPI app ─── /health, /docs
   ├── Jobs API ────────── owner-scoped relational store
   ├── Resume rank API ─── PDF/DOCX parser → spaCy skills → fastembed
   ├── Candidate API ───── feedback + interview questions
   └── Report API ──────── CSV export
```

The app uses a single Uvicorn worker. Embeddings load lazily in the API process. The Docker image pre-downloads the ONNX model and does not install torch or sentence-transformers. SQLAlchemy supports local SQLite and PostgreSQL through psycopg. Alembic migrations create and evolve the relational schema.

## API

Interactive API reference: `/docs`. All API routes are under `/api`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/api/auth/signup` | Create an account and sign in |
| `POST` | `/api/auth/signin` | Start a session |
| `POST` | `/api/auth/signout` | Clear the session cookie |
| `GET` | `/api/auth/me` | Current account |
| `GET` | `/api/dashboard` | Summary counts and average from persisted candidate records |
| `GET`, `POST` | `/api/jobs` | List or create job postings |
| `GET`, `PUT`, `DELETE` | `/api/jobs/{job_id}` | Read, edit, or delete a posting |
| `POST` | `/api/rank` | Rank uploaded resumes against `job_id` or an inline `job_description` |
| `GET` | `/api/jobs/{job_id}/shortlist` | Get ranked candidates with current review decisions |
| `POST` | `/api/feedback` | Save `job_id`, `candidate_id`, decision (`pending`, `reviewed`, `shortlisted`, `rejected`), and optional note |
| `POST`, `GET` | `/api/jobs/{job_id}/feedback` | Save or list review feedback for a posting |
| `POST` | `/api/questions` | Generate candidate interview questions |
| `POST` | `/api/report` | Export a ranking response as CSV; stored decisions and notes are included when `job_id` is supplied |

The rank request is `multipart/form-data`: either `job_id` or `job_description`, plus repeated `files` fields. Responses include candidate IDs, ranking scores, semantic similarity, recognized-skill overlap, extracted experience years, and an explicit experience minimum when the job description states one. Oversized-only submissions return 413; unsupported or unreadable files are described in the error or `skipped` map.

## Run locally (Windows PowerShell)

```powershell
if (-not (Test-Path .\venv\Scripts\python.exe)) { py -3.14 -m venv venv }
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m alembic upgrade head
python -m uvicorn app.main:app --port 8001
```

Open **http://127.0.0.1:8001/** for sign-up/sign-in and the recruiter UI and **http://127.0.0.1:8001/docs** for Swagger. SQLite is the local default at `data/hire_screen.db`; switch `DATABASE_URL` to PostgreSQL for a shared deployment. On the first ranking request outside Docker, fastembed downloads the configured model. Set `LLM_API_KEY` in `.env` to enable Anthropic questions. Without a key, template questions are used.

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
| `DATABASE_URL` | `sqlite:///./data/hire_screen.db` | SQLAlchemy URL; use persistent PostgreSQL in deployment |
| `SESSION_SECRET_KEY` | generated for development | Secret for signing session cookies; set a random value of at least 32 characters in production |
| `SESSION_MAX_AGE_SECONDS` | `43200` | Maximum session lifetime |
| `CORS_ORIGINS` | `*` in development, same-origin only otherwise | Comma-separated allowed origins |

Secrets belong in an untracked `.env`; `.env`, resumes, the local database, virtual environments, tests, and docs are excluded from the Docker image context as appropriate. Serve the UI and API from the same origin. If cross-origin access is needed, allow only trusted origins.

## Docker

The container runs `alembic upgrade head` before starting the API. Use a persistent PostgreSQL service for deployed data.

```powershell
docker build -t cortex-hirescreen .
docker run --rm -p 8000:8000 -e DATABASE_URL="postgresql+psycopg://user:password@host:5432/hirescreen" -e SESSION_SECRET_KEY="replace-with-a-random-secret" cortex-hirescreen
```

Then open `http://127.0.0.1:8000/`. The image uses `python:3.14-slim`, pre-downloads the embedding model at build time, and starts one worker. Mount storage outside `/code/data` so the bundled skills dictionary remains available.

## Render deploy

The included `render.yaml` configures a Docker web service and prompts for `DATABASE_URL`; set it to your PostgreSQL database URL in the Render dashboard. The blueprint generates `SESSION_SECRET_KEY`. Add `LLM_API_KEY` only if live Anthropic questions are needed. No live deployment was performed as part of this code change.

## Limitations and roadmap

- OCR for scanned PDFs is not included.
- Experience extraction is a simple text pattern and is informational, not part of the score.
- Scanned-PDF OCR is not included.
- Legacy `data/hire_screen.json` is never auto-assigned to a new account. Create the intended account, then explicitly import with `python scripts/import_legacy_json.py --owner recruiter@example.com --file data/hire_screen.json`. The source file is left intact.
- Deployment requires an operator-provided persistent PostgreSQL URL and optional Anthropic API key. Configure provider backups and access controls before using real hiring records.
