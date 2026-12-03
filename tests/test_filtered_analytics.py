import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from analytics import get_skill_statistics


class FilteredAnalyticsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_directory = tempfile.TemporaryDirectory(
            dir=Path(__file__).parent
        )
        self.db_path = Path(self.temp_directory.name) / "test_jobs.db"
        self._create_database()

    def tearDown(self) -> None:
        self.temp_directory.cleanup()

    def _create_database(self) -> None:
        conn = sqlite3.connect(self.db_path)

        try:
            conn.executescript("""
                CREATE TABLE jobs (
                    id INTEGER PRIMARY KEY,
                    category TEXT,
                    seniority TEXT,
                    experience_min INTEGER,
                    experience_max INTEGER,
                    location TEXT,
                    work_mode TEXT
                );

                CREATE TABLE skills (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE
                );

                CREATE TABLE job_skills (
                    job_id INTEGER NOT NULL,
                    skill_id INTEGER NOT NULL,
                    requirement_type TEXT NOT NULL,
                    PRIMARY KEY (job_id, skill_id)
                );

                INSERT INTO jobs VALUES
                    (1, 'Backend', 'Junior', 0, 2,
                     'Tel Aviv', 'Hybrid'),
                    (2, 'Backend', 'Junior', 3, 5,
                     'Haifa', 'On-site'),
                    (3, 'Frontend', 'Junior', 0, 2,
                     'Tel Aviv', 'Hybrid');

                INSERT INTO skills VALUES
                    (1, 'Python'),
                    (2, 'SQL'),
                    (3, 'React');

                INSERT INTO job_skills VALUES
                    (1, 1, 'Required'),
                    (1, 2, 'Preferred'),
                    (2, 1, 'Required'),
                    (3, 3, 'Required');
            """)
            conn.commit()

        finally:
            conn.close()

    def test_filters_jobs_before_calculating_percentages(self) -> None:
        with patch("analytics.DB_PATH", self.db_path):
            result = get_skill_statistics(
                category="Backend",
                seniority="Junior",
                max_experience=2
            )

        self.assertEqual(result["total_jobs"], 1)
        self.assertEqual(
            result["skills"],
            [
                {
                    "skill": "Python",
                    "required_count": 1,
                    "preferred_count": 0,
                    "total_count": 1,
                    "required_percentage": 100.0,
                    "preferred_percentage": 0.0,
                    "total_percentage": 100.0
                },
                {
                    "skill": "SQL",
                    "required_count": 0,
                    "preferred_count": 1,
                    "total_count": 1,
                    "required_percentage": 0.0,
                    "preferred_percentage": 100.0,
                    "total_percentage": 100.0
                }
            ]
        )

    def test_returns_empty_skills_when_no_jobs_match(self) -> None:
        with patch("analytics.DB_PATH", self.db_path):
            result = get_skill_statistics(category="Data Science")

        self.assertEqual(result, {
            "total_jobs": 0,
            "skills": []
        })

    def test_rejects_invalid_experience_range(self) -> None:
        with self.assertRaises(ValueError):
            get_skill_statistics(
                min_experience=3,
                max_experience=2
            )


if __name__ == "__main__":
    unittest.main()
