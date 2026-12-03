"""`spid = ANY(배열)` 조건이 문자열 하나만 바인드하는지 지킨다.

배열 리터럴을 파이썬 str 그대로 `cast(..., ARRAY(BigInteger))` 에 넣으면 드라이버가
문자열을 배열로 보고 한 글자씩 원소로 풀어, 첫 글자 '{' 를 bigint 로 바꾸려다 죽는다.
프로덕션에서 `POST /players/lookup` 이 이 이유로 500 이었고, 그 API 를 쓰는 스쿼드
복원과 랭커 통계의 선수 카드가 함께 막혔다.
"""

import unittest

from sqlalchemy.dialects import postgresql

from players.crud import spid_in_array


class SpidInArraySqlTest(unittest.TestCase):
    def _compile(self, spids):
        return spid_in_array(spids).compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"render_postcompile": True},
        )

    def test_casts_in_sql_not_in_driver(self):
        compiled = self._compile([1, 2, 3])
        self.assertIn("AS BIGINT[]", str(compiled))

    def test_binds_one_string_parameter(self):
        compiled = self._compile([868001397, 848252371])
        params = list(compiled.params.values())
        # 원소 수와 무관하게 상수는 항상 하나여야 한다(pg_stat_statements 비대 방지).
        self.assertEqual(len(params), 1)
        self.assertIsInstance(params[0], str)
        self.assertTrue(params[0].startswith("{"))
        self.assertIn("868001397", params[0])

    def test_parameter_count_does_not_grow_with_input(self):
        one = self._compile([1])
        many = self._compile(list(range(1, 51)))
        self.assertEqual(len(one.params), len(many.params))


if __name__ == "__main__":
    unittest.main()
