import unittest

from sqlalchemy.exc import SQLAlchemyError

from players import crud
from players.crud import (
    POPULAR_DECAY,
    POPULAR_WINDOW_DAYS,
    recent_view_score,
)


class RecentViewScoreTests(unittest.TestCase):
    def test_today_view_is_full_weight(self):
        self.assertEqual(recent_view_score({0: 1}), 1.0)

    def test_older_days_are_decayed(self):
        # 하루 지날 때마다 DECAY 배 깎인다.
        self.assertAlmostEqual(recent_view_score({1: 1}), POPULAR_DECAY)
        self.assertAlmostEqual(recent_view_score({2: 1}), POPULAR_DECAY**2)

    def test_score_sums_weighted_views_across_days(self):
        views = {0: 2, 1: 5, 3: 10}
        expected = (
            2 * POPULAR_DECAY**0 + 5 * POPULAR_DECAY**1 + 10 * POPULAR_DECAY**3
        )
        self.assertAlmostEqual(recent_view_score(views), expected)

    def test_recent_surge_outranks_older_larger_volume(self):
        # 오늘 막 뜨는 선수(적은 조회)가, 오래전 많이 조회된 선수를 이길 수 있다.
        surging = recent_view_score({0: 8})
        cooled = recent_view_score({POPULAR_WINDOW_DAYS - 1: 20})
        self.assertGreater(surging, cooled)

    def test_views_outside_window_are_ignored(self):
        self.assertEqual(recent_view_score({POPULAR_WINDOW_DAYS: 100}), 0.0)
        self.assertEqual(recent_view_score({POPULAR_WINDOW_DAYS + 5: 100}), 0.0)

    def test_negative_future_days_are_ignored(self):
        self.assertEqual(recent_view_score({-1: 100}), 0.0)

    def test_empty_history_scores_zero(self):
        self.assertEqual(recent_view_score({}), 0.0)


class _FakeSession:
    """_prune_old_view_buckets 가 실제로 쓰는 세션 표면만 흉내낸다."""

    def __init__(self, fail: bool = False):
        self.fail = fail
        self.executed = 0
        self.commits = 0
        self.rollbacks = 0

    def execute(self, statement):
        self.executed += 1
        if self.fail:
            raise SQLAlchemyError("boom")

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


class PruneOldViewBucketsTests(unittest.TestCase):
    def setUp(self):
        crud._last_view_bucket_prune = None
        self.addCleanup(setattr, crud, "_last_view_bucket_prune", None)

    def test_retention_covers_the_ranking_window(self):
        # 보존 기간이 창보다 짧으면 순위에 쓰이는 버킷을 지워버린다.
        self.assertGreaterEqual(crud.POPULAR_RETENTION_DAYS, POPULAR_WINDOW_DAYS)

    def test_prunes_once_per_day(self):
        db = _FakeSession()
        crud._prune_old_view_buckets(db)
        crud._prune_old_view_buckets(db)
        crud._prune_old_view_buckets(db)
        self.assertEqual(db.executed, 1)
        self.assertEqual(db.commits, 1)

    def test_failure_is_swallowed_and_rolled_back(self):
        # 조회수는 이미 커밋된 뒤라, 정리 실패가 요청을 깨뜨리면 안 된다.
        db = _FakeSession(fail=True)
        with self.assertLogs("players.crud", level="WARNING"):
            crud._prune_old_view_buckets(db)
        self.assertEqual(db.rollbacks, 1)
        self.assertEqual(db.commits, 0)


if __name__ == "__main__":
    unittest.main()
