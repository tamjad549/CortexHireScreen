from pydantic import BaseModel


class CandidateResult(BaseModel):
    name: str
    score: float
    semantic: float
    matched_skills: list[str]
    missing_skills: list[str]


class RankResponse(BaseModel):
    job_skills: list[str]
    results: list[CandidateResult]
    skipped: dict[str, str] = {}