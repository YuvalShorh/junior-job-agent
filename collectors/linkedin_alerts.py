import argparse
import json
import re
import sqlite3
import sys

from database import init_db, job_url_exists, migrate_db, save_job
from deduplication import generate_hash
from models import JobPosting


JOB_LINK = re.compile(
    r"View job:\s*https://(?:www\.)?linkedin\.com/(?:comm/)?jobs/view/([0-9]+)"
    r"(?:[/?#].*)?",
    re.IGNORECASE,
)
INVISIBLE = re.compile(r"[\u034f\u200b-\u200f\u2060\ufeff]")
TECH_ROLE = re.compile(
    r"\b(?:software|developer|programmer|backend|front[ -]?end|full[ -]?stack|"
    r"android|ios|firmware|embedded|qa|sdet|test automation|devops|sre|"
    r"cloud engineer|data (?:analyst|engineer|scien\w+)|bi (?:analyst|developer)|"
    r"machine learning|ai engineer|cyber\w*|malware (?:research\w*|analys\w*)|soc analyst|security (?:analyst|engineer)|"
    r"it support|help[ -]?desk|noc|system analyst|systems analyst|system administrator|"
    r"network engineer|hardware engineer|fpga|vlsi|verification engineer)\b|"
    r"(?:תוכנה|מתכנת|מפתח|סייבר|אבטחת מידע|בדיקות תוכנה|ניתוח מערכות)", re.I
)
EARLY_CAREER = re.compile(
    r"\b(?:junior|jr\.?|intern(?:ship)?|student|entry[ -]level|new grad(?:uate)?|"
    r"graduate)\b|(?:ג['׳]וניור|סטודנט|התמחות|ללא ניסיון|משרה התחלתית)", re.I
)
SENIOR_ROLE = re.compile(
    r"\b(?:senior|sr\.?|principal|staff|lead|manager|director|head|architect)\b|"
    r"(?:בכיר|ראש צוות|מנהל)", re.I
)
MALWARE_ROLE = re.compile(r"\bmalware (?:research\w*|analys\w*)\b", re.I)


def is_entry_level_tech(job: JobPosting) -> bool:
    title = job.job_title or ""
    return bool(TECH_ROLE.search(title) and EARLY_CAREER.search(title) and not SENIOR_ROLE.search(title))


def parse_alert(body: str) -> dict[str, JobPosting]:
    lines = [INVISIBLE.sub("", line).strip() for line in body.splitlines()]
    jobs = {}
    card = []
    in_results = False
    for line in filter(None, lines):
        if line.startswith("Your job alert for ") or line == "New jobs match your preferences.":
            in_results = True
            card.clear()
        elif line.startswith(("See all jobs on LinkedIn:", "Manage your job alerts:")):
            break
        elif in_results:
            match = JOB_LINK.fullmatch(line)
            if match and len(card) >= 3:
                url = f"https://www.linkedin.com/jobs/view/{match[1]}/"
                title, company, location = card[:3]
                jobs[url] = JobPosting(
                    is_job=True, job_title=title, company=company, location=location,
                    category="Malware Research" if MALWARE_ROLE.search(title) else None,
                )
            if match or re.fullmatch(r"-{3,}", line):
                card.clear()
            else:
                card.append(line)
    return jobs


def main() -> None:
    parser = argparse.ArgumentParser(description="Import a plain-text LinkedIn Job Alert from stdin.")
    parser.add_argument("--save", action="store_true", help="Write the parsed jobs to the local database.")
    parser.add_argument("--entry-level-tech", action="store_true", help="Keep clearly early-career tech roles.")
    args = parser.parse_args()
    jobs = parse_alert(sys.stdin.buffer.read().decode("utf-8-sig"))
    if not jobs:
        parser.error("No supported job cards found in the alert.")
    parsed = len(jobs)
    if args.entry_level_tech:
        jobs = {url: job for url, job in jobs.items() if is_entry_level_tech(job)}

    if not args.save:
        print(json.dumps([{"url": url, **job.model_dump()} for url, job in jobs.items()]))
        return

    init_db()
    migrate_db()
    saved = 0
    for url, job in jobs.items():
        if job_url_exists(url) or job_url_exists(url.rstrip("/")):
            continue
        summary = "\n".join((job.job_title, job.company, job.location, url))
        try:
            save_job(job, summary, generate_hash(summary), "linkedin-alert:email", url)
        except sqlite3.IntegrityError:
            if not job_url_exists(url):
                raise
        else:
            saved += 1
    print(f"LinkedIn alerts: parsed={parsed}, matched={len(jobs)}, saved={saved}, duplicates={len(jobs) - saved}")


if __name__ == "__main__":
    main()
