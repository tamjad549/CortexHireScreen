from fastapi.concurrency import run_in_threadpool
import csv
import io
from fastapi.concurrency import run_in_threadpool
from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from app.schemas import QuestionRequest, QuestionResponse, RankResponse
from app.services.questions import generate_questions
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
@router.post("/questions", response_model=QuestionResponse)
async def questions(req: QuestionRequest):
    return await run_in_threadpool(
        generate_questions, req.job_description, req.name,
        req.matched_skills, req.missing_skills, req.count,
    )


@router.post("/report")
def report(data: RankResponse):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Rank", "Candidate", "Score", "Semantic", "Matched skills", "Missing skills"])
    for i, r in enumerate(data.results, 1):
        w.writerow([i, r.name, r.score, r.semantic, ", ".join(r.matched_skills), ", ".join(r.missing_skills)])
    return Response(
        buf.getvalue(), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=shortlist.csv"},
    )
