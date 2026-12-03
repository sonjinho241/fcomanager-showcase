import unittest

from players.crud import body_type_match_targets


class BodyTypeFilterTests(unittest.TestCase):
    def test_includes_unique_body_type_by_default(self):
        self.assertEqual(
            body_type_match_targets(["마름"], False),
            {"마름", "마름(고유)"},
        )

    def test_unique_only_excludes_plain_body_type(self):
        self.assertEqual(
            body_type_match_targets(["건장"], True),
            {"건장(고유)"},
        )

    def test_ignores_blank_entries_and_strips_spaces(self):
        self.assertEqual(
            body_type_match_targets([" 보통 ", "  "], False),
            {"보통", "보통(고유)"},
        )

    def test_returns_empty_set_when_no_selection(self):
        self.assertEqual(body_type_match_targets(None, False), set())


if __name__ == "__main__":
    unittest.main()
