import unittest

from fastapi import HTTPException

from players.crud import normalize_search_sort


class PlayerSearchSortTests(unittest.TestCase):
    def test_defaults_to_overall_descending(self):
        self.assertEqual(normalize_search_sort(None, None), ("overall", "desc"))

    def test_accepts_price_and_ascending_order(self):
        self.assertEqual(normalize_search_sort(" price ", "asc"), ("price", "asc"))

    def test_accepts_main_ovr_alias_for_overall(self):
        self.assertEqual(normalize_search_sort("main_ovr", "desc"), ("overall", "desc"))

    def test_rejects_unknown_sort_key(self):
        with self.assertRaises(HTTPException):
            normalize_search_sort("unknown", "desc")

    def test_rejects_unknown_sort_order(self):
        with self.assertRaises(HTTPException):
            normalize_search_sort("pace", "newest")


if __name__ == "__main__":
    unittest.main()
