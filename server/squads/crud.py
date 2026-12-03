# squads/crud.py
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from . import models, policy

# 툼스톤 보존 기간. 이 기간 안에 한 번도 켜지지 않은 기기는 삭제를 놓치지만, 그때는
# 어차피 전체 동기화(since 없는 GET)로 서버 목록을 그대로 받는다.
TOMBSTONE_TTL = timedelta(days=90)

# pg_advisory_xact_lock 의 classid. 다른 기능이 같은 (classid, objid) 를 쓰지 않도록
# 이 모듈 전용 숫자를 하나 박아 둔다.
_ADVISORY_LOCK_CLASS = 7301


def lock_user_squads(db: Session, user_id: int) -> None:
    """같은 계정의 스쿼드 쓰기를 직렬화한다.

    두 기기가 동시에 "새 팀"을 올리면 개수 검사와 INSERT 사이에서 상한을 넘길 수
    있다. 트랜잭션 스코프 advisory lock 이라 커밋/롤백과 함께 풀린다 — 세션 단위
    잠금은 트랜잭션 모드 풀러에서 커넥션을 돌려쓰므로 쓰면 안 된다.
    """
    db.execute(
        text("SELECT pg_advisory_xact_lock(:class_id, :user_id)"),
        {"class_id": _ADVISORY_LOCK_CLASS, "user_id": int(user_id)},
    )


def count_live_squads(db: Session, user_id: int) -> int:
    return (
        db.query(models.Squad)
        .filter(
            models.Squad.user_id == user_id,
            models.Squad.deleted_at.is_(None),
        )
        .count()
    )


def get_squad(db: Session, user_id: int, client_id: str) -> Optional[models.Squad]:
    """삭제된 것까지 포함해 가져온다. 재생성이 같은 행을 되살려야 하기 때문이다."""
    return (
        db.query(models.Squad)
        .filter(
            models.Squad.user_id == user_id,
            models.Squad.client_id == client_id,
        )
        .one_or_none()
    )


def list_squads(
    db: Session, user_id: int, since: Optional[datetime] = None
) -> tuple[list[models.Squad], list[str]]:
    """(살아 있는 스쿼드, 삭제된 client_id) 를 돌려준다.

    [since] 를 주면 그 이후에 바뀐 것만 고른다(델타 동기화). since 가 없으면 전체
    목록이고, 이때 툼스톤은 의미가 없으므로 비운다 — 클라이언트는 받은 목록을
    그대로 정본으로 삼으면 된다.
    """
    query = db.query(models.Squad).filter(models.Squad.user_id == user_id)
    if since is not None:
        query = query.filter(models.Squad.updated_at > since)

    rows = query.order_by(models.Squad.sort_order, models.Squad.id).all()

    live = [row for row in rows if row.deleted_at is None]
    deleted = (
        [row.client_id for row in rows if row.deleted_at is not None]
        if since is not None
        else []
    )
    return live, deleted


def _next_sort_order(db: Session, user_id: int) -> int:
    """비어 있는 가장 앞자리. 삭제로 생긴 구멍을 다시 쓴다.

    sort_order 는 CHECK 로 0..19 에 묶여 있어, 늘 최댓값+1 을 쓰면 삭제·생성을
    반복한 계정이 20개 미만인데도 자리를 못 잡는다.
    """
    taken = {
        row.sort_order
        for row in db.query(models.Squad.sort_order)
        .filter(
            models.Squad.user_id == user_id,
            models.Squad.deleted_at.is_(None),
        )
        .all()
    }
    for order in range(policy.MAX_SQUADS_PER_USER):
        if order not in taken:
            return order
    return policy.MAX_SQUADS_PER_USER - 1


def upsert_squad(
    db: Session,
    user_id: int,
    client_id: str,
    payload,
    base_revision: Optional[int],
) -> tuple[Optional[models.Squad], Optional[models.Squad]]:
    """스쿼드를 저장한다.

    반환은 `(저장된 행, 충돌한 서버 행)`. 리비전이 어긋나면 아무것도 쓰지 않고
    서버 최신본만 돌려준다. 상한을 넘으면 둘 다 None 이다.
    """
    lock_user_squads(db, user_id)

    existing = get_squad(db, user_id, client_id)
    is_revive = existing is not None and existing.deleted_at is not None

    if existing is not None and not is_revive:
        if policy.is_revision_conflict(base_revision, existing.revision):
            return None, existing

    if existing is None or is_revive:
        # 되살리기도 "새로 만들기"와 같은 자리를 차지하므로 함께 개수를 센다.
        if not policy.can_create_squad(count_live_squads(db, user_id)):
            return None, None

    members = policy.normalize_members(payload.members)
    formation = policy.normalize_formation(payload.formation)
    now = datetime.now(timezone.utc)

    if existing is None:
        squad = models.Squad(
            user_id=user_id,
            client_id=client_id,
            sort_order=_next_sort_order(db, user_id),
            revision=1,
        )
        db.add(squad)
    else:
        squad = existing
        if is_revive:
            squad.deleted_at = None
            squad.sort_order = _next_sort_order(db, user_id)
        squad.revision = (squad.revision or 0) + 1

    squad.name = payload.name.strip()
    squad.crest_club_id = payload.crest_club_id
    if "crest_team_color_id" in payload.model_fields_set:
        squad.crest_team_color_id = payload.crest_team_color_id
    elif payload.crest_club_id is not None:
        # 구버전 앱이 구단 로고를 새로 골랐다. 남아 있던 시즌 로고가 그 선택을
        # 가리지 않게 비운다.
        squad.crest_team_color_id = None
    squad.cached_value = payload.cached_value
    squad.formation = formation
    squad.members = members
    squad.updated_at = now

    db.commit()
    db.refresh(squad)
    return squad, None


def delete_squad(db: Session, user_id: int, client_id: str) -> bool:
    """소프트 삭제. 이미 지워져 있으면 아무것도 하지 않고 True 를 돌려준다."""
    squad = get_squad(db, user_id, client_id)
    if squad is None:
        return False
    if squad.deleted_at is None:
        squad.deleted_at = datetime.now(timezone.utc)
        squad.updated_at = squad.deleted_at
        squad.revision = (squad.revision or 0) + 1
        db.commit()
    purge_expired_tombstones(db, user_id)
    return True


def purge_expired_tombstones(db: Session, user_id: int) -> None:
    """보존 기간이 지난 툼스톤을 지운다.

    이 정리가 빠지면 만들고 지우기를 반복하는 계정의 행이 무한히 쌓인다.
    """
    cutoff = datetime.now(timezone.utc) - TOMBSTONE_TTL
    deleted = (
        db.query(models.Squad)
        .filter(
            models.Squad.user_id == user_id,
            models.Squad.deleted_at.isnot(None),
            models.Squad.deleted_at < cutoff,
        )
        .delete(synchronize_session=False)
    )
    if deleted:
        db.commit()


def reorder_squads(db: Session, user_id: int, client_ids: list[str]) -> list[models.Squad]:
    """목록 순서를 통째로 다시 매긴다.

    요청에 없는 스쿼드는 뒤로 밀어 붙인다. 기기 하나가 옛 목록으로 순서를 보내도
    새로 만든 팀이 사라지지 않게 하기 위함이다.
    """
    lock_user_squads(db, user_id)

    live, _ = list_squads(db, user_id)
    by_client_id = {squad.client_id: squad for squad in live}

    ordered: list[models.Squad] = []
    for client_id in client_ids:
        squad = by_client_id.pop(client_id, None)
        if squad is not None:
            ordered.append(squad)
    ordered.extend(by_client_id.values())

    now = datetime.now(timezone.utc)
    for order, squad in enumerate(ordered[: policy.MAX_SQUADS_PER_USER]):
        if squad.sort_order != order:
            squad.sort_order = order
            squad.updated_at = now

    db.commit()
    return ordered[: policy.MAX_SQUADS_PER_USER]
