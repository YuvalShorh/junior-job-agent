import os
import sqlite3
from pathlib import Path
from models import JobPosting, category_key

DB_PATH = Path(os.environ.get("JOB_AGENT_DB_PATH") or Path(__file__).with_name("jobs.db"))


def get_job_categories() -> list[str]:
    if not DB_PATH.is_file():
        return []
    conn = sqlite3.connect(DB_PATH)
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='jobs'").fetchone() is None:
            return []
        return [row[0] for row in conn.execute("SELECT DISTINCT category FROM jobs WHERE category IS NOT NULL ORDER BY category")]
    finally:
        conn.close()


def init_db() -> None:

    conn = sqlite3.connect(DB_PATH)

    try:
        conn.execute("PRAGMA foreign_keys = ON")

        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY,
                job_title TEXT,
                company TEXT,
                category TEXT,
                seniority TEXT,
                experience_min INTEGER,
                experience_max INTEGER,
                location TEXT,
                work_mode TEXT,
                seniority_conflict INTEGER NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS skills (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS job_skills (
                job_id INTEGER NOT NULL,
                skill_id INTEGER NOT NULL,
                requirement_type TEXT NOT NULL
                    CHECK (
                        requirement_type IN (
                            'Required', 'Preferred'
                        )
                    ),
                PRIMARY KEY (job_id, skill_id),
                FOREIGN KEY (job_id) REFERENCES jobs(id),
                FOREIGN KEY (skill_id) REFERENCES skills(id)
            )
        """)

        conn.commit()

    finally:
        conn.close()

def migrate_db() -> None:

    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()

        cursor.execute("PRAGMA table_info(jobs)")

        existing_columns = {
            row[1] for row in cursor.fetchall()
        }

        if "raw_text" not in existing_columns:
            cursor.execute("""
                ALTER TABLE jobs
                ADD COLUMN raw_text TEXT
            """)

        if "content_hash" not in existing_columns:
            cursor.execute("""
                ALTER TABLE jobs
                ADD COLUMN content_hash TEXT
            """)

        if "source" not in existing_columns:
            cursor.execute("""
                ALTER TABLE jobs
                ADD COLUMN source TEXT
            """)

        if "job_url" not in existing_columns:
            cursor.execute("""
                ALTER TABLE jobs
                ADD COLUMN job_url TEXT
            """)

        tracking_columns = {
            "is_saved": "INTEGER NOT NULL DEFAULT 0",
            "application_status": "TEXT",
            "applied_at": "TEXT",
        }
        for column, definition in tracking_columns.items():
            if column not in existing_columns:
                cursor.execute(f"ALTER TABLE jobs ADD COLUMN {column} {definition}")

        cursor.execute("""
            SELECT id, source
            FROM jobs
            WHERE job_url IS NULL
              AND source LIKE 'telegram:%:http%'
        """)

        for job_id, source in cursor.fetchall():
            job_url = source.split(":", 2)[2]
            cursor.execute("""
                UPDATE jobs
                SET job_url = ?
                WHERE id = ?
            """, (job_url, job_id))

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_jobs_content_hash
            ON jobs(content_hash)
        """)

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_jobs_job_url
            ON jobs(job_url)
            WHERE job_url IS NOT NULL
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS processed_content (
                content_hash TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                result TEXT NOT NULL
                    CHECK (result IN ('Saved', 'NotJob')),
                processed_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS processed_urls (
                url TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                result TEXT NOT NULL
                    CHECK (result IN ('Saved', 'NotJob')),
                processed_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def processed_job_url_exists(url: str) -> bool:
    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1
            FROM processed_urls
            WHERE url = ?
            LIMIT 1
        """, (url,))
        return cursor.fetchone() is not None

    finally:
        conn.close()


def mark_job_url_processed(
    url: str,
    source: str,
    result: str,
) -> None:
    conn = sqlite3.connect(DB_PATH)

    try:
        conn.execute("""
            INSERT OR REPLACE INTO processed_urls (
                url,
                source,
                result
            )
            VALUES (?, ?, ?)
        """, (url, source, result))
        conn.commit()

    finally:
        conn.close()

def job_exists(content_hash: str) -> bool:

    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 1
            FROM jobs
            WHERE content_hash = ?
            LIMIT 1
        """, (content_hash,))

        result = cursor.fetchone()

        return result is not None

    finally:
        conn.close()


def job_url_exists(job_url: str) -> bool:

    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 1
            FROM jobs
            WHERE job_url = ?
            LIMIT 1
        """, (job_url,))

        return cursor.fetchone() is not None

    finally:
        conn.close()


def content_was_processed(content_hash: str) -> bool:

    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 1
            FROM processed_content
            WHERE content_hash = ?
            LIMIT 1
        """, (content_hash,))

        return cursor.fetchone() is not None

    finally:
        conn.close()


def mark_content_processed(
    content_hash: str,
    source: str,
    result: str
) -> None:

    conn = sqlite3.connect(DB_PATH)

    try:
        conn.execute("""
            INSERT INTO processed_content (
                content_hash,
                source,
                result
            )
            VALUES (?, ?, ?)
            ON CONFLICT(content_hash) DO NOTHING
        """, (content_hash, source, result))

        conn.commit()

    finally:
        conn.close()


def get_jobs(
    category: str | None = None,
    seniority: str | None = None,
    max_experience: int | None = None,
    location: str | None = None,
    work_mode: str | None = None,
    source: str | None = None,
    limit: int = 50,
    offset: int = 0,
    search: str | None = None,
    collection: str | None = None,
) -> list[dict]:

    conditions = []
    parameters = []

    if category is not None:
        conditions.append("category = ?")
        parameters.append(category)

    if seniority is not None:
        conditions.append("seniority = ?")
        parameters.append(seniority)

    if max_experience is not None:
        conditions.append("""
            (
                experience_min IS NULL
                OR experience_min <= ?
            )
        """)
        parameters.append(max_experience)

    if location is not None:
        conditions.append("location = ?")
        parameters.append(location)

    if work_mode is not None:
        conditions.append("work_mode = ?")
        parameters.append(work_mode)

    if source is not None:
        conditions.append("source LIKE ?")
        parameters.append(f"{source}:%")

    if collection == "saved":
        conditions.append("is_saved = 1")
    elif collection == "applications":
        conditions.append("application_status IS NOT NULL")

    if search and search.strip():
        conditions.append("""
            (instr(lower(coalesce(job_title, '')), ?) > 0
                OR instr(lower(coalesce(company, '')), ?) > 0
                OR instr(lower(coalesce(location, '')), ?) > 0
                OR EXISTS (
                    SELECT 1 FROM job_skills js JOIN skills s ON s.id = js.skill_id
                    WHERE js.job_id = jobs.id AND instr(lower(s.name), ?) > 0
                ))
        """)
        parameters.extend([search.strip().lower()] * 4)

    where_clause = ""

    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT
                id,
                job_title,
                company,
                category,
                seniority,
                experience_min,
                experience_max,
                location,
                work_mode,
                seniority_conflict,
                source,
                job_url,
                created_at,
                is_saved,
                application_status,
                applied_at
            FROM jobs
            {where_clause}
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?
        """, [*parameters, limit, offset])

        jobs = [dict(row) for row in cursor.fetchall()]

        if not jobs:
            return []

        job_ids = [job["id"] for job in jobs]
        placeholders = ",".join("?" for _ in job_ids)

        cursor.execute(f"""
            SELECT
                js.job_id,
                s.name,
                js.requirement_type
            FROM job_skills AS js
            JOIN skills AS s
                ON s.id = js.skill_id
            WHERE js.job_id IN ({placeholders})
            ORDER BY s.name ASC
        """, job_ids)

        skills_by_job = {
            job_id: {
                "Required": [],
                "Preferred": []
            }
            for job_id in job_ids
        }

        for row in cursor.fetchall():
            skills_by_job[row["job_id"]][
                row["requirement_type"]
            ].append(row["name"])

        for job in jobs:
            job_skills = skills_by_job[job["id"]]
            job["required_skills"] = job_skills["Required"]
            job["preferred_skills"] = job_skills["Preferred"]
            job["seniority_conflict"] = bool(
                job["seniority_conflict"]
            )

        return jobs

    finally:
        conn.close()


def update_job_tracking(job_id: int, changes: dict) -> dict | None:
    updates = []
    values = []
    if "is_saved" in changes:
        updates.append("is_saved = ?")
        values.append(int(changes["is_saved"]))
    if "application_status" in changes:
        status = changes["application_status"]
        updates.append("application_status = ?")
        values.append(status)
        if status in {"applied", "interview"}:
            updates.append("applied_at = coalesce(applied_at, CURRENT_TIMESTAMP)")
        else:
            updates.append("applied_at = NULL")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            if updates:
                conn.execute(f"UPDATE jobs SET {', '.join(updates)} WHERE id = ?", [*values, job_id])
            row = conn.execute("""
                SELECT is_saved, application_status, applied_at FROM jobs WHERE id = ?
            """, (job_id,)).fetchone()
            return dict(row) if row else None
    finally:
        conn.close()

def get_or_create_skill(
    cursor: sqlite3.Cursor,
    skill_name: str
) -> int:

    cursor.execute("""
        INSERT INTO skills (name)
        VALUES (?)
        ON CONFLICT(name) DO NOTHING
    """, (skill_name,))

    cursor.execute("""
        SELECT id FROM skills
        WHERE name = ?
    """, (skill_name,))

    result = cursor.fetchone()

    if result is None:
        raise ValueError("Skill not found")

    return result[0]

def link_skill_to_job(
    cursor: sqlite3.Cursor,
    job_id: int,
    skill_name: str,
    requirement_type: str
) -> None:

    skill_id = get_or_create_skill(cursor, skill_name)

    cursor.execute("""
        INSERT INTO job_skills (
            job_id,
            skill_id,
            requirement_type
        )
        VALUES (?, ?, ?)
        ON CONFLICT(job_id, skill_id) DO NOTHING
    """, (job_id, skill_id, requirement_type))

def save_job(
    job: JobPosting,
    raw_text: str,
    content_hash: str,
    source: str = "manual",
    job_url: str | None = None
) -> int:

    if not job.is_job:
        raise ValueError(
            "The message is not a job posting"
        )

    conn = sqlite3.connect(DB_PATH)

    try:
        conn.execute("PRAGMA foreign_keys = ON")

        cursor = conn.cursor()

        category = job.category
        if category:
            # Serialize lookup and insert so simultaneous collectors reuse the same label.
            cursor.execute("BEGIN IMMEDIATE")
            key = category_key(category)
            categories = cursor.execute("SELECT DISTINCT category FROM jobs WHERE category IS NOT NULL ORDER BY category")
            category = next((row[0] for row in categories if category_key(row[0]) == key), category)

        cursor.execute("""
            INSERT INTO jobs (
                job_title,
                company,
                category,
                seniority,
                experience_min,
                experience_max,
                location,
                work_mode,
                seniority_conflict,
                raw_text,
                content_hash,
                source,
                job_url
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job.job_title,
            job.company,
            category,
            job.seniority,
            job.experience_min,
            job.experience_max,
            job.location,
            job.work_mode,
            job.seniority_conflict,
            raw_text,
            content_hash,
            source,
            job_url
        ))

        job_id = cursor.lastrowid

        if job_id is None:
            raise ValueError("Job ID was not created")

        for skill in job.required_skills:
            link_skill_to_job(
                cursor, job_id, skill, "Required"
            )

        for skill in job.preferred_skills:
            link_skill_to_job(
                cursor, job_id, skill, "Preferred"
            )

        conn.commit()

        return job_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
