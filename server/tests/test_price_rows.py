import unittest

from sqlalchemy.dialects import postgresql

from prices.price_rows import price_rows


def _compile(subquery):
    return subquery.element.compile(dialect=postgresql.dialect())


class PriceRowsTest(unittest.TestCase):
    def test_expands_card_row_by_strong_range(self):
        compiled = _compile(price_rows(3, 7))
        sql = str(compiled)
        self.assertIn("generate_series", sql)
        self.assertIn("player_price_strongs.prices[levels.strong]", sql)
        self.assertIn("player_price_strongs.price_dates[levels.strong]", sql)
        self.assertIn("IS NOT NULL", sql)  # 시세 없는 단계는 펼치지 않는다
        self.assertEqual(sorted(compiled.params.values()), [3, 7])

    def test_range_is_bound_so_sql_text_does_not_change(self):
        # 범위가 SQL 에 박히면 범위마다 pg_stat_statements 엔트리가 따로 생긴다.
        self.assertEqual(str(_compile(price_rows(1, 1))), str(_compile(price_rows(2, 13))))

    def test_columns_match_old_row_shape(self):
        self.assertEqual(
            list(price_rows(1, 13).c.keys()), ["spid", "strong", "price", "price_date"]
        )


if __name__ == "__main__":
    unittest.main()
