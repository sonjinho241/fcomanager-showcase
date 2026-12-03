# squads/models.py
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from database import APP_USER_SCHEMA, Base

from .policy import MAX_SQUADS_PER_USER


def app_user_fk(table: str, column: str = "id") -> str:
    return f"{APP_USER_SCHEMA}.{table}.{column}"


# -----------------------------
# Squad 테이블 (계정에 저장하는 팀 시뮬 스쿼드)
# -----------------------------
# 멤버를 자식 테이블로 쪼개지 않고 JSONB 한 컬럼에 담는다. 이 데이터는 언제나 팀
# 통째로 읽고 쓰며, 서버가 "이 선수가 들어간 팀"처럼 멤버 단위로 질의할 일이 없다.
# 정규화하면 자리 이동 한 번에 최대 38행을 지웠다 다시 넣게 된다.
class Squad(Base):
    __tablename__ = "squads"

    id = Column(BigInteger, primary_key=True)

    user_id = Column(
        Integer,
        ForeignKey(app_user_fk("users"), ondelete="CASCADE"),
        nullable=False,
    )

    # 기기에서 만든 SimTeam.id. 서버가 id 를 새로 매기면 같은 팀이 기기마다 다른
    # 것으로 보이므로, 동기화의 기준 키는 끝까지 기기가 정한 이 값이다.
    client_id = Column(String(64), nullable=False)

    name = Column(String(30), nullable=False)
    crest_club_id = Column(Integer)
    # 구단이 아닌 팀컬러(단일 시즌 팀)를 로고로 고른 경우의 player.team_colors.id.
    # crest_club_id 와 둘 중 하나만 채워진다.
    crest_team_color_id = Column(Integer)

    # 목록 순서. 사용자가 정한 자리를 그대로 보존한다.
    sort_order = Column(SmallInteger, nullable=False, server_default=text("0"))

    # 피치의 빈 자리(점선 카드) 배치. {"placeholders": {"CB": null, ...}}
    formation = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    # 선수 참조 배열. squads/policy.normalize_members 가 정하는 형식이다.
    members = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))

    # 마지막으로 계산한 구단가치(BP). 시세를 다시 불러오기 전까지 이 값을 먼저
    # 보여주므로, 새 기기에서 복원했을 때 0 이 잠깐 스치지 않는다.
    # 선수 한 명이 수십억 BP 가 될 수 있어 BIGINT 다.
    cached_value = Column(BigInteger, nullable=False, server_default=text("0"))

    # 낙관적 동시성 토큰. 클라이언트가 보낸 base_revision 과 다르면 409 로 되돌린다.
    revision = Column(Integer, nullable=False, server_default=text("1"))

    updated_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # 소프트 삭제(툼스톤). 다른 기기가 "지워졌다"를 알아야 하므로 행을 바로 지우지
    # 않는다. crud.purge_expired_tombstones 가 오래된 것을 정리한다.
    deleted_at = Column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_squads_user_client"),
        # 자리 번호를 0..19 로 못박아, 애플리케이션 검사가 새더라도 계정당 스쿼드가
        # 상한을 넘을 수 없게 한다.
        CheckConstraint(
            f"sort_order >= 0 AND sort_order < {MAX_SQUADS_PER_USER}",
            name="ck_squads_sort_order",
        ),
        # 델타 동기화(GET /squads?since=)가 타는 경로.
        Index("ix_squads_user_updated", "user_id", "updated_at"),
        {"schema": APP_USER_SCHEMA},
    )
