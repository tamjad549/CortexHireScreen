from fastapi import APIRouter, HTTPException, Response

from app.schemas import JobCreate, JobResponse, JobUpdate
from app.services import store

router = APIRouter()


@router.post("/jobs", response_model=JobResponse, status_code=201)
def create_job(req: JobCreate):
    return store.create_job(req.title, req.description)


@router.get("/jobs", response_model=list[JobResponse])
def jobs():
    return store.list_jobs()


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: str):
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(404, "Job posting not found")
    return job


@router.put("/jobs/{job_id}", response_model=JobResponse)
def update_job(job_id: str, req: JobUpdate):
    job = store.update_job(job_id, **req.model_dump(exclude_none=True))
    if job is None:
        raise HTTPException(404, "Job posting not found")
    return job


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: str):
    if not store.delete_job(job_id):
        raise HTTPException(404, "Job posting not found")
    return Response(status_code=204)


@router.get("/jobs/{job_id}/shortlist")
def shortlist(job_id: str):
    result = store.get_shortlist(job_id)
    if result is None:
        raise HTTPException(404, "Job posting not found")
    return {"job_id": job_id, "candidates": result}
