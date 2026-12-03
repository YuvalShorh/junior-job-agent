import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from database import (
    job_url_exists,
    mark_job_url_processed,
    processed_job_url_exists,
)
from job_page_reader import canonicalize_url, read_job_page
from models import JobPosting
from pipeline import process_message


logger = logging.getLogger(__name__)

URL_PATTERN = re.compile(r"https?://[^\s<>\]\[()]+")
NON_JOB_HOSTS = {
    "paypal.com",
    "paypal.me",
    "www.paypal.com",
    "www.paypal.me",
}


@dataclass
class IngestionResult:
    saved: int = 0
    duplicate_or_not_job: int = 0
    failed: int = 0
    attempted: int = 0


def extract_text_links(text: str) -> list[str]:
    return sorted({
        link.rstrip(".,;:!?\"'")
        for link in URL_PATTERN.findall(text)
    })


def is_candidate_job_link(url: str) -> bool:
    parsed_url = urlparse(url)
    hostname = (parsed_url.hostname or "").lower()
    path = parsed_url.path.lower()

    if hostname in NON_JOB_HOSTS:
        return False

    if hostname in {"t.me", "telegram.me"}:
        return not path.startswith("/boost/")

    return parsed_url.scheme in {"http", "https"}


def ingest_job_url(
    url: str,
    source: str,
    fallback_text: str | None = None,
    job_filter: Callable[[JobPosting], bool] | None = None,
) -> int | None:
    canonical_url = canonicalize_url(url)

    if (
        job_url_exists(canonical_url)
        or processed_job_url_exists(canonical_url)
    ):
        logger.info("Skipped known job URL: %s", canonical_url)
        return None

    try:
        page_text = read_job_page(canonical_url)
        job_id = process_message(
            page_text,
            source,
            canonical_url,
            job_filter,
        )
        mark_job_url_processed(
            canonical_url,
            source,
            "Saved" if job_id is not None else "NotJob",
        )
        return job_id
    except (httpx.HTTPStatusError, ValueError) as error:
        logger.warning(
            "Could not read job link %s: %s",
            canonical_url,
            error,
        )

        if fallback_text and fallback_text.strip():
            job_id = process_message(
                f"{fallback_text}\n\nJob link: {canonical_url}",
                source,
                canonical_url,
                job_filter,
            )
            mark_job_url_processed(
                canonical_url,
                source,
                "Saved" if job_id is not None else "NotJob",
            )
            return job_id

        return None


def ingest_text_with_links(
    text: str,
    source: str,
) -> IngestionResult:
    result = IngestionResult()
    links = [
        link
        for link in extract_text_links(text)
        if is_candidate_job_link(link)
    ]

    if not links:
        job_id = process_message(text, source)
        if job_id is None:
            result.duplicate_or_not_job += 1
        else:
            result.saved += 1
        return result

    for link in links:
        try:
            job_id = ingest_job_url(link, source, text)
        except Exception:
            logger.exception("Unexpected failure for %s", link)
            result.failed += 1
            continue

        if job_id is None:
            result.duplicate_or_not_job += 1
        else:
            result.saved += 1

    return result
