import unittest
from types import SimpleNamespace
from unittest.mock import patch

from analyzer import analyze_job
from models import JobPosting


class AnalyzerTests(unittest.TestCase):
    def test_uses_structured_output_and_known_categories(self) -> None:
        text = "Junior malware researcher. Experience with Python is required."
        expected = JobPosting(is_job=True, category="Malware Research", seniority="Junior")

        with patch("analyzer.get_job_categories", return_value=["Malware Research"]), patch("analyzer.get_client") as client:
            parse = client.return_value.responses.parse
            parse.return_value = SimpleNamespace(output_parsed=expected)

            self.assertEqual(analyze_job(text), expected)
            request = parse.call_args.kwargs
            self.assertIs(request["text_format"], JobPosting)
            self.assertIn('"Malware Research"', request["input"][0]["content"])
            self.assertEqual(request["input"][1], {"role": "user", "content": text})
