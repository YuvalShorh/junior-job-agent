import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import analytics
import database
from deduplication import generate_hash
from models import JobPosting


class AnalyticsTests(unittest.TestCase):
    def test_counts_categories_and_required_skills(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "jobs.db"
            with patch("database.DB_PATH", path), patch("analytics.DB_PATH", path):
                database.init_db()
                database.migrate_db()
                text = "Junior backend role"
                job = JobPosting(
                    is_job=True, category="Backend", seniority="Junior", required_skills=["Python"]
                )
                database.save_job(job, text, generate_hash(text))

                self.assertEqual(analytics.count_jobs(), 1)
                self.assertEqual(analytics.count_jobs_by_category(), [{"category": "Backend", "job_count": 1}])
                self.assertEqual(analytics.get_dashboard_summary()["entry_level_jobs"], 1)
                self.assertEqual(analytics.get_skill_statistics()["skills"][0]["required_count"], 1)
