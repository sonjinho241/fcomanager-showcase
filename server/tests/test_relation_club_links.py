import unittest

from players.crud import build_relation_club_links


class BuildRelationClubLinksTests(unittest.TestCase):
    def test_groups_clubs_by_relation_sorted(self):
        rows = [(25, 55), (25, 20), (160, 20)]
        self.assertEqual(
            build_relation_club_links(rows, {20, 55}),
            {25: [20, 55], 160: [20]},
        )

    def test_drops_clubs_without_tier_requirements(self):
        # 단일팀(4)은 요구 인원이 없어 모든 관계컬러에 걸리므로 뺀다.
        rows = [(25, 4), (25, 20)]
        self.assertEqual(build_relation_club_links(rows, {20}), {25: [20]})

    def test_relation_left_without_clubs_is_omitted(self):
        self.assertEqual(build_relation_club_links([(25, 4)], {20}), {})


if __name__ == "__main__":
    unittest.main()
