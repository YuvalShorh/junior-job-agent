import unittest

from collectors.whatsapp_export import (
    looks_like_job_message,
    parse_whatsapp_export,
)


class WhatsAppImporterTests(unittest.TestCase):
    def test_parses_android_export_and_multiline_message(self) -> None:
        messages = parse_whatsapp_export(
            "24.11.2026, 09:10 - Dana: דרוש/ה מפתח/ת Python\n"
            "נדרש ניסיון ב-SQL\n"
            "24.11.2026, 09:11 - Yuval: תודה"
        )

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].sender, "Dana")
        self.assertIn("SQL", messages[0].text)

    def test_parses_ios_export(self) -> None:
        messages = parse_whatsapp_export(
            "[24.11.2026, 09:10] - Dana: "
            "https://example.com/jobs/123"
        )

        self.assertEqual(len(messages), 1)
        self.assertIn("example.com", messages[0].text)

    def test_prefilters_non_job_chatter(self) -> None:
        self.assertFalse(looks_like_job_message("בוקר טוב לכולם"))
        self.assertTrue(looks_like_job_message(
            "משרה חדשה: https://example.com/job/1"
        ))


if __name__ == "__main__":
    unittest.main()
