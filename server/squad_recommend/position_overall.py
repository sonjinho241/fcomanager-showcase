# squad_recommend/position_overall.py
"""자리별 오버롤 계산 — 앱 `search/utils/overall_calculator.dart` 와 같은 공식.

가중치 키는 `player.players` 의 능력치 컬럼명이다. 앱 쪽 가중치를 바꾸면 여기도 같이
바꿔야 서버 추천 OVR 과 팀 시뮬 화면 OVR 이 어긋나지 않는다.

각 가중치 합이 100 이라, 모든 능력치에 같은 정수 b 를 더하면
floor(Σ(a+b)·w / 100) = floor(Σa·w / 100) + b 가 된다. 강화·적응도 보너스는 전 능력치에
같은 값을 더하므로 자리 OVR 에 그대로 더하면 된다(`ovr_with_bonus`).
팀컬러 능력치 보너스는 능력치마다 달라서 이 성질이 없다 — 아직 반영하지 않는다.
"""
from __future__ import annotations

from typing import Mapping

_STRIKER = {
    "finishing": 18, "positioning": 13, "ball_control": 10, "shot_power": 10,
    "heading": 10, "reactions": 8, "dribble": 7, "strength": 5, "pace": 5,
    "short_pass": 5, "acceleration": 4, "long_shot": 3, "volley": 2,
}
_FORWARD = {
    "ball_control": 15, "dribble": 14, "positioning": 13, "finishing": 11,
    "reactions": 9, "short_pass": 9, "vision": 8, "shot_power": 5, "pace": 5,
    "acceleration": 5, "long_shot": 4, "heading": 2,
}
_WINGER = {
    "dribble": 16, "ball_control": 14, "finishing": 10, "positioning": 9,
    "short_pass": 9, "crossing": 9, "reactions": 7, "acceleration": 7,
    "vision": 6, "pace": 6, "long_shot": 4, "agility": 3,
}
_WIDE_MID = {
    "dribble": 15, "ball_control": 13, "short_pass": 11, "crossing": 10,
    "positioning": 8, "reactions": 7, "acceleration": 7, "vision": 7,
    "finishing": 6, "pace": 6, "stamina": 5, "long_pass": 5,
}
_ATTACKING_MID = {
    "short_pass": 16, "ball_control": 15, "vision": 14, "dribble": 13,
    "positioning": 9, "reactions": 7, "finishing": 7, "long_shot": 5,
    "acceleration": 4, "long_pass": 4, "pace": 3, "agility": 3,
}
_CENTRAL_MID = {
    "short_pass": 17, "ball_control": 14, "vision": 13, "long_pass": 13,
    "reactions": 8, "dribble": 7, "positioning": 6, "stamina": 6, "tackle": 5,
    "interception": 5, "long_shot": 4, "finishing": 2,
}
_DEFENSIVE_MID = {
    "short_pass": 14, "interception": 14, "tackle": 12, "ball_control": 10,
    "long_pass": 10, "marking": 9, "reactions": 7, "stamina": 6,
    "sliding_tackle": 5, "aggression": 5, "vision": 4, "strength": 4,
}
_WING_BACK = {
    "interception": 12, "crossing": 12, "sliding_tackle": 11, "short_pass": 10,
    "stamina": 10, "tackle": 8, "ball_control": 8, "reactions": 8, "marking": 7,
    "pace": 6, "dribble": 4, "acceleration": 4,
}
_FULL_BACK = {
    "sliding_tackle": 14, "interception": 12, "tackle": 11, "crossing": 9,
    "stamina": 8, "reactions": 8, "marking": 8, "short_pass": 7,
    "ball_control": 7, "pace": 7, "acceleration": 5, "heading": 4,
}
_CENTER_BACK = {
    "sliding_tackle": 17, "marking": 14, "interception": 13, "tackle": 10,
    "heading": 10, "strength": 10, "aggression": 7, "reactions": 5,
    "short_pass": 5, "ball_control": 4, "jumping": 3, "pace": 2,
}
_SWEEPER = {
    "sliding_tackle": 15, "marking": 15, "tackle": 15, "heading": 10,
    "strength": 10, "interception": 8, "aggression": 8, "reactions": 5,
    "short_pass": 5, "ball_control": 5, "jumping": 4,
}
_GOALKEEPER = {
    "gk_diving": 21, "gk_handling": 21, "gk_positioning": 21, "gk_reflexes": 21,
    "reactions": 11, "gk_kick": 5,
}

# 같은 가중치를 쓰는 자리끼리 묶은 이름. 후보 가지치기를 묶음 단위로 한 번만 한다.
SLOT_WEIGHT_GROUP: dict[str, str] = {
    "LS": "striker", "ST": "striker", "RS": "striker",
    "LF": "forward", "CF": "forward", "RF": "forward",
    "LW": "winger", "RW": "winger",
    "LM": "wide_mid", "RM": "wide_mid",
    "LAM": "attacking_mid", "CAM": "attacking_mid", "RAM": "attacking_mid",
    "LCM": "central_mid", "CM": "central_mid", "RCM": "central_mid",
    "LDM": "defensive_mid", "CDM": "defensive_mid", "RDM": "defensive_mid",
    "LWB": "wing_back", "RWB": "wing_back",
    "LB": "full_back", "RB": "full_back",
    "LCB": "center_back", "CB": "center_back", "RCB": "center_back",
    "SW": "sweeper",
    "GK": "goalkeeper",
}

GROUP_WEIGHTS: dict[str, dict[str, int]] = {
    "striker": _STRIKER,
    "forward": _FORWARD,
    "winger": _WINGER,
    "wide_mid": _WIDE_MID,
    "attacking_mid": _ATTACKING_MID,
    "central_mid": _CENTRAL_MID,
    "defensive_mid": _DEFENSIVE_MID,
    "wing_back": _WING_BACK,
    "full_back": _FULL_BACK,
    "center_back": _CENTER_BACK,
    "sweeper": _SWEEPER,
    "goalkeeper": _GOALKEEPER,
}

STAT_COLUMNS: tuple[str, ...] = tuple(
    sorted({stat for weights in GROUP_WEIGHTS.values() for stat in weights})
)

# 강화단계별 전 능력치 보너스 — 앱 `enhancementAttributeBonus` 와 같다.
_ENHANCEMENT_BONUS = {
    1: 0, 2: 1, 3: 2, 4: 4, 5: 6, 6: 8, 7: 11, 8: 15, 9: 17, 10: 19, 11: 21,
    12: 24, 13: 27,
}

# 팀 시뮬은 적응도를 최대(5)로 가정한다(전 능력치 +4). 앱 `kSimAdaptation` 과 같다.
SIM_ADAPTATION_BONUS = 4

MAX_GRADE = 13


def enhancement_bonus(grade: int) -> int:
    return _ENHANCEMENT_BONUS.get(grade, 0)


def group_ovr(stats: Mapping[str, int | None], group: str) -> int:
    """보너스 없는 기본 능력치로 낸 묶음 OVR(가중 평균 내림)."""
    weights = GROUP_WEIGHTS[group]
    total = sum((stats.get(stat) or 0) * weight for stat, weight in weights.items())
    return total // sum(weights.values())


def ovr_with_bonus(base_ovr: int, grade: int) -> int:
    """기본 자리 OVR 에 강화·적응도 보너스를 더한 팀 시뮬 기준 OVR."""
    return base_ovr + enhancement_bonus(grade) + SIM_ADAPTATION_BONUS
