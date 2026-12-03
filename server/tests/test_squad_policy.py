"""스쿼드 저장 규칙.

DB 를 붙이지 않는다. 클라이언트가 보낸 페이로드를 저장 형태로 정리하는 순수 규칙만
검증한다 — 기기마다 다르게 해석되면 같은 계정의 팀이 기기별로 달라진다.
"""
from __future__ import annotations

import unittest

from squads import policy


def member(spid: int, **kwargs) -> dict:
    return {"s": spid, **kwargs}


class SquadLimitTest(unittest.TestCase):
    def test_allows_up_to_the_limit(self):
        self.assertTrue(policy.can_create_squad(policy.MAX_SQUADS_PER_USER - 1))

    def test_blocks_at_the_limit(self):
        self.assertFalse(policy.can_create_squad(policy.MAX_SQUADS_PER_USER))

    def test_blocks_when_already_over(self):
        # 상한을 내리기 전에 만들어진 계정이 있어도 더 늘지는 않아야 한다.
        self.assertFalse(policy.can_create_squad(policy.MAX_SQUADS_PER_USER + 5))


class RevisionConflictTest(unittest.TestCase):
    def test_same_revision_is_not_a_conflict(self):
        self.assertFalse(policy.is_revision_conflict(7, 7))

    def test_stale_revision_is_a_conflict(self):
        self.assertTrue(policy.is_revision_conflict(6, 7))

    def test_missing_base_revision_overwrites(self):
        # 최초 업로드와 "충돌을 이미 해결하고 다시 올림"이 여기 해당한다.
        self.assertFalse(policy.is_revision_conflict(None, 7))


class NormalizeMembersTest(unittest.TestCase):
    def test_keeps_reference_fields_only(self):
        # 능력치·팀컬러를 같이 올려도 저장하지 않는다. 그게 이 설계의 핵심이다.
        members = policy.normalize_members(
            [
                member(
                    300123456,
                    e=8,
                    g=0,
                    p="ST",
                    attributes={"pace": 99},
                    team_colors=[{"id": 1}],
                )
            ]
        )
        self.assertEqual(
            members,
            [{"s": 300123456, "e": 8, "g": 0, "p": "ST"}],
        )

    def test_drops_entries_without_a_usable_spid(self):
        members = policy.normalize_members(
            [member(0), {"s": "abc"}, {"e": 3}, "쓰레기", member(101)]
        )
        self.assertEqual([m["s"] for m in members], [101])

    def test_clamps_enhancement(self):
        members = policy.normalize_members(
            [member(1, e=99, g=2), member(2, e=0, g=2), member(3, g=2)]
        )
        self.assertEqual([m["e"] for m in members], [13, 1, 1])

    def test_overflowing_starters_fall_through_to_bench(self):
        raw = [
            member(i + 1, g=policy.GROUP_STARTER, p=f"P{i}")
            for i in range(policy.STARTER_CAPACITY + 2)
        ]
        members = policy.normalize_members(raw)
        groups = [m["g"] for m in members]
        self.assertEqual(groups.count(policy.GROUP_STARTER), policy.STARTER_CAPACITY)
        self.assertEqual(groups.count(policy.GROUP_BENCH), 2)

    def test_duplicate_slot_code_is_demoted_not_dropped(self):
        members = policy.normalize_members(
            [
                member(1, g=policy.GROUP_STARTER, p="ST"),
                member(2, g=policy.GROUP_STARTER, p="ST"),
            ]
        )
        self.assertEqual(len(members), 2)
        self.assertEqual(members[0]["g"], policy.GROUP_STARTER)
        self.assertEqual(members[1]["g"], policy.GROUP_BENCH)
        self.assertNotIn("p", members[1])

    def test_starter_without_slot_code_is_demoted(self):
        members = policy.normalize_members([member(1, g=policy.GROUP_STARTER)])
        self.assertEqual(members[0]["g"], policy.GROUP_BENCH)

    def test_drops_members_beyond_total_capacity(self):
        raw = [member(i + 1, g=policy.GROUP_RESERVE) for i in range(200)]
        self.assertEqual(len(policy.normalize_members(raw)), policy.RESERVE_CAPACITY)

    def test_placement_needs_both_coordinates(self):
        members = policy.normalize_members(
            [
                member(1, g=0, p="ST", x=0.5, y=0.4),
                member(2, g=0, p="CB", x=0.5),
            ]
        )
        self.assertEqual((members[0]["x"], members[0]["y"]), (0.5, 0.4))
        self.assertNotIn("x", members[1])

    def test_clamps_coordinates_into_the_pitch(self):
        members = policy.normalize_members([member(1, g=0, p="ST", x=-3, y=9)])
        self.assertEqual((members[0]["x"], members[0]["y"]), (0.0, 1.0))

    def test_rejects_non_finite_coordinates(self):
        # NaN/inf 는 JSONB 에 들어가면 뒤에 읽는 쪽이 전부 깨진다.
        members = policy.normalize_members(
            [member(1, g=0, p="ST", x=float("nan"), y=float("inf"))]
        )
        self.assertNotIn("x", members[0])

    def test_keeps_profile_image_source(self):
        # 프로필 이미지를 다른 시즌 컷으로 바꿔 둔 상태는 서버가 다시 만들 수 없다.
        members = policy.normalize_members(
            [member(300123456, g=0, p="ST", f=300654321)]
        )
        self.assertEqual(members[0]["f"], 300654321)

    def test_drops_meaningless_profile_image_source(self):
        # 자기 자신이거나 값이 아닌 참조는 저장할 이유가 없다.
        members = policy.normalize_members(
            [
                member(300123456, g=2, f=300123456),
                member(300123457, g=2, f="abc"),
                member(300123458, g=2, f=0),
                member(300123459, g=2),
            ]
        )
        for entry in members:
            self.assertNotIn("f", entry)

    def test_keeps_fallback_label(self):
        # 선수 조회가 실패했을 때 빈칸 대신 회색 카드를 그리기 위한 값.
        members = policy.normalize_members([member(1, g=2, n="  손흥민  ", v=105)])
        self.assertEqual(members[0]["n"], "손흥민")
        self.assertEqual(members[0]["v"], 105)

    def test_orders_bench_and_reserve_independently(self):
        members = policy.normalize_members(
            [
                member(1, g=policy.GROUP_BENCH),
                member(2, g=policy.GROUP_BENCH),
                member(3, g=policy.GROUP_RESERVE),
            ]
        )
        self.assertEqual([m["o"] for m in members], [0, 1, 0])


class NormalizeFormationTest(unittest.TestCase):
    def test_keeps_placeholder_codes_and_placements(self):
        formation = policy.normalize_formation(
            {"placeholders": {"cb": None, "LB": {"x": 0.1, "y": 0.8}}}
        )
        self.assertEqual(
            formation,
            {"placeholders": {"CB": None, "LB": {"x": 0.1, "y": 0.8}}},
        )

    def test_caps_at_starter_capacity(self):
        raw = {"placeholders": {f"P{i}": None for i in range(30)}}
        placeholders = policy.normalize_formation(raw)["placeholders"]
        self.assertEqual(len(placeholders), policy.STARTER_CAPACITY)

    def test_rejects_junk(self):
        self.assertEqual(policy.normalize_formation(None), {})
        self.assertEqual(policy.normalize_formation({"placeholders": []}), {})


if __name__ == "__main__":
    unittest.main()
