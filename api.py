from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from analytics import (
    count_jobs,
    count_jobs_by_category,
    get_dashboard_summary,
    get_skill_statistics,
)
from api_models import (
    CategoryCount,
    DashboardSummaryResponse,
    HealthResponse,
    JobResponse,
    JobTracking,
    JobTrackingUpdate,
    SkillStatisticsResponse,
)
from database import get_jobs, init_db, migrate_db, update_job_tracking


@asynccontextmanager
async def lifespan(application: FastAPI):
    del application
    init_db()
    migrate_db()
    yield


app = FastAPI(
    title="Junior Job Agent API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "PATCH"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
async def health() -> dict:
    return {
        "status": "ok",
        "total_jobs": count_jobs(),
    }


@app.get("/jobs", response_model=list[JobResponse])
async def jobs(
    category: str | None = None,
    seniority: str | None = None,
    max_experience: Annotated[int | None, Query(ge=0)] = None,
    location: str | None = None,
    work_mode: str | None = None,
    source: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    search: Annotated[str | None, Query(max_length=150)] = None,
    collection: Literal["saved", "applications"] | None = None,
) -> list[dict]:
    return get_jobs(
        category=category,
        seniority=seniority,
        max_experience=max_experience,
        location=location,
        work_mode=work_mode,
        source=source,
        limit=limit,
        offset=offset,
        search=search,
        collection=collection,
    )


@app.patch("/jobs/{job_id}/tracking", response_model=JobTracking)
async def track_job(job_id: int, update: JobTrackingUpdate) -> dict:
    changes = update.model_dump(exclude_unset=True)
    if changes.get("is_saved") is None:
        changes.pop("is_saved", None)
    result = update_job_tracking(job_id, changes)
    if result is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return result


@app.get(
    "/analytics/categories",
    response_model=list[CategoryCount],
)
async def categories() -> list[dict]:
    return count_jobs_by_category()


@app.get(
    "/analytics/summary",
    response_model=DashboardSummaryResponse,
)
async def dashboard_summary() -> dict:
    return get_dashboard_summary()


@app.get(
    "/analytics/skills",
    response_model=SkillStatisticsResponse,
)
async def skill_statistics(
    category: str | None = None,
    seniority: str | None = None,
    min_experience: Annotated[int | None, Query(ge=0)] = None,
    max_experience: Annotated[int | None, Query(ge=0)] = None,
    location: str | None = None,
    work_mode: str | None = None,
    source: str | None = None,
) -> dict:
    return get_skill_statistics(
        category=category,
        seniority=seniority,
        min_experience=min_experience,
        max_experience=max_experience,
        location=location,
        work_mode=work_mode,
        source=source,
    )


dashboard_dist = Path(__file__).resolve().parent / "dashboard" / "dist"
if (dashboard_dist / "index.html").is_file():
    app.mount("/", StaticFiles(directory=dashboard_dist, html=True), name="dashboard")
