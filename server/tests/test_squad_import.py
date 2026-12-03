# -*- coding: utf-8 -*-
"""감독 스쿼드 가져오기. 넥슨 실호출 없이 묶기·포지션 변환을 검사한다."""
import unittest
from datetime import datetime, timedelta, timezone

from squad_import import service
from squad_import.nexon_client import NICKNAME_NOT_FOUND, NexonClient

KST = timezone(timedelta(hours=9))

# 2026-10-08 실측 라인업(감독모드). (spPosition, spId, spGrade)
LINEUP = [
    (0, 101000488, 10), (3, 826210514, 10), (4, 863229558, 9),
    (6, 848237086, 9), (7, 863234396, 9), (10, 836168473, 11),
    (13, 856275298, 9), (15, 861121939, 11), (17, 866259480, 10),
    (18, 861011141, 9), (19, 856078063, 11),
    (28, 293191655, 8), (28, 300189596, 0),
]


def players(lineup):
    return [{"spPosition": p, "spId": s, "spGrade": g} for p, s, g in lineup]


def at(hour):
    return datetime(2026, 10, 7, hour, 0, tzinfo=KST)


class BuildCandidatesTest(unittest.TestCase):
    def test_same_lineup_groups_into_one(self):
        result = service.build_candidates(
            [(52, at(18), players(LINEUP)), (52, at(19), players(LINEUP))]
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].match_count, 2)
        self.assertEqual(result[0].last_played_at, at(19))
        self.assertEqual(result[0].match_type_label, "감독모드")
        self.assertEqual(len(result[0].starters), 11)
        self.assertEqual(len(result[0].subs), 2)

    def test_positions_map_to_codes_and_sort_gk_first(self):
        starters = service.build_candidates([(52, at(18), players(LINEUP))])[0].starters
        codes = [s.position for s in starters]
        self.assertEqual(codes[0], "GK")
        self.assertIn("CAM", codes)
        self.assertIn("RAM", codes)
        self.assertNotIn("ST", codes)

    def test_one_changed_starter_is_another_candidate_newest_first(self):
        swapped = list(LINEUP)
        swapped[9] = (18, 999999999, 5)
        result = service.build_candidates(
            [(52, at(18), players(LINEUP)), (50, at(20), players(swapped))]
        )
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].match_type, 50)

    def test_incomplete_lineup_is_dropped(self):
        result = service.build_candidates([(52, at(18), players(LINEUP[:5]))])
        self.assertEqual(result, [])

    def test_newest_match_supplies_grades(self):
        upgraded = list(LINEUP)
        upgraded[0] = (0, 101000488, 13)
        result = service.build_candidates(
            [(52, at(20), players(upgraded)), (52, at(18), players(LINEUP))]
        )
        self.assertEqual(result[0].starters[0].grade, 13)

    def test_naive_match_date_is_kst(self):
        self.assertEqual(
            service.parse_match_date("2026-10-07T18:57:12").utcoffset(),
            timedelta(hours=9),
        )


class _Response:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body

    def json(self):
        return self._body


class _Session:
    def __init__(self, response):
        self.response = response

    def get(self, *args, **kwargs):
        return self.response


class NexonClientTest(unittest.TestCase):
    def setUp(self):
        import os
        self._old = os.environ.get("NEXON_OPEN_API_KEY")
        os.environ["NEXON_OPEN_API_KEY"] = "test"

    def tearDown(self):
        import os
        if self._old is None:
            os.environ.pop("NEXON_OPEN_API_KEY", None)
        else:
            os.environ["NEXON_OPEN_API_KEY"] = self._old

    def test_unknown_nickname_is_none(self):
        body = {"error": {"name": NICKNAME_NOT_FOUND, "message": "x"}}
        client = NexonClient(session=_Session(_Response(400, body)))
        self.assertIsNone(client.find_ouid("없는닉네임"))

    def test_found_nickname_returns_ouid(self):
        client = NexonClient(session=_Session(_Response(200, {"ouid": "abc"})))
        self.assertEqual(client.find_ouid("감독"), "abc")


if __name__ == "__main__":
    unittest.main()
