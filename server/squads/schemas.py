# squads/schemas.py
from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from .policy import MAX_SQUADS_PER_USER, SQUAD_CAPACITY


class SquadWrite(BaseModel):
    """앱이 올리는 스쿼드 한 개.

    members/formation 은 여기서 형태만 받고, 내용 검증은 squads.policy 가 한다.
    pydantic 으로 멤버 하나하나를 모델링하면 앱이 키를 하나 늘릴 때마다 서버가
    422 를 뱉는다 — 저장소는 앞으로 나올 키에 관대한 편이 낫다.
    """

    name: str = Field(min_length=1, max_length=30)
    crest_club_id: Optional[int] = None
    # 단일 시즌 팀컬러 로고. 이 키를 모르는 구버전 앱은 보내지 않으므로, 서버는
    # 보내온 경우에만 덮어쓴다(squads.crud.upsert_squad).
    crest_team_color_id: Optional[int] = None
    cached_value: int = Field(default=0, ge=0)
    formation: dict[str, Any] = Field(default_factory=dict)
    members: List[dict[str, Any]] = Field(default_factory=list, max_length=SQUAD_CAPACITY)


class SquadUpsertRequest(SquadWrite):
    # 클라이언트가 마지막으로 본 서버 리비전. 생략하면 덮어쓰기(최초 업로드·충돌
    # 해결 후 재전송)로 본다.
    base_revision: Optional[int] = Field(default=None, ge=0)


class SquadBulkItem(SquadWrite):
    client_id: str = Field(min_length=1, max_length=64)


class SquadBulkRequest(BaseModel):
    # 첫 로그인에서 기기에 있던 팀을 한 번에 올린다. 상한을 넘는 분량은 서버가
    # 거절하고 어떤 것이 남았는지 돌려준다.
    squads: List[SquadBulkItem] = Field(default_factory=list, max_length=MAX_SQUADS_PER_USER * 2)


class SquadOrderRequest(BaseModel):
    client_ids: List[str] = Field(default_factory=list, max_length=MAX_SQUADS_PER_USER)


class SquadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    client_id: str
    name: str
    crest_club_id: Optional[int] = None
    crest_team_color_id: Optional[int] = None
    sort_order: int
    formation: dict[str, Any] = Field(default_factory=dict)
    members: List[dict[str, Any]] = Field(default_factory=list)
    cached_value: int = 0
    revision: int
    updated_at: datetime


class SquadListResponse(BaseModel):
    # 다음 델타 요청의 since 로 그대로 돌려보낼 서버 시각. 기기 시계를 믿지 않는다.
    server_time: datetime
    limit: int = MAX_SQUADS_PER_USER
    squads: List[SquadResponse] = Field(default_factory=list)
    # 삭제된 스쿼드의 client_id(툼스톤). since 가 있을 때만 채워진다.
    deleted: List[str] = Field(default_factory=list)


class SquadBulkResponse(BaseModel):
    accepted: List[str] = Field(default_factory=list)
    # 상한을 넘겨 저장하지 못한 client_id. 앱은 이 팀들을 로컬에 남겨 둔다.
    rejected: List[str] = Field(default_factory=list)
    squads: List[SquadResponse] = Field(default_factory=list)
