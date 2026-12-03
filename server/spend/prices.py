# spend/prices.py
"""현질 도우미가 카드 순위·값에 쓰는 시세. 기댓값과 개봉 시뮬레이터가 같은 것을 쓴다.

넥슨 Top Price 팩은 "개봉일 0~1시 기준가" 순위로 카드를 정한다.
- opening: spend.price_snapshot 에 개봉일 기준가가 모였으면 그 가장 최근 날짜 한 벌.
- latest : 아직 없으면 앱 검색 시세(player.player_price_strongs, 넥슨 현재가를 매시 조금씩
  수집). 콘솔 상품에서 닿는 후보 카드는 24시간에 한 번 새로 받는다(나머지 카드는 7일에 한 번).
  0~1시 값이 아니므로 앱은 "최신 시세 기준" 이라고 표시한다(2026-10-13 사용자 결정).
source='midnight' 행은 0단계 검증용 표본이라 어느 쪽에도 쓰지 않는다.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
from datetime import date
from typing import Dict, Iterable, Optional, Tuple

from sqlalchemy import text
from sqlalchemy.orm import Session

from database import PLAYER_SCHEMA, SPEND_SCHEMA

S = f'"{SPEND_SCHEMA}"'
P = f'"{PLAYER_SCHEMA}"'

BASIS_OPENING = "opening"
BASIS_LATEST = "latest"

Card = Tuple[int, int]


@dataclass(frozen=True)
class PriceBasis:
    kind: str
    as_of: Optional[date]


# 기준일은 하루 한 번 바뀐다. 시세 표 전체의 max(price_date) 는 전체 스캔이라(강화단계마다
# 한 행이던 2026-10-25 에는 115만 행, DB 에서 평균 1.5초·최대 9초) 목록·트리가 그만큼 느렸다.
# 인스턴스마다 기억하고, 10분이 지나면 아는 값을 바로 돌려주며 뒤에서 새로 읽는다
# (appconfig/store_version 과 같은 방식). 인스턴스의 첫 호출만 기다린다.
BASIS_CACHE_SECONDS = 600
_basis_lock = threading.Lock()
_basis_cache: Dict[str, object] = {"at": 0.0, "value": None, "refreshing": False}


def clear_basis_cache() -> None:
    with _basis_lock:
        _basis_cache.update(at=0.0, value=None, refreshing=False)


def basis(db: Session) -> PriceBasis:
    with _basis_lock:
        value = _basis_cache["value"]
        stale = time.monotonic() - float(_basis_cache["at"]) >= BASIS_CACHE_SECONDS  # type: ignore[arg-type]
        refresh = value is not None and stale and not _basis_cache["refreshing"]
        if refresh:
            _basis_cache["refreshing"] = True
    if value is None:
        value = _read_basis(db)
        with _basis_lock:
            _basis_cache.update(at=time.monotonic(), value=value)
        return value
    if refresh:
        threading.Thread(target=_refresh_basis, name="spend-price-basis", daemon=True).start()
    return value  # type: ignore[return-value]


def _refresh_basis() -> None:
    from database import SessionLocal  # 요청 세션과 따로 연다(요청이 끝나면 닫히므로)

    db = SessionLocal()
    try:
        value = _read_basis(db)
        with _basis_lock:
            _basis_cache.update(at=time.monotonic(), value=value)
    except Exception:  # noqa: BLE001 - 실패하면 아는 값을 계속 쓰고 다음 호출이 다시 시도한다
        pass
    finally:
        db.close()
        with _basis_lock:
            _basis_cache["refreshing"] = False


def _read_basis(db: Session) -> PriceBasis:
    opening = db.execute(text(
        f"SELECT max(price_date) FROM {S}.price_snapshot WHERE source <> 'midnight'"
    )).scalar()
    if opening is not None:
        return PriceBasis(BASIS_OPENING, opening)
    latest = db.execute(text(
        f"SELECT max(d) FROM {P}.player_price_strongs r CROSS JOIN unnest(r.price_dates) AS d"
    )).scalar()
    return PriceBasis(BASIS_LATEST, latest)


def _source(which: PriceBasis) -> Tuple[str, Dict[str, object]]:
    """시세 원천 서브쿼리와 바인드 값. 0 은 거래 불가 — 값이 없는 카드로 둔다(0 으로 두면 순위가 틀린다)."""
    if which.kind == BASIS_OPENING:
        return (
            f"SELECT spid, strong, price FROM {S}.price_snapshot "
            "WHERE price_date = :d AND source <> 'midnight'",
            {"d": which.as_of},
        )
    # 카드당 한 행(강화 1~13단계 배열)을 (spid, strong, price) 행으로 펼친다.
    return (
        "SELECT r.spid, CAST(g.strong AS smallint) AS strong, r.prices[g.strong] AS price "
        f"FROM {P}.player_price_strongs r CROSS JOIN generate_series(1, 13) AS g(strong) "
        "WHERE r.prices[g.strong] > 0",
        {},
    )


def priced_pool_counts(db: Session, needs: Dict[int, int], which: PriceBasis) -> Dict[int, int]:
    """Top Price 풀(pool_key '')마다 시세가 있는 카드 수를 **TOP N 까지만** 센다. 순위를 매길 수
    있는지(시세 있는 카드 ≥ TOP N)만 보면 되므로 N 장을 찾는 즉시 멈춘다 — 후보가 1만 장 넘는
    풀을 끝까지 세면 목록이 수 초 걸리고 DB 읽기도 그만큼 는다. 돌려주는 값은 min(시세 카드 수, N)."""
    wanted = sorted((int(sn), int(n)) for sn, n in needs.items())
    if not wanted:
        return {}
    source, params = _source(which)
    rows = db.execute(text(
        "SELECT w.sn, (SELECT count(*) FROM ("
        f"  SELECT 1 FROM {S}.pack_pool_card c "
        f"  JOIN ({source}) s ON s.spid = c.spid AND s.strong = c.strong "
        "  WHERE c.sn = w.sn AND c.pool_key = '' LIMIT w.need) q) AS n "
        "FROM unnest(CAST(:sns AS integer[]), CAST(:needs AS integer[])) AS w(sn, need)"
    ), {
        "sns": "{" + ",".join(str(sn) for sn, _ in wanted) + "}",
        "needs": "{" + ",".join(str(n) for _, n in wanted) + "}",
        **params,
    })
    return {int(r.sn): int(r.n) for r in rows}


def prices_for(db: Session, cards: Iterable[Card], which: PriceBasis) -> Dict[Card, int]:
    """필요한 카드의 시세만 읽는다. 카드 목록은 JSON 문자열 하나로 바인드한다
    (파이썬 리스트 바인드 금지 — pg_stat_statements 텍스트 비대, CLAUDE.md)."""
    wanted = sorted({(int(s), int(g)) for s, g in cards})
    if not wanted:
        return {}
    payload = json.dumps(wanted)
    source, params = _source(which)
    rows = db.execute(text(
        "SELECT s.spid, s.strong, s.price "
        "FROM jsonb_array_elements(CAST(:cards AS jsonb)) AS e "
        f"JOIN ({source}) s ON s.spid = (e->>0)::bigint AND s.strong = (e->>1)::smallint"
    ), {"cards": payload, **params})
    return {(int(r.spid), int(r.strong)): int(r.price) for r in rows}
