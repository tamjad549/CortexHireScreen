from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from app.schemas import (
    FeedbackRequest,
    FeedbackResponse,
    QuestionRequest,
    QuestionResponse,
)
from app.auth import require_user
from app.services import store
from app.services.questions import generate_questions

router = APIRouter()


def _record_feedback(owner_id: str, job_id: str, candidate_id: str, decision: str, note: str):
    result = store.save_feedback(owner_id, job_id, candidate_id, decision, note)
    if result is None:
        if store.get_job(owner_id, job_id) is None:
            raise HTTPException(404, "Job posting not found")
        raise HTTPException(404, "Candidate has not been ranked for this job")
    return result


@router.post("/feedback", response_model=FeedbackResponse)
def feedback(req: FeedbackRequest, user=Depends(require_user)):
    if not req.job_id:
        raise HTTPException(422, "job_id is required")
    return _record_feedback(user["id"], req.job_id, req.candidate_id, req.decision, req.note)


@router.post("/jobs/{job_id}/feedback", response_model=FeedbackResponse)
def job_feedback(job_id: str, req: FeedbackRequest, user=Depends(require_user)):
    return _record_feedback(user["id"], job_id, req.candidate_id, req.decision, req.note)


@router.get("/jobs/{job_id}/feedback", response_model=list[FeedbackResponse])
def list_job_feedback(job_id: str, user=Depends(require_user)):
    result = store.list_feedback(user["id"], job_id)
    if result is None:
        raise HTTPException(404, "Job posting not found")
    return result


@router.post("/questions", response_model=QuestionResponse)
async def questions(req: QuestionRequest, user=Depends(require_user)):
    return await run_in_threadpool(
        generate_questions,
        req.job_description,
        req.name,
        req.matched_skills,
        req.missing_skills,
        req.count,
    )
