import unittest

from collectors.ingestion import extract_text_links, is_candidate_job_link


class SourceIngestionTests(unittest.TestCase):
    def test_extracts_and_cleans_links(self) -> None:
        self.assertEqual(
            extract_text_links(
                "Apply: https://example.com/jobs/1, "
                "or https://example.com/jobs/2."
            ),
            [
                "https://example.com/jobs/1",
                "https://example.com/jobs/2",
            ],
        )

    def test_filters_non_job_hosts(self) -> None:
        self.assertFalse(
            is_candidate_job_link("https://paypal.me/donate")
        )
        self.assertTrue(
            is_candidate_job_link("https://example.com/jobs/1")
        )


if __name__ == "__main__":
    unittest.main()
