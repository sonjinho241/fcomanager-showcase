# traits/positions.py
"""특성 통계용 포지션 코드 ↔ 넥슨 `n4PositionNo` 매핑.

넥슨은 포지션을 0~27 정수로만 받는다. 앱은 포지션을 문자열(`ST`, `LCB` …)로
보내고, 숫자 매핑은 서버가 소유한다.

순서는 2026-09-19 에 28개를 **전부 실호출해** 응답 순위표와 대조해 확정했다.
근거로 쓴 신호:

- 0 → "GK 빠른 반응" 등 GK 전용 특성만 나온다.
- 2·3 → "우측 수비 강화", 7·8 → "좌측 수비 강화" (좌우 구분 확정).
- 23·27 → "크로스 향상 / 감아차기 향상" (윙), 18 → "근거리 슛 향상" (공미).
- 25 → "라인 브레이커 / 침투 요청에 즉각 반응" (ST).

**순서를 바꾸면 통계가 통째로 다른 포지션의 것이 된다.** 넥슨 격자가 바뀌지
않는 한 손대지 않는다.

`SW` 는 넥슨 격자에는 있지만 우리 팀 시뮬 좌표에서는 CB 자리와 겹친다. 통계
화면은 자체 좌표표를 쓰므로 여기서는 그대로 둔다.
"""
from __future__ import annotations

from typing import Optional, Tuple

POSITION_CODES: Tuple[str, ...] = (
    "GK",   # 0
    "SW",   # 1
    "RWB",  # 2
    "RB",   # 3
    "RCB",  # 4
    "CB",   # 5
    "LCB",  # 6
    "LB",   # 7
    "LWB",  # 8
    "RDM",  # 9
    "CDM",  # 10
    "LDM",  # 11
    "RM",   # 12
    "RCM",  # 13
    "CM",   # 14
    "LCM",  # 15
    "LM",   # 16
    "RAM",  # 17
    "CAM",  # 18
    "LAM",  # 19
    "RF",   # 20
    "CF",   # 21
    "LF",   # 22
    "RW",   # 23
    "RS",   # 24
    "ST",   # 25
    "LS",   # 26
    "LW",   # 27
)

POSITION_NUMBERS = {code: index for index, code in enumerate(POSITION_CODES)}


def position_number(code: str) -> Optional[int]:
    """포지션 코드를 넥슨 `n4PositionNo` 로. 모르는 코드면 None.

    넥슨은 범위를 벗어난 번호에 302(오류 페이지)로 답한다. 그 302 는 토큰 만료와
    구분되지 않으므로, 알 수 없는 코드는 넥슨에 묻지 않고 여기서 끊는다.
    """
    if not code:
        return None
    return POSITION_NUMBERS.get(code.strip().upper())
