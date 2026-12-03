from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


ApplicationStatus = Literal["review", "to_apply", "applied", "interview"]


class JobTracking(BaseModel):
    is_saved: bool = False
    application_status: ApplicationStatus | None = None
    applied_at: datetime | None = None


class JobTrackingUpdate(BaseModel):
    is_saved: bool | None = None
    application_status: ApplicationStatus | None = None


class JobResponse(JobTracking):
    id: int
    job_title: str | None = None
    company: str | None = None
    category: str | None = None
    seniority: str | None = None
    experience_min: int | None = None
    experience_max: int | None = None
    location: str | None = None
    work_mode: str | None = None
    seniority_conflict: bool
    source: str | None = None
    job_url: str | None = None
    created_at: datetime
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)


class CategoryCount(BaseModel):
    category: str | None = None
    job_count: int


class SkillStatistic(BaseModel):
    skill: str
    required_count: int
    preferred_count: int
    total_count: int
    required_percentage: float
    preferred_percentage: float
    total_percentage: float


class SkillStatisticsResponse(BaseModel):
    total_jobs: int
    skills: list[SkillStatistic]


class HealthResponse(BaseModel):
    status: str
    total_jobs: int


class DashboardSummaryResponse(BaseModel):
    total_jobs: int
    entry_level_jobs: int
    companies: int
    unique_skills: int
