import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import analytics
import database
from api import app
from api_models import (
    HealthResponse,
    JobResponse,
    SkillStatisticsResponse,
)
from deduplication import generate_hash
from models import JobPosting


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_directory = tempfile.TemporaryDirectory(
            dir=Path(__file__).parent
        )
        self.db_path = Path(self.temp_directory.name) / "jobs.db"
        self.database_patch = patch(
            "database.DB_PATH",
            self.db_path,
        )
        self.analytics_patch = patch(
            "analytics.DB_PATH",
            self.db_path,
        )
        self.database_patch.start()
        self.analytics_patch.start()

        database.init_db()
        database.migrate_db()

        backend_job = JobPosting(
            is_job=True,
            job_title="Backend Developer",
            company="Example",
            category="Backend",
            seniority="Junior",
            required_skills=["Python", "SQL"],
            preferred_skills=["Docker"],
            experience_min=1,
            experience_max=2,
            location="Tel Aviv",
            work_mode="Hybrid",
        )
        raw_text = "Junior Backend Developer"

        database.save_job(
            backend_job,
            raw_text,
            generate_hash(raw_text),
            "test",
            "https://example.com/jobs/1",
        )

    def tearDown(self) -> None:
        self.analytics_patch.stop()
        self.database_patch.stop()
        self.temp_directory.cleanup()

    def test_health_response_model_accepts_job_count(self) -> None:
        response = HealthResponse(
            status="ok",
            total_jobs=analytics.count_jobs(),
        )

        self.assertEqual(response.model_dump(), {
            "status": "ok",
            "total_jobs": 1,
        })

    def test_search_and_tracking_are_shared_through_the_api(self) -> None:
        with TestClient(app) as client:
            self.assertEqual(client.get("/jobs", params={"search": "missing"}).json(), [])
            job, = client.get("/jobs", params={"search": "python"}).json()
            job_id = job["id"]
            self.assertFalse(job["is_saved"])
            tracked = client.patch(f"/jobs/{job_id}/tracking", json={"is_saved": True, "application_status": "applied"})
            self.assertEqual(tracked.status_code, 200)
            self.assertIsNotNone(tracked.json()["applied_at"])
            for collection in ("saved", "applications"):
                self.assertEqual(client.get("/jobs", params={"collection": collection}).json()[0]["id"], job_id)
            interview = client.patch(f"/jobs/{job_id}/tracking", json={"application_status": "interview"}).json()
            self.assertTrue(interview["is_saved"])
            self.assertEqual(interview["applied_at"], tracked.json()["applied_at"])
            client.patch(f"/jobs/{job_id}/tracking", json={"application_status": None})
            self.assertEqual(client.get("/jobs", params={"collection": "applications"}).json(), [])

    def test_jobs_support_filters_and_include_skills(self) -> None:
        result = database.get_jobs(
            category="Backend",
            seniority="Junior",
            max_experience=2,
            location=None,
            work_mode=None,
            limit=50,
            offset=0,
        )

        validated_jobs = [
            JobResponse.model_validate(job)
            for job in result
        ]
        self.assertEqual(len(validated_jobs), 1)
        self.assertEqual(validated_jobs[0].required_skills, [
            "Python",
            "SQL",
        ])
        self.assertEqual(validated_jobs[0].preferred_skills, [
            "Docker",
        ])

    def test_skill_statistics_use_filtered_denominator(self) -> None:
        result = analytics.get_skill_statistics(
            category="Backend",
            seniority=None,
            min_experience=None,
            max_experience=None,
            location=None,
            work_mode=None,
        )

        response = SkillStatisticsResponse.model_validate(result)
        self.assertEqual(response.total_jobs, 1)
        self.assertEqual(
            response.skills[0].total_percentage,
            100.0,
        )

    def test_openapi_contains_public_routes(self) -> None:
        paths = app.openapi()["paths"]

        self.assertIn("/health", paths)
        self.assertIn("/jobs", paths)
        self.assertIn("/analytics/categories", paths)
        self.assertIn("/analytics/summary", paths)
        self.assertIn("/analytics/skills", paths)


if __name__ == "__main__":
    unittest.main()
