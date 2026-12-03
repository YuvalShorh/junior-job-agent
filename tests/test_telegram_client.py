import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from job_page_reader import canonicalize_url, html_to_text
from collectors.telegram import (
    extract_message_links,
    get_telegram_config,
    is_candidate_job_link,
)


class TelegramClientTests(unittest.TestCase):
    def test_reads_user_client_configuration(self) -> None:
        environment = {
            "TELEGRAM_API_ID": "12345",
            "TELEGRAM_API_HASH": "test-hash",
            "TELEGRAM_PHONE": "+972500000000",
            "TELEGRAM_SOURCE_CHATS": (
                "@jobs_bot, -1001234567890"
            ),
            "TELEGRAM_HISTORY_LIMIT": "25",
        }

        with patch.dict(os.environ, environment, clear=False):
            config = get_telegram_config()

        self.assertEqual(config.api_id, 12345)
        self.assertEqual(
            config.source_chats,
            ["jobs_bot", -1001234567890],
        )
        self.assertEqual(config.history_limit, 25)

    def test_allows_missing_sources_when_listing_chats(self) -> None:
        environment = {
            "TELEGRAM_API_ID": "12345",
            "TELEGRAM_API_HASH": "test-hash",
            "TELEGRAM_PHONE": "+972500000000",
            "TELEGRAM_SOURCE_CHATS": "",
        }

        with patch.dict(os.environ, environment, clear=False):
            config = get_telegram_config(require_sources=False)

        self.assertEqual(config.source_chats, [])

    def test_extracts_plain_entity_and_button_links(self) -> None:
        text_url_entity = SimpleNamespace(
            url="https://example.com/from-entity"
        )
        button = SimpleNamespace(
            url="https://example.com/from-button"
        )
        message = SimpleNamespace(
            raw_text="Apply at https://example.com/from-text",
            buttons=[[button]],
            get_entities_text=lambda: [
                (text_url_entity, "Apply here")
            ],
        )

        self.assertEqual(
            extract_message_links(message),
            [
                "https://example.com/from-button",
                "https://example.com/from-entity",
                "https://example.com/from-text",
            ],
        )

    def test_converts_job_html_to_clean_text(self) -> None:
        result = html_to_text(
            """
            <html>
                <head>
                    <title>Backend Developer</title>
                    <meta name="description"
                          content="Junior role">
                    <style>hidden</style>
                </head>
                <body>
                    <h1>Backend Developer</h1>
                    <p>Python and SQL are required.</p>
                    <script>ignored()</script>
                </body>
            </html>
            """,
            "https://example.com/job/1",
        )

        self.assertIn("Page title: Backend Developer", result)
        self.assertIn("Page description: Junior role", result)
        self.assertIn("Python and SQL are required.", result)
        self.assertNotIn("ignored()", result)
        self.assertNotIn("hidden", result)

    def test_removes_tracking_parameters_from_job_url(self) -> None:
        self.assertEqual(
            canonicalize_url(
                "https://example.com/job?id=7&utm_source=telegram#top"
            ),
            "https://example.com/job?id=7",
        )

    def test_filters_known_non_job_links(self) -> None:
        self.assertFalse(
            is_candidate_job_link("https://paypal.me/donate")
        )
        self.assertFalse(
            is_candidate_job_link("https://t.me/boost/jobs_channel")
        )
        self.assertTrue(
            is_candidate_job_link("https://example.com/jobs/123")
        )


if __name__ == "__main__":
    unittest.main()
