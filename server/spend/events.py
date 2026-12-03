# spend/events.py
"""이벤트 회차(열쇠상점·SSS절구·크리스탈 상점·범용 flow) 공개 목록과 회차 트리.

- 회차는 spend.event 중 회차 종류만, 시작했고 켜진 것만 낸다. 종료일이 지나도
  운영자가 끄거나 지우기 전까지 남는다(2026-10-26 사용자 결정). 상품은 그 회차에 묶인
  것 중 켜져 있고 시뮬레이터 노출(sim_visible)인 것만.
- 앱이 눌렀는데 못 여는 회차를 만들지 않는다: 재화 상자·교환 보상·판 칸 보상에서 닿는 표가
  전부 수집돼 있고, 트리가 sim.MAX_ROWS 이하이고, Top Price 순위 카드가 다 채워진 회차만
  목록에 선다(sim.blockers). 한 곳이라도 걸리면 회차 통째로 숨긴다(2026-10-25 사용자 결정).
- 미리보기 회차(is_preview)는 일반 목록에 안 나간다. 운영자 계정으로 로그인한
  앱은 미리보기 목록을 받는다: 켜진 회차 전부(미리보기·시작 전 포함)에 preview 표시와, 공개하면
  숨겨질 이유(blockers)를 붙인다. 출시 전에 폰에서 시험하는 길이다(2026-10-26).
- flow 회차는 상품 없이 config 만으로 선다. config 속 그림 주소도 CDN 으로 감싼다.
- 회차 트리는 그 뿌리 전부를 한 트리로 내려준다(sim.forest). 추첨은 앱이 한다.
- 프로세스 메모리에 10분 캐시한다. 만료되면 아는 값을 바로 주고 뒤에서 새로 만든다
  (stale_cache.py). 운영자 콘솔이 쓰면 비운다 — 그 직후 한 번은 직접 만든다.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from database import SPEND_SCHEMA, pg_array_literal
from players.season_image import season_image_url

from . import sim
from .config import EVENT_KINDS, has_script, reward_sns
from .ordering import product_order_sql
from .stale_cache import StaleCache

S = f'"{SPEND_SCHEMA}"'
CACHE_SECONDS = 600

_KIND = "e.is_active AND e.event_kind = ANY(CAST(:kinds AS text[]))"
_LIVE = f"{_KIND} AND NOT e.is_preview AND e.starts_at <= now()"
_KINDS = {"kinds": pg_array_literal(list(EVENT_KINDS))}


def _events_sql(where: str) -> str:
    return (
        "SELECT e.id, e.title, e.event_kind, e.config, e.image_url, "
        "  (e.is_preview OR e.starts_at > now()) AS preview, "
        # 종료일이 지나도 운영자가 끄기 전까지 낸다. 지난 마감일은 앱에 'N/N까지'로 남지 않게 비운다.
        "  CASE WHEN e.ends_at > now() THEN e.ends_at END AS ends_at "
        f"FROM {S}.event e WHERE {where} ORDER BY e.sort_order, e.ends_at, e.id"
    )


def _products_sql(where: str, preview: bool) -> str:
    # 미리보기는 상품 시작 시각도 기다리지 않는다(시작 전 회차를 미리 열어 본다).
    started = "" if preview else "AND (p.starts_at IS NULL OR p.starts_at <= now()) "
    return (
        "SELECT p.id, p.event_id, p.name, p.product_kind, p.sn, p.bundle_count, p.image_url, "
        "  CASE WHEN p.ends_at > now() THEN p.ends_at END AS ends_at "
        f"FROM {S}.product p JOIN {S}.event e ON e.id = p.event_id "
        f"WHERE {where} AND p.is_active AND p.sim_visible "
        f"{started}"
        f"ORDER BY {product_order_sql('p')}"
    )


def clear_cache() -> None:
    _cache.clear()
    _preview_cache.clear()


def roots(kind: str, config: Dict[str, Any], products: List[Dict[str, Any]]) -> List[int]:
    """회차 트리의 뿌리: 상품이 여는 표(재화 상자) + 교환 보상 + 판 칸 보상(+ flow 뽑기·사다리 표)."""
    sns = {int(p["sn"]) for p in products if p.get("sn") is not None}
    sns.update(reward_sns(kind, config))
    return sorted(sns)


def openable(db: Session, event: Dict[str, Any], memo: Optional[sim.ReadyMemo] = None) -> bool:
    return not _blockers(db, event, memo)


def blockers(db: Session, event: Dict[str, Any]) -> List[str]:
    """회차가 공개 목록에서 숨겨질 이유. 비어 있으면 준비 완료."""
    return _blockers(db, event)


# script 게임은 규칙이 스킨에 있어 스킨 없이는 못 연다(docs/web-skin-script-plan.md).
NO_SKIN = "script 게임에 연결된 스킨이 없습니다"


def _blockers(db: Session, event: Dict[str, Any], memo: Optional[sim.ReadyMemo] = None) -> List[str]:
    if has_script(event["kind"], event["config"]) and not event["config"].get("skin"):
        return [NO_SKIN]
    sns = roots(event["kind"], event["config"], event["products"])
    if not sns and event["kind"] == "flow":
        return []  # 확률표 없이 재화만 도는 flow(ring 뽑기 + 재화 교환)는 열 수 있다
    return sim.blockers(db, sns, memo)


def _product(p) -> Dict[str, Any]:
    return {
        "id": int(p.id),
        "name": p.name,
        "kind": p.product_kind,
        "sn": p.sn,
        "bundle_count": int(p.bundle_count),
        "ends_at": p.ends_at.isoformat() if p.ends_at else None,
        "image_url": season_image_url(p.image_url),
    }


def _app_config(kind: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """앱에 내보낼 config. flow 는 참여권·교환 그림 주소를 CDN 으로 감싼다(넥슨 원본은 일부 망에서 막힌다)."""
    if kind != "flow":
        return config
    out = copy.deepcopy(config)
    packs = [p for t in out.get("tickets", []) for p in t.get("packs") or []]
    for row in [*out.get("tickets", []), *packs, *out.get("exchange", [])]:
        if row.get("image_url"):
            row["image_url"] = season_image_url(row["image_url"])
    return out


def _load(db: Session, preview: bool = False) -> List[Dict[str, Any]]:
    """켜진 회차 + 상품. 열 수 있는지는 아직 따지지 않는다. [preview] 면 미리보기·시작 전 회차까지."""
    where = _KIND if preview else _LIVE
    by_event: Dict[int, List[Dict[str, Any]]] = {}
    for p in db.execute(text(_products_sql(where, preview)), _KINDS):
        by_event.setdefault(int(p.event_id), []).append(_product(p))
    out = []
    for e in db.execute(text(_events_sql(where)), _KINDS):
        products = by_event.get(int(e.id), [])
        # flow 는 참여권을 config 로 팔아 상품이 없어도 된다.
        if not products and e.event_kind != "flow":
            continue
        row = {
            "id": int(e.id),
            "title": e.title,
            "kind": e.event_kind,
            "ends_at": e.ends_at.isoformat() if e.ends_at else None,
            "image_url": season_image_url(e.image_url),
            "config": _app_config(e.event_kind, e.config or {}),
            "products": products,
        }
        if preview:
            row["preview"] = bool(e.preview)
        out.append(row)
    return out


def events(db: Session) -> Dict[str, Any]:
    return _cache.get(db)


def preview_events(db: Session) -> Dict[str, Any]:
    """운영자 앱 목록: 켜진 회차 전부. 공개 목록에서 숨겨질 회차는 blockers 에 이유를 적는다."""
    return _preview_cache.get(db)


def _build(db: Session) -> Dict[str, Any]:
    memo = sim.ReadyMemo()
    return {"events": [e for e in _load(db) if openable(db, e, memo)]}


def _build_preview(db: Session) -> Dict[str, Any]:
    memo = sim.ReadyMemo()
    out = []
    for e in _load(db, preview=True):
        blockers = _blockers(db, e, memo)
        if blockers:
            e["blockers"] = blockers[:5]
        out.append(e)
    return {"events": out}


_cache = StaleCache("events", CACHE_SECONDS, _build)
_preview_cache = StaleCache("events-preview", CACHE_SECONDS, _build_preview)


def live_event(db: Session, event_id: int, preview: bool = False) -> Optional[Dict[str, Any]]:
    return next((e for e in _load(db, preview) if e["id"] == event_id), None)


def event_tree(db: Session, event: Dict[str, Any]) -> Dict[str, Any]:
    """회차 하나의 트리. 너무 크면 sim.TooLarge."""
    data = sim.forest(db, roots(event["kind"], event["config"], event["products"]))
    return {"event": event, **data}
