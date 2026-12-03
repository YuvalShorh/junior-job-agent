import argparse
from pathlib import Path

import database
from deduplication import generate_hash
from models import JobPosting


def main() -> None:
    parser = argparse.ArgumentParser(description="Populate a separate SQLite database with example jobs.")
    parser.add_argument("database", type=Path, help="Path to the SQLite demo database to create.")
    args = parser.parse_args()
    path = args.database.resolve()
    if path == database.DB_PATH.resolve():
        parser.error("Choose a separate path for the demo database.")

    database.DB_PATH = path
    database.init_db()
    database.migrate_db()

    examples = [
        JobPosting(
            is_job=True,
            job_title="Backend Developer",
            company="Example Labs",
            category="Backend",
            seniority="Junior",
            location="Tel Aviv",
            experience_min=1,
            required_skills=["Python", "SQL"],
        ),
        JobPosting(
            is_job=True,
            job_title="Frontend Developer",
            company="Example Studio",
            category="Frontend",
            seniority="Intern",
            location="Haifa",
            experience_min=0,
            required_skills=["React", "TypeScript"],
        ),
        JobPosting(
            is_job=True,
            job_title="Malware Researcher",
            company="Example Security",
            category="Malware Research",
            seniority="Junior",
            location="Herzliya",
            required_skills=["Python"],
        ),
    ]
    for job in examples:
        description = f"Demo listing for {job.job_title} at {job.company}."
        content_hash = generate_hash(description)
        if not database.job_exists(content_hash):
            database.save_job(job, description, content_hash, source="demo")
    print(f"Demo database ready at {path}")


if __name__ == "__main__":
    main()
