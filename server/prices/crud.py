# prices/crud.py
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from database import PLAYER_SCHEMA, pg_array_literal
from prices.models import PlayerPriceCache


def get_cache(db: Session, spid: int, strong: int) -> Optional[PlayerPriceCache]:
    """캐시된 (spid, strong) 시세를 반환. 없으면 None."""
    return db.get(PlayerPriceCache, (spid, strong))


def set_cache(db: Session, spid: int, strong: int, payload: List[dict]) -> None:
    """넥슨에서 새로 받은 시세를 캐시에 upsert (있으면 갱신, 없으면 추가)."""
    stmt = insert(PlayerPriceCache).values(
        spid=spid, strong=strong, payload=payload, fetched_at=func.now()
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["spid", "strong"],
        set_={"payload": stmt.excluded.payload, "fetched_at": func.now()},
    )
    db.execute(stmt)
    db.commit()


# 배치 행 수와 무관하게 SQL 텍스트가 항상 같아야 한다. insert().values(rows) 는
# 행 수만큼 placeholder 가 늘어나 배치 크기별로 pg_stat_statements 에 "서로 다른
# 쿼리"로 등록됐고(수천 엔트리 × 최대 17KB 텍스트), DB 제공사 모니터링이
# pg_stat_statements 를 읽을 때마다 그 텍스트 전체(~66MB)가 temp 파일로 쏟아져
# Disk IO 예산을 태웠다(2026-07 재발 원인). UNNEST(배열) 은 항상 한 가지 텍스트.
# ⚠️ 단, 배열을 파이썬 리스트로 바인드하면 psycopg2 가 ARRAY[...] 로 인라인해
# 같은 문제가 재발한다(2026-07-13) → 반드시 pg_array_literal() 문자열로 넘길 것.
# 카드당 한 행(player_price_strongs)에 강화단계별 값을 끼워 넣는다. 들어온 (spid, strong) 만
# 바꾸고 나머지 단계는 기존 값을 둔다(넥슨 호출이 실패한 단계는 None 이 아니라 아예 안 온다).
# 날짜는 값이 실제로 바뀐 단계만 새 날짜로 바뀐다. 배열 전체가 같으면 UPDATE 를 건너뛴다.
_UPSERT_LATEST_SQL = text(f"""
    WITH incoming AS (
        SELECT * FROM unnest(
            CAST(:spids AS bigint[]),
            CAST(:strongs AS smallint[]),
            CAST(:prices AS bigint[]),
            CAST(:price_dates AS date[])
        ) AS u(spid, strong, price, price_date)
    ),
    merged AS (
        SELECT
            k.spid,
            array_agg(COALESCE(i.price, o.prices[g.strong]) ORDER BY g.strong) AS prices,
            array_agg(
                CASE WHEN i.price IS NOT NULL AND i.price IS DISTINCT FROM o.prices[g.strong]
                     THEN i.price_date ELSE o.price_dates[g.strong] END
                ORDER BY g.strong
            ) AS price_dates
        FROM (SELECT DISTINCT spid FROM incoming) k
        CROSS JOIN generate_series(1, 13) AS g(strong)
        LEFT JOIN incoming i ON i.spid = k.spid AND i.strong = g.strong
        LEFT JOIN {PLAYER_SCHEMA}.player_price_strongs o ON o.spid = k.spid
        GROUP BY k.spid
    )
    INSERT INTO {PLAYER_SCHEMA}.player_price_strongs (spid, prices, price_dates)
    SELECT spid, prices, price_dates FROM merged
    ON CONFLICT (spid) DO UPDATE SET
        prices = EXCLUDED.prices,
        price_dates = EXCLUDED.price_dates
    WHERE player_price_strongs.prices IS DISTINCT FROM EXCLUDED.prices
""")


def bulk_upsert_latest(db: Session, rows: List[dict]) -> int:
    """배치가 받아온 최신 시세들을 player_price_strongs 에 한 번에 upsert.

    ⚠️ 운영 갱신은 이 함수가 아니라 별도 크롤러 레포
    (GitHub Actions, 매시 두 묶음)의 동일 로직 복사본이 수행한다. 이 함수와 그 레포의
    crawler_job.bulk_upsert_latest 는 **같은 동작(no-op skip + UNNEST 고정 텍스트 포함)을
    유지**해야 한다. 한쪽만 고치면 운영 Disk IO 동작이 어긋난다.
    (DEPLOYMENT.md "Player Price Latest" 참고.)

    rows: [{"spid": int, "strong": int, "price": int, "price_date": date|None}, ...]
    한 (spid, strong) 는 한 번만 담는다(중복이면 배열 길이 CHECK 에 걸린다).
    그 카드 행의 해당 단계 값·날짜를 갱신한다.
    단, 카드의 가격 배열이 기존과 같으면 UPDATE 를 건너뛴다(조건부 업서트).
    값이 안 바뀐 행까지 무조건 쓰면 dead tuple + WAL 이 매일 쌓여 Disk IO
    예산을 갉아먹기 때문. 이 때문에 price_dates 의 의미는 "마지막 확인일"이
    아니라 "마지막으로 price 가 바뀐 날"이 된다.

    ⚠️ 2026-09-28 부터 price 가 일별 추이 마지막 칸이 아니라 넥슨 "현재가"다.
    현재가는 2시간마다 움직이므로 하루 1회만 바뀌던 예전보다 **값이 바뀌는 행이
    늘어난다** = 이 조건부 업서트를 통과하는 행이 늘고 dead tuple/WAL 도 는다.
    거래가 없는 대다수 선수는 여전히 스킵되지만, 배포 후 DB 제공사 Disk IO 를
    확인할 것. 2026-10-30 부터 대부분의 카드는 7일에 한 번만 받는다.
    멱등(idempotent)하므로 배치가 중간에 죽어도 다시 돌리면 이어서 채워진다.
    반환값: 시도한 행 수(실제 갱신된 행 수와 다를 수 있음).
    """
    if not rows:
        return 0

    db.execute(
        _UPSERT_LATEST_SQL,
        {
            "spids": pg_array_literal(r["spid"] for r in rows),
            "strongs": pg_array_literal(r["strong"] for r in rows),
            "prices": pg_array_literal(r["price"] for r in rows),
            "price_dates": pg_array_literal(r["price_date"] for r in rows),
        },
    )
    db.commit()
    return len(rows)
