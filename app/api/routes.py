from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.config import get_settings
from app.schemas import RankResponse
from app.services.parser import extract_text
from app.services.ranking import rank_candidates
from app.services.skills import extract_skills

router = APIRouter()
MAX_FILES = 20


@router.post("/rank", response_model=RankResponse)
async def rank(
    job_description: str = Form(..., min_length=20),
    files: list[UploadFile] = File(...),
):
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"Ek request mein max {MAX_FILES} resumes")

    limit = get_settings().max_upload_mb * 1024 * 1024
    resumes: dict[str, str] = {}
    skipped: dict[str, str] = {}

    for f in files:
        name = f.filename or "unknown"
        data = await f.read(limit + 1)
        if len(data) > limit:
            skipped[name] = "file bohot badi hai"
            continue
        try:
            text = extract_text(name, data)
        except Exception as exc:
            skipped[name] = str(exc)
            continue
        if not text:
            skipped[name] = "text nahi mila (scanned PDF?)"
            continue
        resumes[name] = text

    if not resumes:
        raise HTTPException(422, f"Koi valid resume nahi mila: {skipped}")

    results = await run_in_threadpool(rank_candidates, job_description, resumes)
    return RankResponse(
        job_skills=extract_skills(job_description),
        results=results,
        skipped=skipped,
    )