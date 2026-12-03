# spend/shop.py
"""개봉 시뮬레이터 상점 목록. 지금 판매 중인 선수팩만, 앱이 열어 볼 수 있는 것만 낸다.

- 확률표가 아직 수집되지 않았거나 트리가 너무 큰 상품(sim.MAX_ROWS 초과)은 뺀다.
  목록에 보이는데 눌렀을 때 못 여는 상품을 만들지 않는다.
- 하위 상자까지 따라가 Top Price 순위 카드가 다 채워진 상품만 낸다(sim.blockers).
  선수 명단 수집 전인 팩이 "TOP k 위" 로 열리면 안 된다.
- 열쇠 상자·절구·크리스탈은 회차 목록(events.py)으로 따로 낸다.
- 재료 교환(반달 2개 → 보름달 등)으로 받는 상자도 이름·그림과 함께 상품에 실어, 앱 상점이
  개봉권 없이 재료로 사는 칸을 세운다.
- 패키지 구성품(상자 + 선수팩 N개)도 준비가 끝나야 상품을 낸다. 구성품 트리는 sim.product_tree.
- 캐시(원)로 파는 상품은 fc_price 가 0 이고 cash_price 에 값이 있다. 출시본 앱(1.5.2 이하)은
  fc_price 0 을 가격 없음으로 그린다.
- 시뮬레이터 노출을 끈 상품(내용물이 같은 할인·묶음 변형)은 뺀다.
- 상품 그림은 넥슨 원본 URL 을 저장하고, 응답 때만 CDN 주소로 감싼다(시즌 이미지와 같은 규칙).
- 프로세스 메모리에 10분 캐시한다. 만료되면 아는 값을 바로 주고 뒤에서 새로 만든다
  (stale_cache.py). 운영자 콘솔이 쓰면 비운다 — 그 직후 한 번은 직접 만든다.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from database import SPEND_SCHEMA, pg_array_literal
from players.season_image import season_image_url

from . import sim
from .config import product_content_sns, product_exchange_sns
from .ordering import product_order_sql
from .sim import MAX_ROWS
from .stale_cache import StaleCache

S = f'"{SPEND_SCHEMA}"'
CACHE_SECONDS = 600

_LIST_SQL = (
    "WITH RECURSIVE live AS ("
    f"  SELECT id, name, sn, fc_price, cash_price, bundle_count, account_limit, image_url, sort_order, starts_at, "
    "  config, "
    # 종료일이 지나도 운영자가 끄기 전까지 판다. 지난 마감일은 앱에 'N/N까지'로 남지 않게 비운다.
    "  CASE WHEN ends_at > now() THEN ends_at END AS ends_at "
    f"  FROM {S}.product "
    "  WHERE is_active AND sim_visible AND product_kind = 'pack' AND sn IS NOT NULL "
    "  AND (starts_at IS NULL OR starts_at <= now())), "
    "reach(pid, sn) AS ("
    "  SELECT id, sn FROM live "
    f"  UNION SELECT reach.pid, r.sub_sn FROM {S}.prob_row r JOIN reach ON r.sn = reach.sn "
    "    WHERE r.sub_sn IS NOT NULL) "
    "SELECT l.id, l.sn, l.name, l.fc_price, l.cash_price, l.bundle_count, l.account_limit, l.ends_at, "
    "  l.image_url, l.config, "
    "  coalesce(sum(t.row_count), 0) AS tree_rows, bool_or(t.sn = l.sn) AS has_root "
    "FROM live l "
    "LEFT JOIN reach ON reach.pid = l.id "
    f"LEFT JOIN {S}.prob_table t ON t.sn = reach.sn "
    "GROUP BY l.id, l.sn, l.name, l.fc_price, l.cash_price, l.bundle_count, l.account_limit, l.ends_at, "
    "  l.image_url, l.sort_order, l.starts_at, l.config "
    f"ORDER BY {product_order_sql('l')}"
)

def clear_cache() -> None:
    _cache.clear()


def roots(sn: int, config: Optional[Dict[str, Any]]) -> List[int]:
    """선수팩이 여는 표: 상품 확률표 + 재료 교환으로 여는 상자 + 패키지 구성품.
    하나라도 준비 전이면 상품째 숨긴다."""
    extra = [x for x in product_content_sns(config) if x != int(sn)]
    return [int(sn), *product_exchange_sns(config), *extra]


def _box_count(r) -> int:
    """상품 하나를 사면 받는 상자 수. 패키지는 구성품 개수 합, 아니면 묶음 개수."""
    contents = (r.config or {}).get("contents") or []
    return sum(int(c.get("qty", 1)) for c in contents) if contents else int(r.bundle_count)


def _offer_owners(rows) -> Dict[tuple, int]:
    """같은 재료 교환(재료 match + 받는 상자 sn)을 여러 상품이 가지면 앱 상점에 칸이 겹친다.
    칸은 상자 수가 가장 적은 상품(같으면 진열 순서상 앞) 하나 아래에만 세운다. 재료 규칙은
    상품 트리(/spend/sim)에 그대로 남아 묶음 상품에서 나온 재료도 그 칸에서 쓴다."""
    owners: Dict[tuple, Any] = {}
    for r in rows:
        for x in (r.config or {}).get("exchange", []):
            key = (x["match"], int(x["sn"]))
            if key not in owners or _box_count(r) < _box_count(owners[key]):
                owners[key] = r
    return {k: int(r.id) for k, r in owners.items()}


def shape(rows, boxes: Optional[Dict[int, Any]] = None) -> List[Dict[str, Any]]:
    """DB 행 → 앱 응답. 못 여는 상품은 뺀다. [boxes] 는 교환 상자 sn → (title, image_url)."""
    boxes = boxes or {}
    rows = [r for r in rows if r.has_root and int(r.tree_rows) <= MAX_ROWS]
    owners = _offer_owners(rows)
    out = []
    for r in rows:
        exchange = [
            x for x in (r.config or {}).get("exchange", [])
            if owners.get((x["match"], int(x["sn"]))) == int(r.id)
        ]
        out.append({
            "id": int(r.id),
            "name": r.name,
            "fc_price": int(r.fc_price),
            "cash_price": int(r.cash_price) if r.cash_price is not None else None,
            "bundle_count": int(r.bundle_count),
            "account_limit": r.account_limit,
            "ends_at": r.ends_at.isoformat() if r.ends_at else None,
            "image_url": season_image_url(r.image_url),
            "exchange": [_offer(x, boxes.get(int(x["sn"]))) for x in exchange],
        })
    return out


def _offer(x: Dict[str, Any], box) -> Dict[str, Any]:
    """재료 교환 한 줄: 재료 이름·개수와 받는 상자의 이름·그림."""
    return {
        "name": x["name"],
        "match": x["match"],
        "cost": int(x["cost"]),
        "sn": int(x["sn"]),
        "title": box.title if box else None,
        "image_url": season_image_url(box.image_url) if box else None,
    }


def _exchange_boxes(db: Session, rows) -> Dict[int, Any]:
    sns = sorted({sn for r in rows for sn in product_exchange_sns(r.config)})
    if not sns:
        return {}
    return {int(b.sn): b for b in db.execute(text(
        f"SELECT sn, title, image_url FROM {S}.prob_table WHERE sn = ANY(CAST(:sns AS integer[]))"
    ), {"sns": pg_array_literal(sns)})}


def products(db: Session) -> Dict[str, Any]:
    return _cache.get(db)


def _build(db: Session) -> Dict[str, Any]:
    memo = sim.ReadyMemo()
    rows = [r for r in db.execute(text(_LIST_SQL)).all() if not sim.blockers(db, roots(r.sn, r.config), memo)]
    return {"products": shape(rows, _exchange_boxes(db, rows))}


_cache = StaleCache("products", CACHE_SECONDS, _build)
