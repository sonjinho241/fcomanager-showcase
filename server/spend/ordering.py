# spend/ordering.py
"""상점 상품 진열 순서. 콘솔 목록·앱 상점·앱 회차 상품이 모두 이 순서를 따른다.

운영자가 콘솔에서 끌어 놓은 상품은 sort_order 1, 2, 3… 을 받는다. 손대지 않은 상품(새 상품 포함)은
0 이라 끌어 놓은 상품보다 위에 서고, 그들끼리는 출시일(시작 시각의 한국 날짜) 최신순, 같은 날이면
비싼 순이다. 그래서 새로 나온 상품은 따로 옮기지 않아도 맨 위에 선다.
캐시 상품과 FC 상품은 캐시(원)로 맞춰 비교한다 — 넥슨 FC 충전이 100 FC = 1,000 캐시다.
"""
from __future__ import annotations


def product_order_sql(alias: str) -> str:
    a = alias
    return (
        f"{a}.sort_order, ({a}.starts_at AT TIME ZONE 'Asia/Seoul')::date DESC NULLS LAST, "
        f"coalesce({a}.cash_price, {a}.fc_price * 10) DESC, {a}.id DESC"
    )
