# spend/sim.py
"""개봉 시뮬레이터용 확률 트리. 앱이 이걸 받아 기기에서 추첨한다(서버는 뽑지 않는다).

상품의 확률표에서 하위 상자를 따라 닿는 표 전부와, Top Price 표마다 시세 순위 카드 목록을
내려준다. 시세는 prices.py(개봉일 기준가가 있으면 그것, 없으면 앱 최신 시세). 모의라서 운영자 확정 전 초안 풀도 쓰고,
초안을 쓴 풀은 pool_drafts 에 적어 앱이 "후보 확정 전" 이라고 표시하게 한다.
순위를 못 매기는 풀은 null 이고 앱은 "TOP k 위" 로만 표시한다.

개봉 무대가 실제 카드처럼 그리도록 카드에는 강화 반영 OVR·포지션·시세·시즌 그림을 붙인다.
상품·하위 상자 그림은 운영자가 넣은 넥슨 원본 URL 을 응답 때 CDN 으로 감싼다.

패키지(상자 + 선수팩 N개)는 넥슨 확률표가 없다. 구성품 전부를 주는 '모두 획득' 표를 가상으로
세워 뿌리로 내린다 — 출시본 앱도 그 표를 열면 구성품이 아이템으로 나와 하나씩 연다.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from sqlalchemy import text
from sqlalchemy.orm import Session

from database import PLAYER_SCHEMA, SPEND_SCHEMA, pg_array_literal
from players.crud import ENHANCEMENT_OVR_BONUS
from players.season_image import season_image_url

from . import prices
from .config import product_content_sns, product_exchange_sns

S = f'"{SPEND_SCHEMA}"'
P = f'"{PLAYER_SCHEMA}"'

# 한 상품 트리의 행 상한. 지금 판매 상품은 수천 행이다. 수만 행짜리(최종 OVR 전체 팩)는
# 앱이 받아 들고 있기엔 무거워 시뮬레이터 대상에서 뺀다.
MAX_ROWS = 40_000

_TREE_SQL = (
    "WITH RECURSIVE reach(sn) AS ("
    "  SELECT unnest(CAST(:roots AS integer[])) "
    f"  UNION SELECT r.sub_sn FROM {S}.prob_row r JOIN reach ON r.sn = reach.sn "
    "    WHERE r.sub_sn IS NOT NULL) "
)


class TooLarge(Exception):
    pass


_READY_SQL = (
    _TREE_SQL + f"SELECT reach.sn, t.table_kind, t.row_count FROM reach "
    f"LEFT JOIN {S}.prob_table t ON t.sn = reach.sn"
)


class ReadyMemo:
    """목록 한 번 동안 상품·회차가 함께 쓰는 값. 시세 기준일(115만 행 max)과 풀별 시세 카드
    수를 한 번씩만 읽는다 — 상품마다 다시 읽으면 캐시 빈 목록이 수 초 걸린다."""

    def __init__(self) -> None:
        self.which: Optional[prices.PriceBasis] = None
        self.priced: Dict[int, int] = {}

    def priced_counts(self, db: Session, needs: Dict[int, int]) -> Dict[int, int]:
        """풀별 시세 카드 수(TOP N 까지만 센 값)."""
        if self.which is None:
            self.which = prices.basis(db)
        todo = {sn: n for sn, n in needs.items() if sn not in self.priced}
        if todo:
            got = prices.priced_pool_counts(db, todo, self.which)
            self.priced.update({sn: got.get(sn, 0) for sn in todo})
        return {sn: self.priced[sn] for sn in needs}


def blockers(db: Session, roots: List[int], memo: Optional[ReadyMemo] = None) -> List[str]:
    """뿌리에서 닿는 표 전부가 앱에 낼 준비가 됐는지. 빈 목록이면 준비 완료.

    하위 상자를 끝까지 따라가 한 곳이라도 걸리면 뿌리 전체(상품·회차 통째)를 막는다
    (2026-10-25 사용자 결정). 앱에 "TOP k 위" 처럼 선수 없는 칸이 절대 나오면 안 된다:
    - 닿는 확률표가 하나라도 수집 전이면 막는다.
    - Top Price 표는 순위 카드가 다 채워져야 한다(풀 없음·시세 부족이면 막는다).
    - 풀 조건의 클래스가 아직 DB 에 없으면(신규 시즌 선수 수집 전) 명단이 빠진 채라 막는다.
    여러 뿌리를 연달아 볼 때는 memo 하나를 넘겨 기준일·시세 카드 수를 나눠 쓴다.
    """
    if not roots:
        return ["뿌리 없음"]
    reached = db.execute(
        text(_READY_SQL), {"roots": pg_array_literal(sorted(set(int(r) for r in roots)))}
    ).all()
    out = [f"{int(r.sn)}: 확률표 수집 전" for r in reached if r.table_kind is None]
    if sum(int(r.row_count or 0) for r in reached) > MAX_ROWS:
        out.append("구성이 너무 큼")
    top_n = {int(r.sn): int(r.row_count) for r in reached if r.table_kind == "top_price"}
    if not top_n:
        return out
    sns = pg_array_literal(sorted(top_n))
    for r in db.execute(text(
        f"SELECT sn, rule->'unresolved_codes' AS codes FROM {S}.pack_pool "
        "WHERE sn = ANY(CAST(:sns AS integer[])) AND pool_key = ''"
    ), {"sns": sns}):
        if r.codes:
            out.append(f"{int(r.sn)}: DB 에 없는 클래스 {r.codes}")
    # _ranked_pools 와 같은 조건(시세 있는 카드가 TOP N 이상)을 DB 에서 센다.
    priced = (memo or ReadyMemo()).priced_counts(db, top_n)
    out.extend(f"{sn}: 순위 카드 없음" for sn, need in sorted(top_n.items()) if priced.get(sn, 0) < need)
    return out


def product_root(db: Session, product_id: int) -> Optional[Dict[str, Any]]:
    row = db.execute(text(
        f"SELECT id, name, sn, fc_price, cash_price, bundle_count, product_kind, image_url, config FROM {S}.product "
        "WHERE id = :id AND is_active"
    ), {"id": product_id}).first()
    return dict(row._mapping) if row else None


def _ovr(main_ovr: Optional[int], strong: int) -> Optional[int]:
    """강화 반영 OVR(검색 필터와 같은 표)."""
    if main_ovr is None:
        return None
    return int(main_ovr) + ENHANCEMENT_OVR_BONUS.get(strong, 0)


def _card_details(db: Session, rows: List[Dict[str, Any]], which: prices.PriceBasis) -> None:
    """선수 명시 카드 행에 시세·시즌 그림·OVR·포지션을 붙인다(제자리 수정).
    크롤러가 이름으로 spid 를 못 찾은 행은 그대로 둔다 — 앱은 이름만 그린다."""
    cards = [r for r in rows if r.get("spid") is not None and r.get("strong") is not None]
    if not cards:
        return
    spids = sorted({int(r["spid"]) for r in cards})
    info = {
        int(i.spid): i
        for i in db.execute(text(
            "SELECT p.spid, p.main_ovr, p.main_position, sd.season_img "
            f"FROM {P}.players p LEFT JOIN {P}.seasonid sd ON sd.season_id = p.season_id "
            "WHERE p.spid = ANY(CAST(:spids AS bigint[]))"
        ), {"spids": pg_array_literal(spids)})
    }
    price = prices.prices_for(db, [(r["spid"], r["strong"]) for r in cards], which)
    for r in cards:
        spid, strong = int(r["spid"]), int(r["strong"])
        p = info.get(spid)
        r["price"] = price.get((spid, strong))
        if p is not None:
            r["season_img"] = season_image_url(p.season_img)
            r["ovr"] = _ovr(p.main_ovr, strong)
            r["position"] = p.main_position


def _ranked_pools(
    db: Session, pool_sns: List[int], top_n: Dict[int, int], which: prices.PriceBasis
) -> Tuple[Dict[str, Any], List[str]]:
    """풀 × 시세로 순위 카드 목록. 확정된 풀이 없으면 크롤러 초안을 쓴다(모의라서 —
    기댓값은 확정 풀만 쓴다). 순위를 매길 카드에 시세가 하나라도 비면 그 풀은 null.

    반환: (풀 키 → 순위 카드 | None, 초안을 쓴 풀 키 목록)
    """
    out: Dict[str, Any] = {f"{sn}:": None for sn in pool_sns}
    if not pool_sns:
        return out, []
    rows = db.execute(text(
        "SELECT c.sn, c.spid, c.strong, pp.confirmed_at IS NOT NULL AS confirmed, "
        "p.name, p.main_ovr, p.main_position, sd.class_name, sd.season_img "
        f"FROM {S}.pack_pool_card c "
        f"JOIN {S}.pack_pool pp ON pp.sn = c.sn AND pp.pool_key = c.pool_key "
        f"LEFT JOIN {P}.players p ON p.spid = c.spid "
        f"LEFT JOIN {P}.seasonid sd ON sd.season_id = p.season_id "
        "WHERE c.sn = ANY(CAST(:sns AS integer[])) AND c.pool_key = ''"
    ), {"sns": "{" + ",".join(map(str, pool_sns)) + "}"}).all()
    price = prices.prices_for(db, [(r.spid, r.strong) for r in rows], which)
    by_sn: Dict[int, List[Any]] = {}
    for r in rows:
        by_sn.setdefault(int(r.sn), []).append(r)
    drafts: List[str] = []
    for sn, cards in by_sn.items():
        # 시세 없는 카드(거래 불가)는 순위에서 뺀다. 넥슨도 기준가가 없는 카드는 순위를
        # 매길 수 없다. 남은 카드가 TOP N 보다 적으면 k 위를 정할 수 없어 null.
        priced = [c for c in cards if (int(c.spid), int(c.strong)) in price]
        need = top_n.get(sn, len(priced))
        if len(priced) < need:
            continue
        priced.sort(key=lambda c: (-price[(int(c.spid), int(c.strong))], int(c.spid), int(c.strong)))
        if not cards[0].confirmed:
            drafts.append(f"{sn}:")
        out[f"{sn}:"] = [
            {
                "spid": int(c.spid), "strong": int(c.strong),
                "price": price[(int(c.spid), int(c.strong))],
                "name": c.name, "class_code": (c.class_name or "").split(" (")[0] or None,
                "season_img": season_image_url(c.season_img),
                "ovr": _ovr(c.main_ovr, int(c.strong)),
                "position": c.main_position,
            }
            for c in priced[:need]
        ]
    return out, drafts


def tree(db: Session, root_sn: int, extra_roots: Sequence[int] = ()) -> Dict[str, Any]:
    """상품 하나(선수팩)의 트리. [extra_roots] 는 재료 교환으로 여는 상자(같은 트리에 싣는다)."""
    return {"root": root_sn, **forest(db, [root_sn, *extra_roots])}


def package_sn(product_id: int) -> int:
    """패키지 가상 표의 sn. 넥슨 확률표 sn(양수)과 겹치지 않게 상품 id 를 음수로 쓴다."""
    return -int(product_id)


def package_table(product: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """구성품이 있는 상품의 가상 '모두 획득' 표. 구성품마다 하위 상자(sub_pack) 행 하나.
    구성품이 없으면 None."""
    contents = (product.get("config") or {}).get("contents") or []
    if not contents:
        return None
    rows = [{"p": "1", "kind": "sub_pack", "qty": int(c["qty"]), "sub": int(c["sn"])} for c in contents]
    return {
        "title": product["name"], "draw_mode": "all",
        "image_url": season_image_url(product.get("image_url")), "rows": rows,
    }


def product_tree(db: Session, product: Dict[str, Any]) -> Dict[str, Any]:
    """상점 상품 하나의 트리: 상품 확률표 + 재료 교환 상자 + 패키지 구성품.
    패키지면 가상 표를 뿌리로 세운다(구성품 표는 forest 가 함께 싣는다)."""
    config = product.get("config") or {}
    extra = [*product_exchange_sns(config), *product_content_sns(config)]
    data = tree(db, int(product["sn"]), [sn for sn in extra if sn != int(product["sn"])])
    package = package_table(product)
    if package is not None:
        data["root"] = package_sn(product["id"])
        data["tables"][str(data["root"])] = package
    return data


def forest(db: Session, roots: List[int]) -> Dict[str, Any]:
    """여러 뿌리에서 닿는 표 전부를 한 트리로. 이벤트 회차는 재화 상자·교환 보상·판 칸 보상을
    한 번에 받는다(같은 하위 상자를 여러 번 내려보내지 않는다). 없는 sn 은 그냥 빠진다."""
    tables = db.execute(text(
        _TREE_SQL + f"SELECT t.sn, t.title, t.draw_mode, t.table_kind, t.row_count, t.image_url FROM reach "
        f"JOIN {S}.prob_table t ON t.sn = reach.sn"
    ), {"roots": pg_array_literal(sorted(set(int(r) for r in roots)))}).all()
    if sum(int(t.row_count) for t in tables) > MAX_ROWS:
        raise TooLarge()
    sns = [int(t.sn) for t in tables]
    rows_by: Dict[int, List[Dict[str, Any]]] = {sn: [] for sn in sns}
    if sns:
        for r in db.execute(text(
            "SELECT sn, raw_item, probability, quantity, row_kind, season_code, player_name, "
            f"spid, strong, pool_key, top_rank, sub_sn, bp_amount FROM {S}.prob_row "
            "WHERE sn = ANY(CAST(:sns AS integer[])) ORDER BY sn, row_no"
        ), {"sns": "{" + ",".join(map(str, sns)) + "}"}):
            row: Dict[str, Any] = {
                # 확률은 문자열로 넘긴다(앱이 추첨용으로만 실수 변환).
                "p": format(r.probability, "f"), "kind": r.row_kind, "qty": int(r.quantity),
            }
            if r.row_kind == "card":
                row.update(spid=r.spid, strong=r.strong, name=r.player_name, class_code=r.season_code)
            elif r.row_kind == "top_rank":
                row.update(rank=int(r.top_rank), pool=f"{r.sn}:{r.pool_key or ''}")
            elif r.row_kind == "sub_pack":
                row.update(sub=int(r.sub_sn))
            elif r.row_kind == "bp":
                row.update(bp=int(r.bp_amount))
            else:
                row.update(label=r.raw_item)
            rows_by[int(r.sn)].append(row)

    pool_sns = [int(t.sn) for t in tables if t.table_kind == "top_price"]
    top_n = {sn: len(rows_by[sn]) for sn in pool_sns}
    which = prices.basis(db)
    _card_details(db, [r for rows in rows_by.values() for r in rows if r["kind"] == "card"], which)
    pools, drafts = _ranked_pools(db, pool_sns, top_n, which)
    return {
        "price_basis": which.kind,
        "price_date": which.as_of.isoformat() if which.as_of else None,
        "pool_drafts": drafts,
        "tables": {
            str(t.sn): {
                "title": t.title, "draw_mode": t.draw_mode,
                "image_url": season_image_url(t.image_url), "rows": rows_by[int(t.sn)],
            }
            for t in tables
        },
        "pools": pools,
    }
