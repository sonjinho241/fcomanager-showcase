"""`database.any_of` 가 목록 길이와 무관하게 같은 SQL 텍스트를 만드는지 지킨다.

`.in_(목록)` 은 원소 수만큼 자리표시자가 늘어 pg_stat_statements 에 길이별 엔트리가
쌓였다(2026-11-13 재부팅 5시간 만에 230개 중 59개). 텍스트가 한 가지여야 한다.
"""

import unittest

from sqlalchemy import BigInteger, Column, Integer, MetaData, Table, select
from sqlalchemy.dialects import postgresql

from database import any_of

_t = Table(
    "t",
    MetaData(),
    Column("id", Integer),
    Column("big", BigInteger),
)


def _compile(values, column=_t.c.id, **kwargs):
    stmt = select(_t.c.id).where(any_of(column, values, **kwargs))
    return stmt.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"render_postcompile": True},
    )


class AnyOfSqlTest(unittest.TestCase):
    def test_sql_text_is_same_for_any_length(self):
        texts = {str(_compile(list(range(n)))) for n in (1, 2, 93, 841)}
        self.assertEqual(len(texts), 1)

    def test_binds_one_string_and_casts_in_sql(self):
        compiled = _compile({3, 1, 2})
        params = list(compiled.params.values())
        self.assertEqual(len(params), 1)
        self.assertIsInstance(params[0], str)
        self.assertTrue(params[0].startswith("{"))
        self.assertIn("AS INTEGER[]", str(compiled))
        self.assertIn("ANY", str(compiled).upper())

    def test_element_type_can_be_bigint(self):
        compiled = _compile([868001397], column=_t.c.big, element_type=BigInteger)
        self.assertIn("AS BIGINT[]", str(compiled))

    def test_empty_list_still_one_param(self):
        compiled = _compile([])
        self.assertEqual(list(compiled.params.values()), ["{}"])


if __name__ == "__main__":
    unittest.main()
