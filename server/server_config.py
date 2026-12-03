"""환경변수에서 읽는 설정(발췌본: 이 레포의 코드가 쓰는 항목만)."""
import os


def get_nexon_open_api_key() -> str:
    """넥슨 Open API 키. 운영에서는 시크릿 저장소로 주입하고 코드·파일에 값을 두지 않는다."""
    return (os.getenv("NEXON_OPEN_API_KEY") or "").strip()
