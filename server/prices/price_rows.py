# prices/price_rows.py
"""카드당 한 행(player_price_strongs)을 (spid, strong, price, price_date) 행으로 펼친다.

검색 쿼리는 원래 강화단계마다 한 행인 표를 조인했다. 같은 모양의 서브쿼리를 주면
조인·필터·정렬·커서 코드를 그대로 쓸 수 있다. 강화단계 범위는 바인드 값이라
범위가 달라도 SQL 텍스트가 같다(pg_stat_statements 텍스트 비대 방지, CLAUDE.md).
"""
from __future__ import annotations

from sqlalchemy import SmallInteger, cast, func, select, true

from prices.models import PlayerPriceStrongs

STRONG_LEVELS = 13


def price_rows(lo: int, hi: int):
    """lo~hi 강화단계 중 시세가 있는 (spid, strong) 만 담은 서브쿼리.

    단일 강화단계면 lo == hi 로 부른다. 플래너가 서브쿼리를 풀어 spid 조인에
    기본키를 탄다.
    """
    # render_derived: "AS levels(strong)" 로 열 이름을 붙인다(안 붙이면 열 이름이 levels 가 된다).
    levels = func.generate_series(lo, hi).table_valued("strong").render_derived(name="levels")
    price = PlayerPriceStrongs.prices[levels.c.strong]
    return (
        select(
            PlayerPriceStrongs.spid.label("spid"),
            cast(levels.c.strong, SmallInteger).label("strong"),
            price.label("price"),
            PlayerPriceStrongs.price_dates[levels.c.strong].label("price_date"),
        )
        .select_from(PlayerPriceStrongs)
        .join(levels, true())
        .where(price.isnot(None))
        .subquery("price_rows")
    )
