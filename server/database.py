"""SQLAlchemy 엔진·세션과 대량 쿼리 바인드 헬퍼.

운영 DB 는 트랜잭션 모드 커넥션 풀러 뒤에 있다. 인스턴스 수 × 풀 크기가 풀러 상한을
넘지 않게 풀을 작게 두고, 죽은 커넥션은 pre_ping 으로, 오래된 커넥션은 recycle 로
걸러낸다. connect_timeout 은 DB 가 응답하지 않을 때 요청 스레드가 묶이지 않게 한다.
(배경: docs/incidents/01-pooler-client-limit.md, 03-db-outage.md)
"""
import os

from sqlalchemy import Integer, String, cast, create_engine, func, literal
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import declarative_base, sessionmaker

SQLALCHEMY_DATABASE_URL = (os.getenv("DATABASE_URL") or "postgresql://localhost/fcomanager").replace(
    "postgres://", "postgresql://", 1
)

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    pool_size=5,
    max_overflow=5,
    pool_timeout=30,
    pool_recycle=1800,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

APP_USER_SCHEMA = "app_user"
COMMUNITY_SCHEMA = "community"
PLAYER_SCHEMA = "player"
REVIEW_SCHEMA = "review"
REPORT_SCHEMA = "report"
SPEND_SCHEMA = "spend"

def pg_array_literal(values) -> str:
    """리스트를 Postgres 배열 리터럴 문자열('{...}') 하나로 직렬화한다.

    대량 행을 한 문장으로 쓸 때는 UNNEST(배열) + 이 함수로 만든 문자열을 바인드해야
    한다. 파이썬 리스트를 그대로 바인드하면 psycopg2 가 ARRAY[v1, v2, ...] 로
    인라인해 원소 수만큼 상수가 생기고, pg_stat_statements 에 배치 크기별 별개
    엔트리가 쌓여 쿼리 텍스트가 수십 MB 로 부푼다 → DB 제공사 모니터링이 그걸 읽을
    때마다 대용량 temp 파일을 쓰며 Disk IO 예산을 태운다(2026-07 두 차례 사고 원인).
    문자열 하나로 넘기면 상수는 항상 1개($1)다.

    모든 원소를 "..." 로 감싸므로 숫자/불리언/날짜/JSON 문자열 어느 타입 배열로도
    캐스팅된다. None 은 NULL.
    """
    parts = []
    for v in values:
        if v is None:
            parts.append("NULL")
        else:
            s = str(v).replace("\\", "\\\\").replace('"', '\\"')
            parts.append('"' + s + '"')
    return "{" + ",".join(parts) + "}"


def any_of(column, values, element_type=Integer):
    """`column = ANY(:배열)` 조건. `column.in_(values)` 대신 쓴다.

    `.in_(목록)` 은 원소 수만큼 자리표시자가 늘어 목록 길이마다 pg_stat_statements 에
    별개 엔트리가 생긴다(2026-11-13 재부팅 5시간 만에 230개 중 59개가 이런 변종, 최대
    841개짜리 5KB). 배열 리터럴 문자열 하나로 바인드하면 텍스트가 항상 한 가지다.

    문자열로 바인드한 뒤 SQL 에서 캐스팅해야 한다 — 파이썬 str 을 그대로 배열 타입에
    넣으면 드라이버가 한 글자씩 풀어 죽는다(players.crud.spid_in_array 주석 참고).
    빈 목록이면 아무 행도 맞지 않는다(`.in_([])` 와 같다).
    """
    return column == func.any(
        cast(literal(pg_array_literal(values), String), ARRAY(element_type))
    )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
