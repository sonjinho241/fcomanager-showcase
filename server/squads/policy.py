# squads/policy.py
"""스쿼드 저장 규칙. DB·HTTP 를 모르는 순수 함수만 둔다.

저장하는 것은 **선수 데이터가 아니라 참조**다. 능력치·팀컬러·시즌 이미지는 서버가
이미 들고 있으므로 계정 저장소에 복사하지 않는다. 여기 남는 것은 서버가 만들어낼 수
없는 값뿐이다 — 어떤 카드(spid)를 몇 강으로 어느 자리에 뒀는가.

멤버 키를 한 글자로 줄인 이유도 같다. 팀 하나가 최대 38명이고 계정당 20팀이라,
키 이름이 그대로 저장 용량이 된다.
"""
from __future__ import annotations

from typing import Any, Optional

# 계정 하나가 가질 수 있는 스쿼드 수. 비용이 아니라 목록 UI 와 최초 동기화가
# 감당할 수 있는 선을 기준으로 정했다. models.Squad 의 sort_order CHECK 와
# 앱의 kMaxTeams 가 같은 값을 쓴다.
MAX_SQUADS_PER_USER = 20

# 그룹별 정원. 앱의 team_sim_constants.dart 와 같은 값이어야 한다.
GROUP_STARTER = 0
GROUP_BENCH = 1
GROUP_RESERVE = 2

STARTER_CAPACITY = 11
BENCH_CAPACITY = 7
RESERVE_CAPACITY = 20

GROUP_CAPACITY = {
    GROUP_STARTER: STARTER_CAPACITY,
    GROUP_BENCH: BENCH_CAPACITY,
    GROUP_RESERVE: RESERVE_CAPACITY,
}

SQUAD_CAPACITY = STARTER_CAPACITY + BENCH_CAPACITY + RESERVE_CAPACITY

MIN_ENHANCEMENT = 1
MAX_ENHANCEMENT = 13

MAX_SLOT_CODE_LENGTH = 8
MAX_FALLBACK_NAME_LENGTH = 40

# 8강에서 추가로 넣은 신규 특성 id(`players.traits.id`). 사용자가 고른 값이라
# 서버가 다시 만들어낼 수 없어 함께 저장한다. 앱의 SimPlayer.addedTraitId 다.
MAX_TRAIT_ID = 9999


def can_create_squad(live_count: int) -> bool:
    """이미 [live_count] 개를 가진 계정이 하나 더 만들 수 있는지."""
    return live_count < MAX_SQUADS_PER_USER


def is_revision_conflict(base_revision: Optional[int], current_revision: int) -> bool:
    """클라이언트가 본 리비전이 서버 최신본과 어긋나는지.

    [base_revision] 이 None 이면 "덮어써도 좋다"는 뜻으로 본다. 최초 업로드와
    사용자가 충돌을 이미 해결하고 다시 올리는 경우가 여기 해당한다.
    """
    if base_revision is None:
        return False
    return int(base_revision) != int(current_revision)


def _clamp_int(value: Any, low: int, high: int, default: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _unit_interval(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    # NaN/inf 는 JSONB 로 들어가면 뒤에 읽는 쪽이 전부 깨진다.
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return max(0.0, min(1.0, number))


def _slot_code(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    code = value.strip().upper()
    if not code or len(code) > MAX_SLOT_CODE_LENGTH:
        return None
    return code


def normalize_members(raw: Any) -> list[dict[str, Any]]:
    """클라이언트가 올린 멤버 배열을 저장 가능한 형태로 정리한다.

    정원을 넘긴 선수는 버리지 않고 아래 그룹으로 흘려보낸다(선발 → 교체 → 후보).
    앱의 드롭 처리와 같은 규칙이라, 기기마다 다르게 해석되는 일이 없다. 마지막
    그룹까지 가득 차면 그때는 버린다 — 그 이상은 앱도 들고 있을 수 없다.

    슬롯 코드가 없거나 이미 찬 선발은 자리를 못 잡은 것이므로 같은 방식으로
    내려보낸다.
    """
    if not isinstance(raw, list):
        return []

    members: list[dict[str, Any]] = []
    counts = {GROUP_STARTER: 0, GROUP_BENCH: 0, GROUP_RESERVE: 0}
    taken_slots: set[str] = set()

    for entry in raw:
        if not isinstance(entry, dict):
            continue

        try:
            spid = int(entry.get("s"))
        except (TypeError, ValueError):
            continue
        if spid <= 0:
            continue

        group = entry.get("g", GROUP_RESERVE)
        group = group if group in GROUP_CAPACITY else GROUP_RESERVE
        slot = _slot_code(entry.get("p"))

        # 선발 자격을 잃으면(자리 없음·코드 중복·정원 초과) 한 단계씩 내려간다.
        if group == GROUP_STARTER and (slot is None or slot in taken_slots):
            group = GROUP_BENCH
        while group in GROUP_CAPACITY and counts[group] >= GROUP_CAPACITY[group]:
            group += 1
        if group not in GROUP_CAPACITY:
            continue

        member: dict[str, Any] = {
            "s": spid,
            "e": _clamp_int(
                entry.get("e"), MIN_ENHANCEMENT, MAX_ENHANCEMENT, MIN_ENHANCEMENT
            ),
            "g": group,
        }

        if group == GROUP_STARTER and slot is not None:
            member["p"] = slot
            taken_slots.add(slot)
            x = _unit_interval(entry.get("x"))
            y = _unit_interval(entry.get("y"))
            # 좌표는 짝으로만 뜻이 있다. 한쪽만 온 값은 기본 배치로 되돌린다.
            if x is not None and y is not None:
                member["x"] = x
                member["y"] = y
        else:
            member["o"] = counts[group]

        # 프로필 이미지를 다른 시즌 컷으로 바꿔 둔 경우 그 출처 spid.
        # 사용자가 손으로 고른 상태라 서버가 다시 만들어낼 수 없다.
        try:
            profile_spid = int(entry.get("f"))
        except (TypeError, ValueError):
            profile_spid = 0
        if profile_spid > 0 and profile_spid != spid:
            member["f"] = profile_spid

        # 8강에서 추가로 넣은 신규 특성. 강화단계가 8강 아래여도 지우지 않는다.
        # 앱이 화면에서만 감추는 값이라, 여기서 떨어뜨리면 기기를 옮길 때 사라진다.
        try:
            trait_id = int(entry.get("t"))
        except (TypeError, ValueError):
            trait_id = 0
        if 0 < trait_id <= MAX_TRAIT_ID:
            member["t"] = trait_id

        # 선수 조회가 실패했을 때 빈칸 대신 회색 카드라도 보여주기 위한 최소 표시값.
        name = entry.get("n")
        if isinstance(name, str) and name.strip():
            member["n"] = name.strip()[:MAX_FALLBACK_NAME_LENGTH]
        ovr = entry.get("v")
        if ovr is not None:
            member["v"] = _clamp_int(ovr, 0, 999, 0)

        counts[group] += 1
        members.append(member)

    return members


def normalize_formation(raw: Any) -> dict[str, Any]:
    """피치의 빈 자리(점선 카드) 정보를 정리한다.

    사용자가 드래그로 옮긴 결과라 서버가 다시 만들어낼 수 없다. 자리 총합이 11을
    넘지 않게 하는 것은 앱의 SimTeam 생성자와 같은 규칙이다.
    """
    if not isinstance(raw, dict):
        return {}

    placeholders = raw.get("placeholders")
    if not isinstance(placeholders, dict):
        return {}

    normalized: dict[str, Any] = {}
    for key, value in placeholders.items():
        if len(normalized) >= STARTER_CAPACITY:
            break
        code = _slot_code(key)
        if code is None or code in normalized:
            continue
        if isinstance(value, dict):
            x = _unit_interval(value.get("x"))
            y = _unit_interval(value.get("y"))
            normalized[code] = {"x": x, "y": y} if x is not None and y is not None else None
        else:
            normalized[code] = None

    return {"placeholders": normalized}
