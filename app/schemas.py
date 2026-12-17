from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CandidateResult(BaseModel):
    name: str
    candidate_id: str = ""
    score: float
    semantic: float
    experience_years: int = 0
    decision: Literal["shortlisted", "rejected", "pending"] = "pending"
    note: str = ""
    matched_skills: list[str]
    missing_skills: list[str]


class RankResponse(BaseModel):
    job_id: str | None = None
    job_skills: list[str]
    results: list[CandidateResult]
    skipped: dict[str, str] = {}

class QuestionRequest(BaseModel):
    job_description: str
    name: str
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    count: int = 6


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=20, max_length=20000)


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=20, max_length=20000)

    @model_validator(mode="after")
    def require_updates(self):
        if self.title is None and self.description is None:
            raise ValueError("Provide a title or description to update")
        return self


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: str
    title: str
    description: str
    created_at: datetime
    updated_at: datetime


class FeedbackRequest(BaseModel):
    job_id: str | None = None
    candidate_id: str
    decision: Literal["shortlisted", "rejected", "pending"]
    note: str = Field(default="", max_length=2000)


class FeedbackResponse(BaseModel):
    job_id: str
    candidate_id: str
    candidate_name: str
    decision: Literal["shortlisted", "rejected", "pending"]
    note: str
    updated_at: datetime


class ShortlistResponse(BaseModel):
    job_id: str
    candidates: list[CandidateResult]


class QuestionResponse(BaseModel):
    source: str
    questions: list[str]
