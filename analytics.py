import sqlite3

from database import DB_PATH


def get_dashboard_summary() -> dict:
    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                COUNT(*) AS total_jobs,
                SUM(
                    CASE
                        WHEN seniority IN ('Intern', 'Junior')
                        THEN 1
                        ELSE 0
                    END
                ) AS entry_level_jobs,
                COUNT(DISTINCT company) AS companies
            FROM jobs
        """)
        total_jobs, entry_level_jobs, companies = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*)
            FROM skills
        """)
        unique_skills = cursor.fetchone()[0]

        return {
            "total_jobs": total_jobs,
            "entry_level_jobs": entry_level_jobs or 0,
            "companies": companies,
            "unique_skills": unique_skills,
        }

    finally:
        conn.close()


def count_jobs() -> int:
    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*)
            FROM jobs
        """)
        result = cursor.fetchone()

        return result[0]

    finally:
        conn.close()


def count_jobs_by_category() -> list[dict]:
    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                category,
                COUNT(*) AS job_count
            FROM jobs
            GROUP BY category
            ORDER BY job_count DESC
        """)
        rows = cursor.fetchall()

        return [
            {
                "category": row[0],
                "job_count": row[1]
            }
            for row in rows
        ]

    finally:
        conn.close()


def get_top_skills(limit: int = 10) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                s.name,
                COUNT(*) AS job_count
            FROM job_skills AS js
            JOIN skills AS s
                ON s.id = js.skill_id
            GROUP BY s.id, s.name
            ORDER BY job_count DESC, s.name ASC
            LIMIT ?
        """, (limit,))
        rows = cursor.fetchall()

        return [
            {
                "skill": row[0],
                "job_count": row[1]
            }
            for row in rows
        ]

    finally:
        conn.close()


def get_skill_breakdown() -> list[dict]:
    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                s.name,
                SUM(
                    CASE
                        WHEN js.requirement_type = 'Required'
                        THEN 1
                        ELSE 0
                    END
                ) AS required_count,
                SUM(
                    CASE
                        WHEN js.requirement_type = 'Preferred'
                        THEN 1
                        ELSE 0
                    END
                ) AS preferred_count,
                COUNT(*) AS total_count
            FROM job_skills AS js
            JOIN skills AS s
                ON s.id = js.skill_id
            GROUP BY s.id, s.name
            ORDER BY total_count DESC, s.name ASC
        """)
        rows = cursor.fetchall()

        return [
            {
                "skill": row[0],
                "required_count": row[1],
                "preferred_count": row[2],
                "total_count": row[3]
            }
            for row in rows
        ]

    finally:
        conn.close()


def get_skill_percentages() -> list[dict]:
    total_jobs = count_jobs()

    if total_jobs == 0:
        return []

    skills = get_skill_breakdown()

    for skill in skills:
        skill["required_percentage"] = round(
            skill["required_count"] / total_jobs * 100,
            2
        )
        skill["preferred_percentage"] = round(
            skill["preferred_count"] / total_jobs * 100,
            2
        )
        skill["total_percentage"] = round(
            skill["total_count"] / total_jobs * 100,
            2
        )

    return skills


def get_skill_statistics(
    category: str | None = None,
    seniority: str | None = None,
    min_experience: int | None = None,
    max_experience: int | None = None,
    location: str | None = None,
    work_mode: str | None = None,
    source: str | None = None
) -> dict:
    if min_experience is not None and min_experience < 0:
        raise ValueError("min_experience cannot be negative")

    if max_experience is not None and max_experience < 0:
        raise ValueError("max_experience cannot be negative")

    if (
        min_experience is not None
        and max_experience is not None
        and min_experience > max_experience
    ):
        raise ValueError(
            "min_experience cannot be greater than max_experience"
        )

    conditions = []
    parameters = []

    if category is not None:
        conditions.append("category = ?")
        parameters.append(category)

    if seniority is not None:
        conditions.append("seniority = ?")
        parameters.append(seniority)

    if min_experience is not None:
        conditions.append("""
            (
                experience_max IS NULL
                OR experience_max >= ?
            )
        """)
        parameters.append(min_experience)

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

    where_clause = ""

    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()

        cursor.execute(f"""
            SELECT COUNT(*)
            FROM jobs
            {where_clause}
        """, parameters)

        total_jobs = cursor.fetchone()[0]

        if total_jobs == 0:
            return {
                "total_jobs": 0,
                "skills": []
            }

        cursor.execute(f"""
            WITH filtered_jobs AS (
                SELECT id
                FROM jobs
                {where_clause}
            )
            SELECT
                s.name,
                SUM(
                    CASE
                        WHEN js.requirement_type = 'Required'
                        THEN 1
                        ELSE 0
                    END
                ) AS required_count,
                SUM(
                    CASE
                        WHEN js.requirement_type = 'Preferred'
                        THEN 1
                        ELSE 0
                    END
                ) AS preferred_count,
                COUNT(*) AS total_count
            FROM filtered_jobs AS fj
            JOIN job_skills AS js
                ON js.job_id = fj.id
            JOIN skills AS s
                ON s.id = js.skill_id
            GROUP BY s.id, s.name
            ORDER BY total_count DESC, s.name ASC
        """, parameters)

        rows = cursor.fetchall()

        skills = []

        for row in rows:
            skills.append({
                "skill": row[0],
                "required_count": row[1],
                "preferred_count": row[2],
                "total_count": row[3],
                "required_percentage": round(
                    row[1] / total_jobs * 100,
                    2
                ),
                "preferred_percentage": round(
                    row[2] / total_jobs * 100,
                    2
                ),
                "total_percentage": round(
                    row[3] / total_jobs * 100,
                    2
                )
            })

        return {
            "total_jobs": total_jobs,
            "skills": skills
        }

    finally:
        conn.close()
