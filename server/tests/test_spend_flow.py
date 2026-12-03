# -*- coding: utf-8 -*-
"""범용 회차(flow) config 검사와 미리보기 회차 목록.

flow 는 앱 출시 없이 새 형식의 스페셜 상점을 세우는 길이라, 앱이 못 읽을 config 가 저장되지
않게 key 참조·판 구성을 저장 전에 막는다. 미리보기 회차는 운영자 앱에만 나가야 한다.
"""
import json
import unittest
from unittest.mock import MagicMock, patch

from spend import events
from spend.config import FLOW_ENGINE_VERSION, ConfigError, reward_sns, validate_event_config
from spend.schemas import EventIn

BOARD = {
    "type": "board", "key": "special", "name": "스페셜판", "ticket": "special",
    "hint_every": 4, "hint_grade": "A", "no_adjacent": "C", "clear_bonus": {"special": 1},
    "cells": [
        {"grade": "SSS", "count": 1, "choice_sns": [11, 12, 13], "coin": {"premium": 15}},
        {"grade": "A", "count": 10, "choice_sns": [14], "coin": {"a": 1}},
        {"grade": "C", "count": 12, "choice_sns": [15], "coin": {"bc": 1}},
    ],
}
FLOW = {
    "tickets": [
        {"key": "special", "name": "스페셜권", "bonus": {"premium": 12}},
        {"key": "normal", "name": "일반권"},
    ],
    "currencies": [
        {"key": "premium", "name": "프리미엄 코인"},
        {"key": "a", "name": "A 코인"},
        {"key": "bc", "name": "BC 코인"},
        {"key": "key", "name": "열쇠", "match": "열쇠"},
        {"key": "pt", "name": "포인트"},
    ],
    "games": [
        BOARD,
        {"type": "draw", "key": "keys", "name": "열쇠 상자", "ticket": "normal", "sn": 21,
         "currency": "key",
         "boost": {"gauge_size": 10, "cycle": [2, 3], "reset_after_normal": 4,
                   "reset_after_rare": 1, "rare_amounts": [20]}},
        {"type": "ladder", "key": "hand", "name": "럭키 핸드", "ticket": "normal", "points": "pt",
         "tiers": [
             {"name": "R", "min_points": 0, "outcomes": [
                 {"label": "승", "weight": 1, "sn": 31, "points": 10},
                 {"label": "럭키", "weight": 0.1, "sn": 32, "stop": True}]},
             {"name": "SR", "min_points": 100, "outcomes": [{"label": "승", "weight": 1, "points": 20}]},
         ]},
    ],
    "exchange": [
        {"label": "시크릿 박스", "cost": {"premium": 15}, "sn": 41},
        {"label": "프리미엄 코인 2개", "cost": {"a": 7}, "give": {"premium": 2}},
        {"label": "치얼업", "cost": {"bc": 4}, "sn": 42, "limit": 3},
    ],
}


SCRIPT = {
    "type": "script", "key": "marble", "name": "주사위 마블", "ticket": "normal",
    "sns": [51, 52], "tables": [61], "grant_max": {"premium": 30, "normal": 2},
}


def _copy(value):
    return json.loads(json.dumps(value))


class FlowConfigTest(unittest.TestCase):
    def test_valid(self):
        out = validate_event_config("flow", FLOW)
        self.assertEqual(out["requires"], 1)
        self.assertEqual(out["tickets"][1]["per_open"], 10)
        self.assertEqual([g["type"] for g in out["games"]], ["board", "draw", "ladder"])

    def _bad(self, mutate):
        bad = _copy(FLOW)
        mutate(bad)
        with self.assertRaises(ConfigError):
            validate_event_config("flow", bad)

    def test_unknown_keys_rejected(self):
        self._bad(lambda c: c["games"][0].update(ticket="gold"))
        self._bad(lambda c: c["games"][0]["cells"][0].update(coin={"gold": 1}))
        self._bad(lambda c: c["exchange"][0].update(cost={"gold": 1}))
        self._bad(lambda c: c["exchange"][1].update(give={"gold": 1}))
        self._bad(lambda c: c["tickets"][0].update(bonus={"special": 1}))  # 보너스는 재화만
        self._bad(lambda c: c["games"][2].update(points="special"))

    def test_keys_unique_and_disjoint(self):
        self._bad(lambda c: c["currencies"].append({"key": "special", "name": "x"}))
        self._bad(lambda c: c["games"][1].update(key="special"))

    def test_board_rules(self):
        self._bad(lambda c: c["games"][0].update(hint_grade="B"))
        self._bad(lambda c: c["games"][0].update(hint_every=None))
        self._bad(lambda c: c["games"][0]["cells"][1].update(grade="SSS"))
        self._bad(lambda c: c["games"][0]["cells"][0].update(coin={"premium": 1, "a": 1}))
        self._bad(lambda c: c["games"][0]["cells"][0].update(count=200))

    def test_draw_needs_source(self):
        self._bad(lambda c: c["games"][1].update(sn=None))  # ring 도 없다
        ok = _copy(FLOW)
        ok["games"][1].update(sn=None, ring=[2, 3, 20], boost=None)
        validate_event_config("flow", ok)

    def test_ladder_tiers_ascend_from_zero(self):
        self._bad(lambda c: c["games"][2]["tiers"][0].update(min_points=5))
        self._bad(lambda c: c["games"][2]["tiers"][1].update(min_points=0))
        self._bad(lambda c: c["games"][2]["tiers"][1]["outcomes"][0].update(points=None))

    def test_offer_sn_or_give(self):
        self._bad(lambda c: c["exchange"][0].update(give={"a": 1}))
        self._bad(lambda c: c["exchange"][1].update(give={}))

    def test_offer_limit_note_is_display_only(self):
        good = _copy(FLOW)
        good["exchange"][0].pop("limit", None)
        good["exchange"][0]["limit_note"] = 3
        out = validate_event_config("flow", good)
        self.assertEqual(out["exchange"][0]["limit_note"], 3)
        self.assertIsNone(out["exchange"][0].get("limit"))
        self._bad(lambda c: c["exchange"][0].update(limit_note=0))

    def test_ticket_packs(self):
        good = _copy(FLOW)
        good["tickets"][0]["packs"] = [
            {"label": "[특별할인] 1개", "count": 1, "limit": 10},
            {"label": "4개 묶음", "count": 4, "fc": 7500, "fc_was": 8400},
        ]
        out = validate_event_config("flow", good)
        self.assertEqual(out["tickets"][0]["packs"][1]["fc"], 7500)
        self.assertEqual(out["requires"], 1)  # 옛 앱은 per_open 으로 판다
        self.assertEqual([p["count"] for p in out["tickets"][0]["packs"]], [1, 4])
        self.assertEqual(out["tickets"][1]["packs"], [])
        self._bad(lambda c: c["tickets"][0].update(packs=[{"label": "a", "count": 1}] * 2))  # 이름 중복
        self._bad(lambda c: c["tickets"][0].update(packs=[{"label": "a", "count": 0}]))
        self._bad(lambda c: c["tickets"][0].update(packs=[{"label": "a", "count": 1, "limit": 0}]))

    def test_requires_within_engine(self):
        self._bad(lambda c: c.update(requires=FLOW_ENGINE_VERSION + 1))

    def test_reward_sns(self):
        out = validate_event_config("flow", FLOW)
        self.assertEqual(reward_sns("flow", out), [11, 12, 13, 14, 15, 21, 31, 32, 41, 42])

    def test_script_game(self):
        good = _copy(FLOW)
        good["games"].append(SCRIPT)
        out = validate_event_config("flow", good)
        script = out["games"][-1]
        self.assertEqual((script["box_max"], script["max_rolls"]), (5, 64))
        self.assertEqual(reward_sns("flow", out), [11, 12, 13, 14, 15, 21, 31, 32, 41, 42, 51, 52, 61])

        def bad(**changes):
            self._bad(lambda c: c["games"].append({**_copy(SCRIPT), **changes}))

        bad(grant_max={"gold": 1})  # 없는 key
        bad(ticket="pt")  # 참여권이 아닌 key
        bad(sns=list(range(1, 42)))  # 40개 넘음
        bad(tables=[0])
        bad(box_max=21)
        bad(max_rolls=0)
        bad(rules="x")  # 모르는 필드

    def test_event_in_accepts_flow_and_preview(self):
        body = EventIn(title="t", event_kind="flow", starts_at="2026-10-01T00:00:00+09:00",
                       ends_at="2026-11-01T00:00:00+09:00", is_preview=True)
        self.assertTrue(body.is_preview)
        self.assertFalse(EventIn(title="t", event_kind="flow", starts_at="2026-10-01T00:00:00+09:00",
                                 ends_at="2026-11-01T00:00:00+09:00").is_preview)


class PreviewEventsTest(unittest.TestCase):
    def setUp(self):
        events.clear_cache()

    def test_public_list_skips_preview_rows(self):
        self.assertIn("NOT e.is_preview", events._LIVE)
        self.assertIn("e.starts_at <= now()", events._LIVE)
        # 미리보기 목록은 시작 전·미리보기 회차까지 본다.
        self.assertNotIn("is_preview", events._KIND)
        self.assertNotIn("p.starts_at <=", events._products_sql(events._KIND, preview=True))
        self.assertIn("p.starts_at <=", events._products_sql(events._LIVE, preview=False))

    def test_preview_list_keeps_blocked_events_with_reasons(self):
        loaded = [
            {"id": 1, "kind": "flow", "config": {}, "products": [], "preview": True},
            {"id": 2, "kind": "crystal_shop", "config": {}, "products": [{"sn": 9}], "preview": False},
        ]
        with patch.object(events, "_load", return_value=loaded), \
                patch.object(events.sim, "blockers", return_value=["9: 확률표 수집 전"]):
            out = events.preview_events(MagicMock())["events"]
        self.assertEqual([e["id"] for e in out], [1, 2])
        self.assertNotIn("blockers", out[0])  # 확률표 없는 flow 는 열 수 있다
        self.assertEqual(out[1]["blockers"], ["9: 확률표 수집 전"])

    def test_script_without_skin_is_blocked(self):
        config = {"games": [SCRIPT]}
        with patch.object(events.sim, "blockers", return_value=[]) as sim_blockers:
            self.assertEqual(events.blockers(MagicMock(), {"kind": "flow", "config": config, "products": []}),
                             [events.NO_SKIN])
            sim_blockers.assert_not_called()
            skinned = {**config, "skin": {"version": 1, "bridge": 1}}
            self.assertEqual(events.blockers(MagicMock(), {"kind": "flow", "config": skinned, "products": []}), [])

    def test_flow_images_go_through_cdn(self):
        config = {"tickets": [{"key": "t", "image_url": "https://x.nexon.com/a.png",
                               "packs": [{"label": "p", "image_url": "https://x.nexon.com/p.png"}]}],
                  "exchange": [{"label": "l", "image_url": None}]}
        with patch.object(events, "season_image_url", side_effect=lambda u: f"cdn:{u}" if u else u):
            out = events._app_config("flow", config)
        self.assertEqual(out["tickets"][0]["image_url"], "cdn:https://x.nexon.com/a.png")
        self.assertEqual(out["tickets"][0]["packs"][0]["image_url"], "cdn:https://x.nexon.com/p.png")
        self.assertEqual(config["tickets"][0]["image_url"], "https://x.nexon.com/a.png")  # 원본은 그대로
        self.assertIs(events._app_config("sss_board", config), config)


if __name__ == "__main__":
    unittest.main()
