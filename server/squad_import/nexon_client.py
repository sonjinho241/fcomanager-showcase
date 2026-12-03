# squad_import/nexon_client.py
"""넥슨 Open API(FC온라인) 클라이언트. 감독 스쿼드 가져오기 전용.

호출 3종(모두 GET, 헤더 `x-nxopen-api-key`):

- `/fconline/v1/id?nickname=`                      → `{"ouid": ...}`
- `/fconline/v1/user/match?ouid=&matchtype=&limit=` → matchid 배열(최근 순)
- `/fconline/v1/match-detail?matchid=`              → 경기 상세

없는 닉네임은 404 가 아니라 **400 + `OPENAPI00004`** 로 온다(2026-10-09 실측).
그래서 400 을 통째로 "고장"으로 다루면 오타 하나에 오류 화면이 뜬다.
"""
from __future__ import annotations

from typing import Any, List, Optional

import requests

from server_config import get_nexon_open_api_key

BASE_URL = "https://open.api.nexon.com/fconline/v1"

# 특성·시세 프록시와 같은 값. 스레드풀 스레드를 점유하므로 짧게 둔다.
TIMEOUT_SECONDS = 4

NICKNAME_NOT_FOUND = "OPENAPI00004"


class NexonUnavailable(Exception):
    """키가 없거나 넥슨이 오류로 답했다."""


class NexonClient:
    def __init__(self, session: Optional[requests.Session] = None) -> None:
        self._session = session or requests.Session()

    def _get(self, path: str, params: dict) -> requests.Response:
        key = get_nexon_open_api_key()
        if not key:
            raise NexonUnavailable("NEXON_OPEN_API_KEY 가 설정되지 않았습니다.")
        return self._session.get(
            BASE_URL + path,
            params=params,
            headers={"x-nxopen-api-key": key},
            timeout=TIMEOUT_SECONDS,
        )

    def find_ouid(self, nickname: str) -> Optional[str]:
        """닉네임의 ouid. 없는 닉네임이면 None."""
        response = self._get("/id", {"nickname": nickname})
        if response.status_code == 400 and _error_name(response) == NICKNAME_NOT_FOUND:
            return None
        if response.status_code != 200:
            raise NexonUnavailable(f"/id {response.status_code}")
        return response.json().get("ouid")

    def recent_match_ids(self, ouid: str, match_type: int, limit: int) -> List[str]:
        response = self._get(
            "/user/match",
            {"ouid": ouid, "matchtype": match_type, "offset": 0, "limit": limit},
        )
        if response.status_code != 200:
            raise NexonUnavailable(f"/user/match {response.status_code}")
        data = response.json()
        return [str(item) for item in data] if isinstance(data, list) else []

    def match_detail(self, match_id: str) -> dict:
        response = self._get("/match-detail", {"matchid": match_id})
        if response.status_code != 200:
            raise NexonUnavailable(f"/match-detail {response.status_code}")
        return response.json()


def _error_name(response: requests.Response) -> Optional[str]:
    try:
        body: Any = response.json()
    except ValueError:
        return None
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        return body["error"].get("name")
    return None
