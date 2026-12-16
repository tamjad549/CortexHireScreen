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

class QuestionRequest(BaseModel):

    job_description: str
    name: str
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    count: int = 6


class QuestionResponse(BaseModel):
    source: str
    questions: list[str]