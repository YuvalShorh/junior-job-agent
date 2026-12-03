import re

from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal


DEFAULT_JOB_CATEGORIES = (
    "Frontend", "Backend", "Full Stack", "Cyber Security", "DevOps",
    "Data Science", "Data Engineering", "AI", "QA", "IT", "NOC",
    "Embedded", "Mobile", "Other",
)


def category_key(value: str) -> str:
    return re.sub(r"[\s_\-]+", "", value.casefold())


class JobPosting(BaseModel):
    is_job: bool

    job_title: Optional[str] = None
    company: Optional[str] = None
    category: str | None = None

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        label = " ".join(value.split())
        if not label or len(label) > 64 or not label[0].isalpha():
            return None
        key = category_key(label)
        if key in {"malwareresearch", "malwareanalysis", "malwareresearcher"}:
            return "Malware Research"
        return next((name for name in DEFAULT_JOB_CATEGORIES if category_key(name) == key), label)
    seniority: Optional[Literal[
        "Intern",
        "Junior",
        "Mid",
        "Senior",
        "Lead"
    ]] = None

    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)

    experience_min: Optional[int] = None
    experience_max: Optional[int] = None

    location: Optional[str] = None

    seniority_conflict: bool = False

    work_mode: Optional[Literal[
        "Remote",
        "Hybrid",
        "On-site"
    ]] = None
