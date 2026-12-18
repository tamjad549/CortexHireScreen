from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CandidateResult(BaseModel):
    name: str
    candidate_id: str = ""
    score: float
    semantic: float
    experience_years: int = 0
    skills_match_percentage: float | None = None
    decision: Literal["shortlisted", "rejected", "reviewed", "pending"] = "pending"
    note: str = ""
    matched_skills: list[str]
    missing_skills: list[str]


class RankResponse(BaseModel):
    job_id: str | None = None
    job_skills: list[str]
    required_experience_years: int | None = None
    results: list[CandidateResult]
    skipped: dict[str, str] = {}

class QuestionRequest(BaseModel):
    job_description: str
    name: str
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    count: int = 6


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=20, max_length=20000)

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value):
        value = value.strip() if isinstance(value, str) else value
        if not value:
            raise ValueError("Job title is required.")
        return value

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value):
        value = value.strip() if isinstance(value, str) else value
        if not value:
            raise ValueError("Job description is required.")
        return value


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=20, max_length=20000)

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("Job title cannot be blank.")
        return value

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if not value:
                raise ValueError("Job description cannot be blank.")
        return value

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
    decision: Literal["shortlisted", "rejected", "reviewed", "pending"]
    note: str = Field(default="", max_length=2000)


class FeedbackResponse(BaseModel):
    job_id: str
    candidate_id: str
    candidate_name: str
    decision: Literal["shortlisted", "rejected", "reviewed", "pending"]
    note: str
    updated_at: datetime


class ShortlistResponse(BaseModel):
    job_id: str
    candidates: list[CandidateResult]


class DashboardSummary(BaseModel):
    total_resumes_processed: int
    shortlisted_candidates: int
    average_match_score: float | None
    candidates_requiring_review: int


class QuestionResponse(BaseModel):
    source: str
    questions: list[str]
