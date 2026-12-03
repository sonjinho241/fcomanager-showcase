# squad_import/service.py
"""최근 경기 기록으로 감독의 스쿼드 후보를 만든다.

넥슨 Open API 는 보관 스쿼드(A/B/C)를 주지 않는다. 대신 경기 상세에 본인
출전 선수 전원(선발 11 + 교체 7)의 spid·포지션·강화가 남는다. 그래서
**선발 11명의 (spid, 포지션) 집합이 같은 경기끼리 묶어** 묶음 하나를 스쿼드
후보 하나로 본다. 2026-10-08 실측에서 같은 스쿼드로 뛴 경기는 18명이 완전히
같았다.

포지션은 경기에 실제로 선 자리 그대로다. 감독모드는 미드필더를 몰아넣는
포메이션이 흔해 원톱이 CAM 으로 찍히기도 하는데, 이는 오기가 아니다.
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable, List, Optional, Tuple

from traits.positions import POSITION_CODES

from . import schemas
from .nexon_client import NexonClient

KST = timezone(timedelta(hours=9))

# 볼 경기 종류와 노출 순서. 볼타는 인원·포지션 체계가 달라 제외한다.
MATCH_TYPES: Dict[int, str] = {
    52: "감독모드",
    50: "공식경기",
    60: "공식 친선",
    40: "클래식 1on1",
}
MATCHES_PER_TYPE = 5
MAX_CANDIDATES = 5

SUB_POSITION = 28

# 한 번 끝난 경기의 기록은 바뀌지 않는다 → matchid 단위로 오래 둔다.
_DETAIL_CACHE_SIZE = 2000
# 닉네임 하나를 연달아 조회하는 경우(시트를 닫았다 다시 열기)를 흡수한다.
_RESULT_TTL_SECONDS = 60

_client = NexonClient()
_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="squad-import")

_detail_lock = threading.Lock()
_detail_cache: "OrderedDict[str, dict]" = OrderedDict()
_result_lock = threading.Lock()
_result_cache: Dict[str, Tuple[float, schemas.SquadImportResponse]] = {}


# -- 순수 로직 -------------------------------------------------------------


def position_code(sp_position: int) -> Optional[str]:
    if 0 <= sp_position < len(POSITION_CODES):
        return POSITION_CODES[sp_position]
    return None


def parse_match_date(raw: str) -> datetime:
    """넥슨 matchDate 는 오프셋 없는 KST 문자열이다."""
    parsed = datetime.fromisoformat(raw)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=KST)


def my_players(detail: dict, ouid: str) -> List[dict]:
    for info in detail.get("matchInfo") or []:
        if info.get("ouid") == ouid:
            return list(info.get("player") or [])
    return []


def build_candidates(
    matches: Iterable[Tuple[int, datetime, List[dict]]],
) -> List[schemas.SquadCandidate]:
    """(경기 종류, 시각, 본인 출전 선수) 목록을 라인업별 후보로 묶는다.

    선발이 11명이 아닌 경기(몰수·조기 종료 등)는 버린다. 후보의 교체 명단과
    강화는 그 라인업으로 뛴 가장 최근 경기 것을 쓴다. 최근에 뛴 후보가 먼저다.
    """
    groups: Dict[frozenset, dict] = {}
    for match_type, played_at, players in matches:
        starters = []
        subs = []
        for player in players:
            spid = player.get("spId")
            pos = player.get("spPosition")
            if not isinstance(spid, int) or not isinstance(pos, int):
                continue
            grade = player.get("spGrade") or 0
            if pos == SUB_POSITION:
                subs.append(schemas.ImportedSub(spid=spid, grade=grade))
                continue
            code = position_code(pos)
            if code is None:
                continue
            starters.append(
                schemas.ImportedStarter(spid=spid, position=code, grade=grade)
            )
        if len(starters) != 11 or len({s.position for s in starters}) != 11:
            continue

        key = frozenset((s.spid, s.position) for s in starters)
        group = groups.get(key)
        if group is None:
            groups[key] = {
                "match_type": match_type,
                "played_at": played_at,
                "count": 1,
                "starters": starters,
                "subs": subs,
            }
            continue
        group["count"] += 1
        if played_at > group["played_at"]:
            group.update(
                match_type=match_type,
                played_at=played_at,
                starters=starters,
                subs=subs,
            )

    ordered = sorted(groups.values(), key=lambda g: g["played_at"], reverse=True)
    return [
        schemas.SquadCandidate(
            match_type=g["match_type"],
            match_type_label=MATCH_TYPES.get(g["match_type"], ""),
            match_count=g["count"],
            last_played_at=g["played_at"],
            starters=sorted(
                g["starters"], key=lambda s: POSITION_CODES.index(s.position)
            ),
            subs=g["subs"],
        )
        for g in ordered[:MAX_CANDIDATES]
    ]


# -- 넥슨 조회 -------------------------------------------------------------


def _cached_detail(match_id: str) -> dict:
    with _detail_lock:
        cached = _detail_cache.get(match_id)
        if cached is not None:
            _detail_cache.move_to_end(match_id)
            return cached
    detail = _client.match_detail(match_id)
    with _detail_lock:
        _detail_cache[match_id] = detail
        while len(_detail_cache) > _DETAIL_CACHE_SIZE:
            _detail_cache.popitem(last=False)
    return detail


def find_candidates(nickname: str) -> Optional[schemas.SquadImportResponse]:
    """닉네임의 스쿼드 후보. 없는 닉네임이면 None, 경기가 없으면 빈 후보."""
    cache_key = nickname.casefold()
    now = time.monotonic()
    with _result_lock:
        hit = _result_cache.get(cache_key)
        if hit and now - hit[0] < _RESULT_TTL_SECONDS:
            return hit[1]

    ouid = _client.find_ouid(nickname)
    if ouid is None:
        return None

    id_lists = _pool.map(
        lambda mt: _client.recent_match_ids(ouid, mt, MATCHES_PER_TYPE),
        MATCH_TYPES,
    )
    jobs = [
        (match_type, match_id)
        for match_type, ids in zip(MATCH_TYPES, id_lists)
        for match_id in ids
    ]
    details = _pool.map(lambda job: _cached_detail(job[1]), jobs)

    matches = []
    for (match_type, _), detail in zip(jobs, details):
        raw_date = detail.get("matchDate")
        if not raw_date:
            continue
        matches.append(
            (match_type, parse_match_date(raw_date), my_players(detail, ouid))
        )

    result = schemas.SquadImportResponse(
        nickname=nickname, candidates=build_candidates(matches)
    )
    with _result_lock:
        _result_cache[cache_key] = (now, result)
        if len(_result_cache) > 500:
            _result_cache.clear()
    return result
