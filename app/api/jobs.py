from fastapi import APIRouter, Depends, HTTPException, Response
from app.auth import require_user

from app.schemas import DashboardSummary, JobCreate, JobResponse, JobUpdate
from app.services import store

router = APIRouter()


@router.get("/dashboard", response_model=DashboardSummary)
def dashboard_summary(user=Depends(require_user)):
    return store.get_dashboard_summary(user["id"])


@router.post("/jobs", response_model=JobResponse, status_code=201)
def create_job(req: JobCreate, user=Depends(require_user)):
    return store.create_job(user["id"], req.title, req.description)


@router.get("/jobs", response_model=list[JobResponse])
def jobs(user=Depends(require_user)):
    return store.list_jobs(user["id"])


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: str, user=Depends(require_user)):
    job = store.get_job(user["id"], job_id)
    if job is None:
        raise HTTPException(404, "Job posting not found")
    return job


@router.put("/jobs/{job_id}", response_model=JobResponse)
def update_job(job_id: str, req: JobUpdate, user=Depends(require_user)):
    job = store.update_job(user["id"], job_id, **req.model_dump(exclude_none=True))
    if job is None:
        raise HTTPException(404, "Job posting not found")
    return job


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: str, user=Depends(require_user)):
    if not store.delete_job(user["id"], job_id):
        raise HTTPException(404, "Job posting not found")
    return Response(status_code=204)


@router.get("/jobs/{job_id}/shortlist")
def shortlist(job_id: str, user=Depends(require_user)):
    result = store.get_shortlist(user["id"], job_id)
    if result is None:
        raise HTTPException(404, "Job posting not found")
    return {"job_id": job_id, "candidates": result}
