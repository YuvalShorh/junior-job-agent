from collections.abc import Callable

from analyzer import analyze_job
from deduplication import generate_hash
from database import (
    content_was_processed,
    job_exists,
    job_url_exists,
    mark_content_processed,
    save_job,
)
from models import JobPosting


def process_message(
    text: str,
    source: str = "manual",
    job_url: str | None = None,
    job_filter: Callable[[JobPosting], bool] | None = None,
) -> int | None:

    content_hash = generate_hash(text)

    if (
        job_exists(content_hash)
        or content_was_processed(content_hash)
        or (
            job_url is not None
            and job_url_exists(job_url)
        )
    ):

        print("Duplicate job detected")

        return None

    job = analyze_job(text)

    if not job.is_job:

        mark_content_processed(
            content_hash,
            source,
            "NotJob"
        )

        print("Message is not a job posting")

        return None

    if job_filter is not None and not job_filter(job):
        mark_content_processed(
            content_hash,
            source,
            "NotJob"
        )

        print("Job did not match source filter")

        return None

    job_id = save_job(
        job,
        text,
        content_hash,
        source,
        job_url
    )

    mark_content_processed(
        content_hash,
        source,
        "Saved"
    )

    print(f"Job saved successfully. ID: {job_id}")

    return job_id
