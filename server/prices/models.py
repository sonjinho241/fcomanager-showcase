# prices/models.py
from sqlalchemy import BigInteger, CheckConstraint, Column, Date, DateTime, SmallInteger
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.sql import func

from database import Base, PLAYER_SCHEMA


# -----------------------------
# PlayerPriceCache 테이블 (실시간 프록시용 게으른 캐시)
# -----------------------------
# 시세는 DB 에 영구 누적하지 않는다. 넥슨이 호출 시 365일치를 실시간으로 주므로,
# 앱에서 조회된 (spid, 강화단계) 만 이 테이블에 캐싱한다.
#  - payload: [{"date": "2026-06-22", "price": 1230000}, ...] (최근→과거)
#  - fetched_at: 마지막으로 넥슨에서 받아온 시각. TTL 안이면 재호출 없이 이 값을 반환.
# 실제로 조회된 선수만, 강화단계당 몇 KB 만 쌓이므로 무료 한도 안에서 충분하다.
class PlayerPriceCache(Base):
    __tablename__ = "player_price_cache"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    spid = Column(BigInteger, primary_key=True)
    strong = Column(SmallInteger, primary_key=True)
    payload = Column(JSONB, nullable=False)
    fetched_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


# -----------------------------
# PlayerPriceStrongs 테이블 (상세필터 검색·개봉 시뮬레이터용 "최신값만" 시세)
# -----------------------------
# 전체 시세 히스토리(87,673명×13강×매일 ≈ 27GB)는 무료 티어에 못 담으므로,
# 카드(spid)당 강화 1~13단계의 "가장 최근 값"만 한 행에 배열로 저장한다.
# 2026-10-27 까지는 (spid, strong) 마다 한 행(player_price_latest, 115만 행·159MB)이었다.
# 행마다 붙는 고정 비용이 값보다 커서 카드당 한 행으로 바꿔 22MB 가 됐다.
#  - prices[k]: k강의 넥슨 "현재가"(2시간 주기로 갱신되는 기준가). 넥슨이 빈 값을 주는
#    (거래 불가) 카드만 일별 추이의 마지막 칸으로 폴백한다. NULL = 시세 없음.
#  - price_dates[k]: 그 값을 수집한 날짜(KST). 폴백한 경우에만 넥슨 추이의 날짜다.
#    ⚠️ 조건부 업서트(prices 가 같으면 UPDATE 스킵) 때문에 값이 안 바뀌면 이 날짜도 멈춘다 —
#    "마지막 확인일"이 아니라 "마지막으로 price 가 바뀐 날"로 읽어야 한다.
# 배열은 1부터 센다(prices[1] = 1강). 읽기는 prices/price_rows.py 의 행 펼치기를 쓴다.
# 갱신은 외부 레포 fco-price-crawler 가 매시 조금씩 한다(2026-10-30~). 최근 조회·서버 스쿼드·
# 팩 후보 카드(hot)는 24시간, 나머지는 168시간에 한 바퀴라 카드마다 값의 신선도가 다르다.
class PlayerPriceStrongs(Base):
    __tablename__ = "player_price_strongs"
    __table_args__ = (
        CheckConstraint(
            "cardinality(prices) = 13 AND cardinality(price_dates) = 13",
            name="ck_player_price_strongs_len",
        ),
        {"schema": PLAYER_SCHEMA},
    )

    spid = Column(BigInteger, primary_key=True)
    prices = Column(ARRAY(BigInteger), nullable=False)
    price_dates = Column(ARRAY(Date), nullable=False)
