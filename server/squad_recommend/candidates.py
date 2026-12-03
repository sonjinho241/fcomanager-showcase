# squad_recommend/candidates.py
"""추천 후보로 쓸 수 있는 카드인지 가르는 규칙.

추천은 "이 돈으로 살 수 있는 스쿼드"라서 이적시장에서 못 사는 카드는 뺀다.

- 시즌 이름에 "(제한)" 이 붙은 카드(예: ICON TM(제한))는 거래 불가다.
  `player_price_strongs` 에는 넥슨이 현재가를 주지 않아 일별 추이 값으로 채운 숫자가
  들어 있는데, 6.8만처럼 실제 가치와 무관하게 작아서 그대로 두면 최적화기가 공짜
  카드로 보고 골라 버린다(2026-11-12 스모크에서 확인).
"""
from __future__ import annotations

from typing import Iterable

UNTRADEABLE_SEASON_MARK = "(제한)"

# 자리 계열. 카드의 주·부 포지션 중 하나가 자리와 같은 계열이어야 그 자리 후보가 된다.
# 능력치만으로 자리 OVR 을 내면 수비형 미드필더가 풀백 자리 OVR 이 더 높게 나와 LB 에
# 서는 식의 추천이 나온다(2026-11-12 스모크). 좌우는 가리지 않는다 — LM 카드를 RM 에
# 세우는 건 흔하다.
POSITION_FAMILY: dict[str, str] = {
    "ST": "FW", "LS": "FW", "RS": "FW", "CF": "FW", "LF": "FW", "RF": "FW",
    "LW": "WING", "RW": "WING", "LM": "WING", "RM": "WING",
    "CAM": "AM", "LAM": "AM", "RAM": "AM",
    "CM": "CM", "LCM": "CM", "RCM": "CM",
    "CDM": "DM", "LDM": "DM", "RDM": "DM",
    "LB": "FB", "RB": "FB", "LWB": "FB", "RWB": "FB",
    "CB": "CB", "LCB": "CB", "RCB": "CB", "SW": "CB",
    "GK": "GK",
}


def is_tradeable_season(class_name: str | None) -> bool:
    return not (class_name and UNTRADEABLE_SEASON_MARK in class_name)


def fits_slot(slot: str, main_position: str, sub_positions: Iterable[str] = ()) -> bool:
    family = POSITION_FAMILY.get(slot.upper())
    return family is not None and any(
        POSITION_FAMILY.get(code.upper()) == family for code in (main_position, *sub_positions)
    )
