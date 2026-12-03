import unittest

from squad_recommend.candidates import fits_slot, is_tradeable_season
from squad_recommend.optimizer import (
    CardOption,
    InfeasibleSquad,
    pareto_layers,
    recommend,
)
from squad_recommend.position_overall import (
    GROUP_WEIGHTS,
    SLOT_WEIGHT_GROUP,
    group_ovr,
    ovr_with_bonus,
)
from squad_recommend.ranker_shares import FORMATION_SLOTS, budget_band, slot_shares


def _opt(spid, price, pay, ovr, grade=1):
    return CardOption(spid=spid, grade=grade, price=price, pay=pay, ovr=ovr)


class PositionOverallTest(unittest.TestCase):
    def test_weights_sum_to_100(self):
        for name, weights in GROUP_WEIGHTS.items():
            self.assertEqual(sum(weights.values()), 100, name)

    def test_every_slot_has_weights(self):
        for group in SLOT_WEIGHT_GROUP.values():
            self.assertIn(group, GROUP_WEIGHTS)

    def test_uniform_bonus_is_additive(self):
        # 전 능력치 +b 는 자리 OVR +b — ovr_with_bonus 가 기대는 성질.
        stats = {stat: 70 + (i * 7) % 23 for i, stat in enumerate(
            sorted({s for w in GROUP_WEIGHTS.values() for s in w}))}
        for group in GROUP_WEIGHTS:
            base = group_ovr(stats, group)
            for bonus in (1, 4, 19, 31):
                shifted = {k: v + bonus for k, v in stats.items()}
                self.assertEqual(group_ovr(shifted, group), base + bonus)

    def test_ovr_with_bonus_adds_grade_and_adaptation(self):
        self.assertEqual(ovr_with_bonus(100, 1), 104)
        self.assertEqual(ovr_with_bonus(100, 8), 119)


class ParetoTest(unittest.TestCase):
    def test_dominated_option_is_dropped_from_first_layer(self):
        cheap_strong = _opt(1, price=10, pay=10, ovr=100)
        pricey_weak = _opt(2, price=20, pay=10, ovr=90)
        cheap_weak_low_pay = _opt(3, price=20, pay=5, ovr=90)
        kept = pareto_layers([pricey_weak, cheap_strong, cheap_weak_low_pay], layers=1)
        self.assertIn(cheap_strong, kept)
        self.assertIn(cheap_weak_low_pay, kept)  # 급여가 낮아서 살아남는다
        self.assertNotIn(pricey_weak, kept)

    def test_second_layer_keeps_runner_up(self):
        kept = pareto_layers(
            [_opt(1, 10, 10, 100), _opt(2, 20, 10, 90)], layers=2
        )
        self.assertEqual(len(kept), 2)


class RecommendTest(unittest.TestCase):
    SLOTS = ("ST", "CB", "GK")
    SHARES = {"ST": 0.6, "CB": 0.3, "GK": 0.1}

    def test_respects_shares_budget_and_spends_leftover(self):
        options = {
            "ST": [_opt(10, 50, 10, 100), _opt(11, 60, 10, 110), _opt(12, 90, 10, 130)],
            "CB": [_opt(20, 20, 10, 90), _opt(21, 30, 10, 100)],
            "GK": [_opt(30, 5, 5, 80), _opt(31, 10, 5, 85)],
        }
        result = recommend(self.SLOTS, self.SHARES, 100, options)
        self.assertLessEqual(result.total_price, 100)
        by_slot = {p.slot: p.option.spid for p in result.picks}
        # ST 상한 60 → 11, CB 상한 30 → 21, GK 상한 10 → 31. 합 100 이라 남는 돈 없음.
        self.assertEqual(by_slot, {"ST": 11, "CB": 21, "GK": 31})

    def test_same_real_player_is_used_once(self):
        # 같은 pid(뒤 6자리) 를 가진 두 카드
        same_a = _opt(100_000_001, 10, 10, 120)
        same_b = _opt(200_000_001, 10, 10, 119)
        options = {
            "ST": [same_a, _opt(5, 10, 10, 90)],
            "CB": [same_b, _opt(6, 10, 10, 80)],
            "GK": [_opt(7, 1, 1, 70)],
        }
        result = recommend(self.SLOTS, self.SHARES, 1000, options)
        pids = [p.option.pid for p in result.picks]
        self.assertEqual(len(pids), len(set(pids)))

    def test_salary_cap_is_enforced(self):
        options = {
            "ST": [_opt(1, 10, 30, 120), _opt(2, 10, 10, 110)],
            "CB": [_opt(3, 10, 30, 100), _opt(4, 10, 10, 95)],
            "GK": [_opt(5, 1, 5, 80)],
        }
        result = recommend(self.SLOTS, self.SHARES, 1000, options, salary_cap=50)
        self.assertLessEqual(result.total_pay, 50)
        # ST 를 내리면 10 잃고 CB 를 내리면 5 잃는다 → CB 를 내린다.
        by_slot = {p.slot: p.option.spid for p in result.picks}
        self.assertEqual(by_slot["CB"], 4)
        self.assertEqual(by_slot["ST"], 1)

    def test_locked_slot_is_kept_and_counts_against_budget(self):
        locked = _opt(99, 80, 10, 140)
        options = {
            "ST": [_opt(1, 50, 10, 120)],
            "CB": [_opt(3, 30, 10, 100), _opt(4, 10, 10, 90)],
            "GK": [_opt(5, 5, 5, 80)],
        }
        result = recommend(self.SLOTS, self.SHARES, 100, options, locked={"ST": locked})
        by_slot = {p.slot: p for p in result.picks}
        self.assertTrue(by_slot["ST"].locked)
        self.assertEqual(by_slot["ST"].option, locked)
        self.assertLessEqual(result.total_price, 100)

    def test_infeasible_raises(self):
        options = {"ST": [_opt(1, 500, 10, 100)], "CB": [_opt(2, 500, 10, 90)], "GK": [_opt(3, 500, 5, 80)]}
        with self.assertRaises(InfeasibleSquad):
            recommend(self.SLOTS, self.SHARES, 100, options)


class CandidateRuleTest(unittest.TestCase):
    def test_bound_season_is_not_tradeable(self):
        self.assertFalse(is_tradeable_season("ICON TM(제한) (ICON The Moment Bound)"))
        self.assertTrue(is_tradeable_season("ICON TM (ICON The Moment)"))
        self.assertTrue(is_tradeable_season(None))

    def test_fits_slot_uses_position_family(self):
        self.assertTrue(fits_slot("RM", "LM"))          # 좌우는 가리지 않는다
        self.assertTrue(fits_slot("LS", "CF"))          # 공격수 계열
        self.assertTrue(fits_slot("LB", "CDM", ["RB"]))  # 부포지션으로 맞는다
        self.assertFalse(fits_slot("LB", "CDM", ["CM"]))
        self.assertFalse(fits_slot("RCB", "CDM"))

    def test_shares_hold_when_budget_grows(self):
        # 비중 큰 자리(ST)가 돈을 쓸 수 있는데 비중 작은 자리(CB)에 몰아주지 않는다.
        options = {
            "ST": [_opt(1, 10, 10, 100), _opt(2, 60, 10, 120), _opt(8, 600, 10, 130)],
            "CB": [_opt(3, 10, 10, 100), _opt(4, 30, 10, 110), _opt(5, 900, 10, 200)],
            "GK": [_opt(6, 1, 1, 80), _opt(7, 10, 1, 90)],
        }
        result = recommend(
            ("ST", "CB", "GK"), {"ST": 0.6, "CB": 0.3, "GK": 0.1}, 1000, options
        )
        by_slot = {p.slot: p.option.spid for p in result.picks}
        self.assertEqual(by_slot["ST"], 8)
        self.assertNotEqual(by_slot["CB"], 5)

    def test_salary_cut_spares_high_share_slot(self):
        # 같은 OVR 손실이면 비중 작은 자리(CB)부터 급여를 줄인다.
        options = {
            "ST": [_opt(1, 10, 30, 120), _opt(2, 10, 10, 110)],
            "CB": [_opt(3, 10, 30, 110), _opt(4, 10, 10, 100)],
            "GK": [_opt(5, 1, 5, 80)],
        }
        result = recommend(
            ("ST", "CB", "GK"), {"ST": 0.6, "CB": 0.3, "GK": 0.1}, 1000, options,
            salary_cap=50,
        )
        by_slot = {p.slot: p.option.spid for p in result.picks}
        self.assertEqual((by_slot["ST"], by_slot["CB"]), (1, 4))


class RankerSharesTest(unittest.TestCase):
    def test_shares_cover_formation_and_sum_to_one(self):
        for formation, slots in FORMATION_SLOTS.items():
            for budget in (1e9, 5e9, 2e10, 1e11):
                shares = slot_shares(formation, budget)
                self.assertEqual(set(shares), set(slots), formation)
                self.assertAlmostEqual(sum(shares.values()), 1.0)

    def test_budget_band_edges(self):
        self.assertEqual(budget_band(3_999_999_999), 0)
        self.assertEqual(budget_band(4e9), 1)
        self.assertEqual(budget_band(3e10), 3)


if __name__ == "__main__":
    unittest.main()
