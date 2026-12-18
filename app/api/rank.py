import hashlib
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.config import get_settings
from app.auth import require_user
from app.schemas import RankResponse
from app.services import store
from app.services.parser import extract_text
from app.services.ranking import rank_candidates
from app.services.skills import extract_required_experience_years, extract_skills

router = APIRouter()
MAX_FILES = 20


@router.post("/rank", response_model=RankResponse)
async def rank(
    files: list[UploadFile] = File(...),
    job_id: str | None = Form(default=None),
    job_description: str | None = Form(default=None, min_length=20, max_length=20000),
    user=Depends(require_user),
):
    if not files:
        raise HTTPException(422, "Upload at least one PDF or DOCX resume")
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"Maximum {MAX_FILES} resumes per request")
    if job_id and job_description:
        raise HTTPException(400, "Provide either job_id or job_description, not both")
    if job_id:
        job = store.get_job(user["id"], job_id)
        if job is None:
            raise HTTPException(404, "Job posting not found")
        description = job["description"]
    elif job_description:
        job = store.create_job(user["id"], "Untitled job posting", job_description)
        job_id = job["job_id"]
        description = job_description
    else:
        raise HTTPException(422, "Provide a saved job_id or job_description")

    limit_mb = get_settings().max_upload_mb
    limit = limit_mb * 1024 * 1024
    resumes: dict[str, str] = {}
    hashes: dict[str, str] = {}
    seen_hashes: set[str] = set()
    skipped: dict[str, str] = {}

    for upload in files:
        original_name = upload.filename or "unknown"
        name = original_name
        suffix = 2
        while name in resumes or name in skipped:
            name = f"{original_name} ({suffix})"
            suffix += 1
        content = await upload.read(limit + 1)
        if len(content) > limit:
            skipped[name] = f"File exceeds the {limit_mb} MB per-file limit"
            continue
        digest = hashlib.sha256(content).hexdigest()
        if digest in seen_hashes:
            skipped[name] = "Duplicate resume content in this upload was skipped"
            continue
        try:
            text = extract_text(original_name, content)
        except ValueError:
            skipped[name] = "Unsupported file type; upload a PDF or DOCX file"
            continue
        except Exception:
            skipped[name] = "Could not read this file; check that it is a valid PDF or DOCX"
            continue
        if not text:
            skipped[name] = (
                "This PDF has no selectable text; scanned PDFs are not supported because OCR is not configured"
            )
            continue
        resumes[name] = text
        hashes[name] = digest
        seen_hashes.add(digest)

    if not resumes:
        if any("per-file limit" in message for message in skipped.values()):
            raise HTTPException(413, "Every uploaded resume exceeds the per-file size limit")
        details = "; ".join(f"{name}: {message}" for name, message in skipped.items())
        raise HTTPException(422, f"No valid resumes found. {details}")

    results = await run_in_threadpool(rank_candidates, description, resumes)
    persisted_results = store.save_candidates(user["id"], job_id, results, hashes)
    if persisted_results is None:
        raise HTTPException(404, "Job posting not found")
    return RankResponse(
        job_id=job_id,
        job_skills=extract_skills(description),
        required_experience_years=extract_required_experience_years(description),
        results=persisted_results,
        skipped=skipped,
    )
