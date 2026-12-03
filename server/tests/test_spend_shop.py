# -*- coding: utf-8 -*-
"""개봉 시뮬레이터 상점 목록과 확률 트리 카드 보강.

목록에는 앱이 실제로 열 수 있는 상품만 서야 한다(눌렀는데 못 여는 상품 금지).
카드 보강은 대량 바인드 규칙(배열은 문자열 하나)을 지켜야 한다.
"""
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from spend import events, prices, shop, sim
from players.crud import ENHANCEMENT_OVR_BONUS


def _row(**kw):
    base = dict(id=1, name="팩", fc_price=1900, cash_price=None, bundle_count=1, account_limit=None,
                ends_at=None, image_url=None, config=None, tree_rows=300, has_root=True)
    base.update(kw)
    return SimpleNamespace(**base)


class ShopShapeTest(unittest.TestCase):
    def test_drops_unopenable(self):
        rows = [
            _row(id=1),
            _row(id=2, has_root=False),  # 확률표 미수집
            _row(id=3, has_root=None),  # 하위 상자 조인 없음(bool_or NULL)
            _row(id=4, tree_rows=sim.MAX_ROWS + 1),  # 너무 큼
        ]
        self.assertEqual([p["id"] for p in shop.shape(rows)], [1])

    def test_fields(self):
        ends = datetime(2026, 10, 29, 0, 0, tzinfo=timezone.utc)
        with patch.object(shop, "season_image_url", side_effect=lambda u: u and "cdn:" + u):
            out = shop.shape([_row(ends_at=ends, image_url="https://ssl.nexon.com/p.png", account_limit=3)])[0]
        self.assertEqual(out["ends_at"], ends.isoformat())
        self.assertEqual(out["image_url"], "cdn:https://ssl.nexon.com/p.png")
        self.assertEqual(out["account_limit"], 3)
        self.assertNotIn("tree_rows", out)

    def test_no_image_stays_null(self):
        self.assertIsNone(shop.shape([_row()])[0]["image_url"])

    def test_cash_product_has_no_fc_price(self):
        # 출시본 앱은 fc_price 0 을 가격 없음으로 그린다. 새 앱은 cash_price 를 원으로 그린다.
        out = shop.shape([_row(fc_price=0, cash_price=200_000), _row(id=2)])
        self.assertEqual((out[0]["fc_price"], out[0]["cash_price"]), (0, 200_000))
        self.assertIsNone(out[1]["cash_price"])

    def test_exchange_offers_carry_box(self):
        # 앱 상점이 반달로 사는 칸(보름달·BP 2500만)을 세우도록 받는 상자 이름·그림을 싣는다.
        toad = {"exchange": [
            {"name": "두꺼비의 반달", "match": "두꺼비의 반달", "cost": 2, "sn": 25238},
            {"name": "두꺼비의 반달", "match": "두꺼비의 반달", "cost": 1, "sn": 25239},
        ]}
        boxes = {25238: SimpleNamespace(title="[반달 2개] 두꺼비의 보름달", image_url="https://x/m.png")}
        with patch.object(shop, "season_image_url", side_effect=lambda u: u and "cdn:" + u):
            out = shop.shape([_row(config=toad)], boxes)[0]["exchange"]
        self.assertEqual(out[0], {"name": "두꺼비의 반달", "match": "두꺼비의 반달", "cost": 2, "sn": 25238,
                                  "title": "[반달 2개] 두꺼비의 보름달", "image_url": "cdn:https://x/m.png"})
        self.assertEqual((out[1]["sn"], out[1]["title"], out[1]["image_url"]), (25239, None, None))
        self.assertEqual(shop.shape([_row()])[0]["exchange"], [])

    def test_shared_exchange_shows_once_under_smallest_product(self):
        # 흥부네 하우스 X 3(패키지, 상자 3)이 1개짜리보다 앞에 서도 박씨 교환 칸은 1개짜리 아래 한 번만.
        bak = {"name": "박씨", "match": "박씨", "cost": 2, "sn": 25489}
        rows = [
            _row(id=25, config={"exchange": [bak], "contents": [{"sn": 25488, "qty": 3}]}),
            _row(id=24, config={"exchange": [bak]}),
            _row(id=26, bundle_count=10, config={"exchange": [{**bak, "sn": 25490}]}),
        ]
        out = {p["id"]: [x["sn"] for x in p["exchange"]] for p in shop.shape(rows)}
        self.assertEqual(out, {25: [], 24: [25489], 26: [25490]})

    def test_exchange_boxes_bind_one_string(self):
        db = MagicMock()
        rows = [_row(config={"exchange": [{"name": "a", "match": "a", "cost": 1, "sn": 9},
                                          {"name": "a", "match": "a", "cost": 2, "sn": 3}]}), _row()]
        db.execute.return_value = [SimpleNamespace(sn=3, title="t", image_url=None)]
        self.assertEqual(list(shop._exchange_boxes(db, rows)), [3])
        self.assertEqual(db.execute.call_args[0][1], {"sns": shop.pg_array_literal([3, 9])})
        self.assertEqual(shop._exchange_boxes(MagicMock(), [_row()]), {})


class CardDetailsTest(unittest.TestCase):
    def test_enriches_with_one_string_bind(self):
        db = MagicMock()
        db.execute.return_value = [
            SimpleNamespace(spid=101, main_ovr=110, main_position="ST", season_img=None),
        ]
        rows = [
            {"kind": "card", "spid": 101, "strong": 8, "name": "A"},
            {"kind": "card", "spid": None, "strong": 5, "name": "이름만"},
        ]
        which = prices.PriceBasis(prices.BASIS_LATEST, None)
        with patch.object(sim.prices, "prices_for", return_value={(101, 8): 2_800_000_000}):
            sim._card_details(db, rows, which)
        self.assertEqual(rows[0]["price"], 2_800_000_000)
        self.assertEqual(rows[0]["ovr"], 110 + ENHANCEMENT_OVR_BONUS[8])
        self.assertEqual(rows[0]["position"], "ST")
        self.assertNotIn("price", rows[1])
        params = db.execute.call_args.args[1]
        self.assertEqual(params["spids"], '{"101"}')

    def test_unknown_price_is_null(self):
        db = MagicMock()
        db.execute.return_value = []
        rows = [{"kind": "card", "spid": 7, "strong": 1}]
        with patch.object(sim.prices, "prices_for", return_value={}):
            sim._card_details(db, rows, prices.PriceBasis(prices.BASIS_LATEST, None))
        self.assertIsNone(rows[0]["price"])
        self.assertNotIn("ovr", rows[0])

    def test_ovr_bonus(self):
        self.assertIsNone(sim._ovr(None, 5))
        self.assertEqual(sim._ovr(100, 1), 100)


class EventListTest(unittest.TestCase):
    CONFIG = {"exchange": [{"sn": 30001}, {"sn": 30002}]}
    PRODUCTS = [{"id": 1, "sn": 30000}, {"id": 2, "sn": 30000}, {"id": 3, "sn": None}]

    def setUp(self):
        events.clear_cache()

    def test_roots_are_products_and_rewards(self):
        self.assertEqual(events.roots("crystal_shop", self.CONFIG, self.PRODUCTS), [30000, 30001, 30002])

    def test_openable_checks_every_root(self):
        event = {"kind": "crystal_shop", "config": self.CONFIG, "products": self.PRODUCTS}
        with patch.object(events.sim, "blockers", return_value=[]) as blockers:
            self.assertTrue(events.openable(MagicMock(), event))
        self.assertEqual(blockers.call_args.args[1], [30000, 30001, 30002])
        # 교환 보상 하나라도 준비 전이면 회차 통째로 막는다.
        with patch.object(events.sim, "blockers", return_value=["30002: 순위 카드 없음"]):
            self.assertFalse(events.openable(MagicMock(), event))

    def test_list_drops_unopenable_events(self):
        loaded = [
            {"id": 1, "kind": "crystal_shop", "config": self.CONFIG, "products": self.PRODUCTS},
            {"id": 2, "kind": "crystal_shop", "config": self.CONFIG, "products": self.PRODUCTS},
        ]
        with patch.object(events, "_load", return_value=loaded),                 patch.object(events, "openable", side_effect=[True, False]):
            self.assertEqual([e["id"] for e in events.events(MagicMock())["events"]], [1])

    def test_shop_hides_variants(self):
        self.assertIn("sim_visible", shop._LIST_SQL)
        self.assertIn("p.sim_visible", events._products_sql(events._LIVE, preview=False))

    def test_forest_binds_roots_as_one_string(self):
        db = MagicMock()
        db.execute.return_value.all.return_value = []
        with patch.object(sim.prices, "basis", return_value=prices.PriceBasis(prices.BASIS_LATEST, None)),                 patch.object(sim.prices, "prices_for", return_value={}):
            out = sim.forest(db, [30002, 30000, 30002])
        self.assertEqual(db.execute.call_args_list[0].args[1], {"roots": '{"30000","30002"}'})
        self.assertEqual(out["tables"], {})


class BlockersTest(unittest.TestCase):
    """준비 판정: 하위 상자 끝까지 한 곳이라도 걸리면 뿌리 전체를 막는다."""

    def _db(self, reached, pool_rules=()):
        db = MagicMock()
        first, second = MagicMock(), MagicMock()
        first.all.return_value = [SimpleNamespace(sn=sn, table_kind=k, row_count=n) for sn, k, n in reached]
        second.__iter__.return_value = iter([SimpleNamespace(sn=sn, codes=c) for sn, c in pool_rules])
        db.execute.side_effect = [first, second]
        return db

    def _run(self, db, priced):
        with patch.object(sim.prices, "basis", return_value=prices.PriceBasis(prices.BASIS_LATEST, None)),                 patch.object(sim.prices, "priced_pool_counts", return_value=priced) as counts:
            return sim.blockers(db, [100]), counts

    def test_ready_when_every_pool_ranked(self):
        db = self._db([(100, "box", 3), (200, "top_price", 50)], [(200, [])])
        out, counts = self._run(db, {200: 50})
        self.assertEqual(out, [])
        self.assertEqual(counts.call_args.args[1], {200: 50})
        self.assertEqual(db.execute.call_args_list[0].args[1], {"roots": '{"100"}'})

    def test_unranked_sub_pool_blocks_root(self):
        db = self._db([(100, "box", 3), (200, "top_price", 50)], [(200, [])])
        self.assertEqual(self._run(db, {200: 49})[0], ["200: 순위 카드 없음"])  # 시세 있는 카드가 TOP N 미만
        db = self._db([(100, "box", 3), (200, "top_price", 50)], [])
        self.assertEqual(self._run(db, {})[0], ["200: 순위 카드 없음"])  # 풀 자체가 없음

    def test_unknown_class_blocks_even_if_ranked(self):
        db = self._db([(100, "box", 3), (200, "top_price", 50)], [(200, ["26TOTS"])])
        out, _ = self._run(db, {200: 50})
        self.assertEqual(len(out), 1)
        self.assertIn("26TOTS", out[0])

    def test_missing_sub_table_and_size(self):
        db = MagicMock()
        db.execute.return_value.all.return_value = [
            SimpleNamespace(sn=100, table_kind="box", row_count=sim.MAX_ROWS + 1),
            SimpleNamespace(sn=300, table_kind=None, row_count=None),
        ]
        out = sim.blockers(db, [100])
        self.assertEqual(out, ["300: 확률표 수집 전", "구성이 너무 큼"])

    def test_no_roots(self):
        self.assertTrue(sim.blockers(MagicMock(), []))


class ReadyMemoTest(unittest.TestCase):
    def test_basis_once_and_pool_counted_once(self):
        memo = sim.ReadyMemo()
        which = prices.PriceBasis(prices.BASIS_LATEST, None)
        with patch.object(sim.prices, "basis", return_value=which) as basis,                 patch.object(sim.prices, "priced_pool_counts", side_effect=[{1: 10}, {3: 7}]) as counts:
            self.assertEqual(memo.priced_counts(MagicMock(), {1: 10, 2: 5}), {1: 10, 2: 0})
            self.assertEqual(memo.priced_counts(MagicMock(), {1: 10, 3: 7}), {1: 10, 3: 7})
        self.assertEqual(basis.call_count, 1)
        self.assertEqual([c.args[1] for c in counts.call_args_list], [{1: 10, 2: 5}, {3: 7}])


class BasisCacheTest(unittest.TestCase):
    def setUp(self):
        prices.clear_basis_cache()

    tearDown = setUp

    def test_reads_once_within_ttl(self):
        db = MagicMock()
        db.execute.return_value.scalar.side_effect = [None, datetime(2026, 10, 25).date()]
        first = prices.basis(db)
        self.assertEqual(first.kind, prices.BASIS_LATEST)
        self.assertIs(prices.basis(db), first)
        self.assertEqual(db.execute.call_count, 2)  # snapshot max + latest max, 한 번씩만

    def test_stale_value_returned_while_refreshing_behind(self):
        old = prices.PriceBasis(prices.BASIS_LATEST, None)
        new = prices.PriceBasis(prices.BASIS_OPENING, datetime(2026, 10, 25).date())
        with patch.object(prices, "_read_basis", return_value=old):
            prices.basis(MagicMock())
        prices._basis_cache["at"] = 0.0  # 만료
        with patch.object(prices, "_read_basis", return_value=new),                 patch.object(prices.threading, "Thread") as thread:
            self.assertIs(prices.basis(MagicMock()), old)  # 기다리지 않고 아는 값
            self.assertIs(prices.basis(MagicMock()), old)
        self.assertEqual(thread.call_count, 1)  # 갱신은 한 번만 띄운다


class PricedPoolCountsTest(unittest.TestCase):
    def test_counts_in_db_with_one_string_bind(self):
        db = MagicMock()
        db.execute.return_value = [SimpleNamespace(sn=200, n=48)]
        which = prices.PriceBasis(prices.BASIS_LATEST, None)
        self.assertEqual(prices.priced_pool_counts(db, {200: 50, 100: 5}, which), {200: 48})
        self.assertEqual(db.execute.call_args.args[1], {"sns": "{100,200}", "needs": "{5,50}"})
        self.assertIn("LIMIT w.need", str(db.execute.call_args.args[0]))  # TOP N 까지만 센다
        sql = str(db.execute.call_args.args[0])
        self.assertIn("player_price_strongs", sql)
        self.assertIn("r.prices[g.strong] > 0", sql)  # 0 은 거래 불가 — 시세 없는 카드로 둔다
        self.assertEqual(prices.priced_pool_counts(MagicMock(), {}, which), {})


class ShopListTest(unittest.TestCase):
    def setUp(self):
        shop.clear_cache()

    def test_hides_products_not_ready(self):
        db = MagicMock()
        db.execute.return_value.all.return_value = [_row(id=1, sn=100), _row(id=2, sn=200)]
        with patch.object(shop.sim, "blockers", side_effect=lambda _db, roots, _memo: ["x"] if roots == [200] else []):
            out = shop.products(db)
        self.assertEqual([p["id"] for p in out["products"]], [1])

    def test_exchange_box_must_be_ready_too(self):
        # 재료 교환으로 여는 상자(반달 2개 → 보름달)가 준비 전이면 상품째 숨긴다.
        db = MagicMock()
        toad = {"exchange": [{"name": "반달", "match": "두꺼비의 반달", "cost": 2, "sn": 25238}]}
        db.execute.return_value.all.return_value = [_row(id=1, sn=100), _row(id=2, sn=25237, config=toad)]
        seen = []

        def blockers(_db, roots, _memo):
            seen.append(roots)
            return ["x"] if 25238 in roots else []

        with patch.object(shop.sim, "blockers", side_effect=blockers):
            out = shop.products(db)
        self.assertEqual(seen, [[100], [25237, 25238]])
        self.assertEqual([p["id"] for p in out["products"]], [1])

    def test_tree_carries_exchange_boxes(self):
        with patch.object(sim, "forest", return_value={"tables": {}}) as forest:
            out = sim.tree(MagicMock(), 25237, [25238])
        self.assertEqual(out["root"], 25237)
        self.assertEqual(forest.call_args.args[1], [25237, 25238])

    def test_package_contents_must_be_ready_too(self):
        # 10~11강 확정 패키지 = 상자 1 + 26UP Top Price 1435 3. 선수팩 명단이 없으면 상품째 숨긴다.
        package = {"contents": [{"sn": 25484, "qty": 1}, {"sn": 25458, "qty": 3}]}
        self.assertEqual(shop.roots(25484, package), [25484, 25458])
        self.assertEqual(shop.roots(25484, {"exchange": []}), [25484])


class PackageTreeTest(unittest.TestCase):
    PRODUCT = {
        "id": 21, "name": "[확정 에디션] [26UP 11강 기회] 10~11강 확정 패키지", "sn": 25484,
        "image_url": "https://fco.dn.nexoncdn.co.kr/p.png",
        "config": {"contents": [{"sn": 25484, "qty": 1}, {"sn": 25458, "qty": 3}]},
    }

    def test_package_root_gives_every_content(self):
        # 출시본 앱이 그대로 열도록 '모두 획득' 표 하나를 뿌리로 세운다. 구성품마다 하위 상자 행.
        # 넥슨 확률표 sn 과 겹치지 않게 음수 sn.
        tables = {"25484": {}, "25458": {}}
        with patch.object(sim, "forest", return_value={"tables": dict(tables)}) as forest, \
                patch.object(sim, "season_image_url", side_effect=lambda u: u and "cdn:" + u):
            out = sim.product_tree(MagicMock(), self.PRODUCT)
        self.assertEqual(forest.call_args.args[1], [25484, 25458])
        self.assertEqual(out["root"], -21)
        root = out["tables"]["-21"]
        self.assertEqual(root["draw_mode"], "all")
        self.assertEqual((root["title"], root["image_url"]), (self.PRODUCT["name"], "cdn:https://fco.dn.nexoncdn.co.kr/p.png"))
        self.assertEqual(root["rows"], [
            {"p": "1", "kind": "sub_pack", "qty": 1, "sub": 25484},
            {"p": "1", "kind": "sub_pack", "qty": 3, "sub": 25458},
        ])

    def test_plain_product_keeps_its_table_as_root(self):
        product = {"id": 24, "name": "흥부네", "sn": 25488, "image_url": None,
                   "config": {"exchange": [{"name": "박씨", "match": "박씨", "cost": 2, "sn": 25489}]}}
        with patch.object(sim, "forest", return_value={"tables": {}}) as forest:
            out = sim.product_tree(MagicMock(), product)
        self.assertEqual(out["root"], 25488)
        self.assertEqual(forest.call_args.args[1], [25488, 25489])
        self.assertIsNone(sim.package_table(product))


if __name__ == "__main__":
    unittest.main()
