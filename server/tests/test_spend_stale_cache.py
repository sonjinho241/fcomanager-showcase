# -*- coding: utf-8 -*-
"""상점·회차 목록 캐시: 만료돼도 기다리지 않고, 콘솔이 비운 뒤엔 옛 갱신으로 덮이지 않는다."""
import unittest
from unittest.mock import MagicMock, patch

from spend import stale_cache
from spend.stale_cache import StaleCache


class StaleCacheTest(unittest.TestCase):
    def test_first_call_builds_then_hits(self):
        build = MagicMock(side_effect=["v1", "v2"])
        cache = StaleCache("t", 600, build)
        self.assertEqual(cache.get(MagicMock()), "v1")
        self.assertEqual(cache.get(MagicMock()), "v1")
        self.assertEqual(build.call_count, 1)

    def test_stale_returns_known_value_and_refreshes_once_behind(self):
        cache = StaleCache("t", 600, MagicMock(return_value="v1"))
        cache.get(MagicMock())
        cache._at = 0.0  # 만료
        with patch.object(stale_cache.threading, "Thread") as thread:
            self.assertEqual(cache.get(MagicMock()), "v1")  # 기다리지 않는다
            self.assertEqual(cache.get(MagicMock()), "v1")
        self.assertEqual(thread.call_count, 1)  # 갱신은 한 번만 띄운다

    def test_refresh_stores_new_value(self):
        cache = StaleCache("t", 600, MagicMock(side_effect=["v1", "v2"]))
        cache.get(MagicMock())
        with patch("database.SessionLocal", return_value=MagicMock()):
            cache._refresh(cache._generation)
        self.assertEqual(cache.get(MagicMock()), "v2")
        self.assertFalse(cache._refreshing)

    def test_refresh_started_before_clear_is_dropped(self):
        cache = StaleCache("t", 600, MagicMock(side_effect=["v1", "old", "fresh"]))
        cache.get(MagicMock())
        generation = cache._generation
        cache.clear()  # 콘솔이 상품을 바꿨다
        with patch("database.SessionLocal", return_value=MagicMock()):
            cache._refresh(generation)  # 비우기 전에 시작한 갱신
        self.assertEqual(cache.get(MagicMock()), "fresh")  # 옛 갱신값이 아니라 새로 만든 값

    def test_failed_refresh_keeps_known_value(self):
        cache = StaleCache("t", 600, MagicMock(side_effect=["v1", RuntimeError("db")]))
        cache.get(MagicMock())
        with patch("database.SessionLocal", return_value=MagicMock()):
            cache._refresh(cache._generation)
        self.assertEqual(cache.get(MagicMock()), "v1")
        self.assertFalse(cache._refreshing)


if __name__ == "__main__":
    unittest.main()
