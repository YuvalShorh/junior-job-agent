import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from models import JobPosting
from pipeline import process_message


class PipelineCacheTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_directory = tempfile.TemporaryDirectory(
            dir=Path(__file__).parent
        )
        self.db_path = Path(self.temp_directory.name) / "jobs.db"
        self.db_path_patch = patch(
            "database.DB_PATH",
            self.db_path,
        )
        self.db_path_patch.start()
        database.init_db()
        database.migrate_db()

    def tearDown(self) -> None:
        self.db_path_patch.stop()
        self.temp_directory.cleanup()

    def test_does_not_analyze_non_job_content_twice(self) -> None:
        not_a_job = JobPosting(is_job=False)

        with patch(
            "pipeline.analyze_job",
            return_value=not_a_job,
        ) as analyze_job:
            process_message("General announcement", "telegram:1")
            process_message("General announcement", "telegram:1")

        analyze_job.assert_called_once()

    def test_saves_job_url(self) -> None:
        job = JobPosting(
            is_job=True,
            job_title="Backend Developer",
            category="Backend",
            seniority="Junior",
            required_skills=["Python"],
        )

        with patch("pipeline.analyze_job", return_value=job):
            process_message(
                "Junior backend role",
                "telegram:1",
                "https://example.com/jobs/1",
            )

        conn = sqlite3.connect(self.db_path)

        try:
            saved_url = conn.execute(
                "SELECT job_url FROM jobs"
            ).fetchone()[0]
        finally:
            conn.close()

        self.assertEqual(
            saved_url,
            "https://example.com/jobs/1",
        )

    def test_stores_new_categories_and_reuses_names(self) -> None:
        postings = [
            JobPosting(is_job=True, category="Platform Reliability"),
            JobPosting(is_job=True, category=" platform-reliability "),
            JobPosting(is_job=True, category="Malware Analysis"),
        ]
        with patch("pipeline.analyze_job", side_effect=postings):
            for index, posting in enumerate(postings):
                process_message(f"Distinct example job {index}: {posting.category}")

        self.assertEqual(database.get_job_categories(), ["Malware Research", "Platform Reliability"])
        self.assertEqual(len(database.get_jobs(category="Platform Reliability")), 2)

    def test_does_not_analyze_same_job_url_twice(self) -> None:
        job = JobPosting(
            is_job=True,
            job_title="Backend Developer",
        )

        with patch(
            "pipeline.analyze_job",
            return_value=job,
        ) as analyze_job:
            process_message(
                "First page version",
                "telegram:1",
                "https://example.com/jobs/1",
            )
            process_message(
                "Updated page version",
                "telegram:1",
                "https://example.com/jobs/1",
            )

        analyze_job.assert_called_once()


if __name__ == "__main__":
    unittest.main()
