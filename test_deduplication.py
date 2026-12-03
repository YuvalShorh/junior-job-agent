import unittest

from deduplication import generate_hash


class DeduplicationTests(unittest.TestCase):
    def test_case_and_whitespace_do_not_change_the_hash(self) -> None:
        expected = generate_hash("Junior Backend Developer")
        self.assertEqual(generate_hash("JUNIOR   BACKEND DEVELOPER"), expected)
        self.assertEqual(generate_hash("Junior Backend\nDeveloper"), expected)

    def test_different_roles_have_different_hashes(self) -> None:
        self.assertNotEqual(generate_hash("Senior Backend Developer"), generate_hash("Junior Backend Developer"))
