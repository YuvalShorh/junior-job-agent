import argparse
import logging
import os
import re
import time
from urllib.parse import (
    parse_qs,
    parse_qsl,
    urlencode,
    urljoin,
    urlparse,
    urlunparse,
)

import httpx
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from database import (
    init_db,
    job_url_exists,
    migrate_db,
    processed_job_url_exists,
)
from job_page_reader import canonicalize_url, validate_public_url
from models import JobPosting
from collectors.ingestion import IngestionResult, ingest_job_url


logger = logging.getLogger(__name__)

PUBLIC_PAGE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "he-IL,he;q=0.9,en;q=0.8",
}
JOB_PATH_HINTS = (
    "/career",
    "/careers",
    "/job",
    "/jobs",
    "/position",
    "/positions",
    "/vacancy",
    "/vacancies",
)
BLOCKED_AUTOMATION_HOSTS = {
    "linkedin.com",
    "www.linkedin.com",
}
SITE_PRESETS = {
    "alljobs": (
        "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
        "city=&freetxt=junior+software&page=1&position=&region=&type=",
        "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
        "city=&freetxt=junior+developer&page=1&position=&region=&type=",
        "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
        "city=&freetxt=junior+QA&page=1&position=&region=&type=",
        "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
        "city=&freetxt=junior+DevOps&page=1&position=&region=&type=",
        "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
        "city=&freetxt=junior+data&page=1&position=&region=&type=",
        "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
        "city=&freetxt=junior+cyber&page=1&position=&region=&type=",
        "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
        "city=&freetxt=junior+IT&page=1&position=&region=&type=",
    ),
    "drushim": (
        "https://www.drushim.co.il/jobs/search/junior%20software/",
        "https://www.drushim.co.il/jobs/search/junior%20QA/",
        "https://www.drushim.co.il/jobs/search/junior%20DevOps/",
        "https://www.drushim.co.il/jobs/search/junior%20data/",
        "https://www.drushim.co.il/jobs/search/junior%20cyber/",
        "https://www.drushim.co.il/jobs/search/junior%20IT/",
    ),
}
TECH_TITLE_TERMS = (
    "developer",
    "software",
    "backend",
    "front end",
    "frontend",
    "full stack",
    "fullstack",
    "devops",
    "qa",
    "automation",
    "data",
    "bi ",
    "cyber",
    "security",
    "soc ",
    "noc ",
    "dba",
    "embedded",
    "firmware",
    "mobile",
    "cloud",
    "system administrator",
    "technical support",
    "מפתח",
    "מתכנת",
    "תוכנה",
    "פיתוח",
    "בדיקות",
    "אוטומציה",
    "נתונים",
    "סייבר",
    "אבטחת מידע",
    "מערכות מידע",
    "תמיכה טכנית",
)
JUNIOR_TERMS = (
    "junior",
    "entry level",
    "entry-level",
    "graduate",
    "ג'וניור",
    "ג׳וניור",
    "ללא ניסיון",
    "משרה התחלתית",
    "1-2 שנים",
    "0-2 שנים",
)


def is_junior_job(job: JobPosting) -> bool:
    if job.experience_min is not None and job.experience_min > 2:
        return False

    if job.seniority in {"Senior", "Lead"}:
        return False

    if job.seniority == "Mid":
        return (
            job.experience_min is not None
            and job.experience_min <= 2
        ) or (
            job.experience_max is not None
            and job.experience_max <= 2
        )

    return True


def configured_presets() -> list[str]:
    load_dotenv()
    return [
        preset.strip().casefold()
        for preset in os.getenv("JOB_SITE_PRESETS", "").split(",")
        if preset.strip()
    ]


def configured_seeds() -> list[str]:
    load_dotenv()
    seeds = [
        seed.strip()
        for seed in os.getenv("JOB_SITE_SEEDS", "").split(",")
        if seed.strip()
    ]

    for preset in configured_presets():
        try:
            seeds.extend(SITE_PRESETS[preset])
        except KeyError as error:
            supported = ", ".join(sorted(SITE_PRESETS))
            raise ValueError(
                f"Unknown job-site preset {preset!r}. "
                f"Supported presets: {supported}"
            ) from error

    return list(dict.fromkeys(seeds))


def seed_pages(seed_url: str, pages: int) -> list[str]:
    if pages < 1:
        raise ValueError("pages must be at least 1")

    parsed = urlparse(seed_url)
    hostname = (parsed.hostname or "").removeprefix("www.")

    if hostname != "alljobs.co.il":
        return [seed_url]

    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    result = []

    for page in range(1, pages + 1):
        page_query = dict(query)
        page_query["page"] = str(page)
        result.append(urlunparse(parsed._replace(
            query=urlencode(page_query),
        )))

    return result


def is_job_listing_link(seed_url: str, link: str) -> bool:
    parsed_seed = urlparse(seed_url)
    parsed_link = urlparse(link)

    if parsed_link.hostname != parsed_seed.hostname:
        return False

    hostname = (parsed_link.hostname or "").removeprefix("www.")
    path = parsed_link.path.casefold()

    if hostname == "alljobs.co.il":
        job_ids = parse_qs(parsed_link.query).get("JobID", [])
        return (
            path == "/search/uploadsingle.aspx"
            and len(job_ids) == 1
            and job_ids[0].isdigit()
        )

    if hostname == "drushim.co.il":
        return re.fullmatch(
            r"/job/\d+/[a-z0-9]+/",
            path,
        ) is not None

    return any(hint in path for hint in JOB_PATH_HINTS)


def is_relevant_listing_title(
    seed_url: str,
    title: str,
) -> bool:
    hostname = (urlparse(seed_url).hostname or "").removeprefix("www.")

    if hostname not in {"alljobs.co.il", "drushim.co.il"}:
        return True

    normalized_title = " ".join(title.casefold().split())
    has_technical_term = any(
        term in normalized_title
        for term in TECH_TITLE_TERMS
    )

    return has_technical_term and any(
        term in normalized_title
        for term in JUNIOR_TERMS
    )


def discover_job_links(seed_url: str) -> list[str]:
    canonical_seed = canonicalize_url(seed_url)
    validate_public_url(canonical_seed)
    parsed_seed = urlparse(canonical_seed)
    hostname = (parsed_seed.hostname or "").lower()

    if hostname in BLOCKED_AUTOMATION_HOSTS:
        raise ValueError(
            "LinkedIn browser scraping is intentionally disabled. "
            "Use LinkedIn job alert emails instead."
        )

    response = httpx.get(
        canonical_seed,
        headers=PUBLIC_PAGE_HEADERS,
        timeout=20,
        follow_redirects=True,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    links = []
    seen_links = set()

    for anchor in soup.find_all("a", href=True):
        link = canonicalize_url(
            urljoin(str(response.url), anchor["href"])
        )
        listing_text = anchor.get_text(" ", strip=True)

        if hostname.removeprefix("www.") == "drushim.co.il":
            card = anchor.find_parent("article")
            if card is not None:
                listing_text = card.get_text(" ", strip=True)

        if (
            link not in seen_links
            and is_job_listing_link(canonical_seed, link)
            and is_relevant_listing_title(
                canonical_seed,
                listing_text,
            )
        ):
            seen_links.add(link)
            links.append(link)

    return links


def collect_job_site(
    seed_url: str,
    max_links: int = 25,
    delay_seconds: float = 1.0,
) -> IngestionResult:
    result = IngestionResult()
    discovered_links = discover_job_links(seed_url)
    links = []

    for link in discovered_links:
        if job_url_exists(link) or processed_job_url_exists(link):
            result.duplicate_or_not_job += 1
        elif len(links) < max_links:
            links.append(link)

    new_link_index = 0
    for link in links:
        try:
            if new_link_index and delay_seconds:
                time.sleep(delay_seconds)
            new_link_index += 1
            result.attempted += 1

            job_id = ingest_job_url(
                link,
                f"job-site:{urlparse(seed_url).hostname}:{link}",
                job_filter=is_junior_job,
            )
        except Exception:
            logger.exception("Failed to ingest %s", link)
            result.failed += 1
            continue

        if job_id is None:
            result.duplicate_or_not_job += 1
        else:
            result.saved += 1

    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Collect jobs from public job listing pages.",
    )
    parser.add_argument("--seed", action="append", default=[])
    parser.add_argument(
        "--preset",
        action="append",
        choices=sorted(SITE_PRESETS),
        default=[],
    )
    parser.add_argument("--max-links", type=int, default=25)
    parser.add_argument("--max-total-new", type=int, default=40)
    parser.add_argument(
        "--pages",
        type=int,
        default=int(os.getenv("JOB_SITE_PAGES", "1")),
    )
    parser.add_argument("--delay-seconds", type=float, default=1.0)
    args = parser.parse_args()
    seeds = list(args.seed)

    for preset in args.preset:
        seeds.extend(SITE_PRESETS[preset])

    if not seeds:
        seeds = configured_seeds()

    seeds = list(dict.fromkeys(seeds))
    seeds = [
        page_seed
        for seed in seeds
        for page_seed in seed_pages(seed, args.pages)
    ]

    if not seeds:
        raise SystemExit(
            "Provide --seed or configure JOB_SITE_SEEDS in .env"
        )

    init_db()
    migrate_db()
    total = IngestionResult()

    for seed in seeds:
        remaining = args.max_total_new - total.attempted
        if remaining <= 0:
            break

        result = collect_job_site(
            seed,
            min(args.max_links, remaining),
            args.delay_seconds,
        )
        total.saved += result.saved
        total.duplicate_or_not_job += result.duplicate_or_not_job
        total.failed += result.failed
        total.attempted += result.attempted

    print(
        "Job-site collection completed: "
        f"saved={total.saved}, "
        f"duplicate_or_not_job={total.duplicate_or_not_job}, "
        f"failed={total.failed}, "
        f"attempted={total.attempted}"
    )


if __name__ == "__main__":
    main()
