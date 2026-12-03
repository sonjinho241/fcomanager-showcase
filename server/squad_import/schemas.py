# squad_import/schemas.py
"""감독 스쿼드 가져오기 응답 모델."""
from __future__ import annotations

from datetime import datetime
from typing import List

from pydantic import BaseModel


class ImportedStarter(BaseModel):
    spid: int
    position: str   # 팀 시뮬 포지션 코드(GK, RCB, CAM …)
    grade: int      # 넥슨 spGrade. 0 이면 알 수 없음 → 앱이 1강으로 둔다.


class ImportedSub(BaseModel):
    spid: int
    grade: int


class SquadCandidate(BaseModel):
    match_type: int
    match_type_label: str
    match_count: int            # 이 라인업으로 뛴 최근 경기 수
    last_played_at: datetime    # KST aware
    starters: List[ImportedStarter]
    subs: List[ImportedSub]


class SquadImportResponse(BaseModel):
    nickname: str
    candidates: List[SquadCandidate]
