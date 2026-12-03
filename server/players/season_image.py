"""시즌 이미지 URL 변환(발췌본에서는 원본 URL 을 그대로 돌려준다).

운영 서버에서는 일부 국내 네트워크가 넥슨 자사 도메인을 막는 문제가 있어, 응답을
만들 때 CDN 경유 주소로 바꾸고 CDN 이 죽으면 원본으로 되돌아가는 자가진단을 둔다.
인프라 설정이 담긴 부분이라 공개본에서는 뺐다.
"""
from __future__ import annotations

from typing import Optional


def season_image_url(raw: Optional[str]) -> Optional[str]:
    if not isinstance(raw, str):
        return None
    trimmed = raw.strip()
    return trimmed or None
