from fastapi import APIRouter

from app.api.candidates import router as candidates_router
from app.api.jobs import router as jobs_router
from app.api.rank import router as rank_router
from app.api.reports import router as reports_router
from app.auth import router as auth_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(jobs_router)
router.include_router(rank_router)
router.include_router(candidates_router)
router.include_router(reports_router)
