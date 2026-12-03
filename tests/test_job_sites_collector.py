import os
import unittest
from unittest.mock import patch

from collectors.job_sites import (
    collect_job_site,
    configured_seeds,
    is_job_listing_link,
    is_junior_job,
    is_relevant_listing_title,
    seed_pages,
)
from models import JobPosting


class JobSitesCollectorTests(unittest.TestCase):
    def test_alljobs_job_link_is_recognized(self) -> None:
        seed = (
            "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
            "freetxt=junior"
        )

        self.assertTrue(is_job_listing_link(
            seed,
            "https://www.alljobs.co.il/Search/UploadSingle.aspx?JobID=8911154",
        ))
        self.assertFalse(is_job_listing_link(
            seed,
            "https://www.alljobs.co.il/SearchResultsGuest.aspx?page=2",
        ))
        self.assertFalse(is_job_listing_link(
            seed,
            "https://example.com/Search/UploadSingle.aspx?JobID=8911154",
        ))

    def test_configured_alljobs_preset_expands_to_seeds(self) -> None:
        with patch.dict(
            os.environ,
            {
                "JOB_SITE_PRESETS": "alljobs",
                "JOB_SITE_SEEDS": "",
            },
            clear=False,
        ):
            seeds = configured_seeds()

        self.assertEqual(len(seeds), 7)
        self.assertTrue(all(
            seed.startswith("https://www.alljobs.co.il/")
            for seed in seeds
        ))

    def test_alljobs_title_filter_keeps_technical_roles(self) -> None:
        seed = "https://www.alljobs.co.il/SearchResultsGuest.aspx"

        self.assertTrue(is_relevant_listing_title(
            seed,
            "Junior Software Developer",
        ))
        self.assertTrue(is_relevant_listing_title(
            seed,
            "Junior BI Analyst",
        ))
        self.assertFalse(is_relevant_listing_title(
            seed,
            "Junior Technical Recruiter",
        ))
        self.assertFalse(is_relevant_listing_title(
            seed,
            "Junior Salesperson",
        ))
        self.assertFalse(is_relevant_listing_title(
            seed,
            "Senior Software Developer",
        ))

    def test_drushim_filter_requires_tech_and_junior(self) -> None:
        seed = "https://www.drushim.co.il/jobs/search/junior/"

        self.assertTrue(is_relevant_listing_title(
            seed,
            "Full Stack Developer Junior, 1-2 שנים",
        ))
        self.assertFalse(is_relevant_listing_title(
            seed,
            "Senior Software Developer, 5-6 שנים",
        ))
        self.assertFalse(is_relevant_listing_title(
            seed,
            "Junior Salesperson, 1-2 שנים",
        ))

    def test_drushim_job_link_is_recognized(self) -> None:
        seed = "https://www.drushim.co.il/jobs/search/junior/"

        self.assertTrue(is_job_listing_link(
            seed,
            "https://www.drushim.co.il/job/39024331/9550c7fd/",
        ))
        self.assertFalse(is_job_listing_link(
            seed,
            "https://www.drushim.co.il/jobs/search/junior/",
        ))

    def test_alljobs_seed_expands_to_requested_pages(self) -> None:
        seed = (
            "https://www.alljobs.co.il/SearchResultsGuest.aspx?"
            "freetxt=junior&page=1&region="
        )

        pages = seed_pages(seed, 3)

        self.assertEqual(len(pages), 3)
        self.assertIn("page=1", pages[0])
        self.assertIn("page=2", pages[1])
        self.assertIn("page=3", pages[2])

    def test_drushim_seed_is_not_fake_paginated(self) -> None:
        seed = "https://www.drushim.co.il/jobs/search/junior/"
        self.assertEqual(seed_pages(seed, 3), [seed])

    @patch("collectors.job_sites.ingest_job_url", return_value=101)
    @patch(
        "collectors.job_sites.processed_job_url_exists",
        return_value=False,
    )
    @patch(
        "collectors.job_sites.job_url_exists",
        side_effect=lambda url: url.endswith("/known"),
    )
    @patch(
        "collectors.job_sites.discover_job_links",
        return_value=[
            "https://example.com/jobs/known",
            "https://example.com/jobs/new",
        ],
    )
    def test_known_links_do_not_consume_new_link_limit(
        self,
        _discover,
        _exists,
        _processed_url_exists,
        ingest,
    ) -> None:
        result = collect_job_site(
            "https://example.com/jobs",
            max_links=1,
            delay_seconds=0,
        )

        self.assertEqual(result.attempted, 1)
        self.assertEqual(result.saved, 1)
        self.assertEqual(result.duplicate_or_not_job, 1)
        ingest.assert_called_once_with(
            "https://example.com/jobs/new",
            "job-site:example.com:https://example.com/jobs/new",
            job_filter=is_junior_job,
        )

    def test_final_job_filter_accepts_up_to_two_years(self) -> None:
        self.assertTrue(is_junior_job(JobPosting(
            is_job=True,
            seniority="Junior",
            experience_min=0,
        )))
        self.assertTrue(is_junior_job(JobPosting(
            is_job=True,
            seniority="Mid",
            experience_min=2,
        )))
        self.assertFalse(is_junior_job(JobPosting(
            is_job=True,
            seniority="Mid",
            experience_min=3,
        )))
        self.assertFalse(is_junior_job(JobPosting(
            is_job=True,
            seniority="Lead",
            experience_min=1,
        )))


if __name__ == "__main__":
    unittest.main()
