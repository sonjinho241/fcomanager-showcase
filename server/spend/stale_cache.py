# spend/stale_cache.py
"""목록 캐시: 만료되면 아는 값을 바로 돌려주고 뒤에서 새로 만든다(appconfig/store_version 과 같은 방식).

상점·회차 목록은 준비 판정(sim.blockers) 때문에 새로 만드는 데 수 초가 걸린다. 만료 때마다
누군가 그걸 기다리지 않게, 인스턴스의 첫 호출과 운영자 콘솔이 비운 직후만 직접 만든다.
비운 뒤에 끝난 옛 갱신은 버린다(콘솔 변경이 옛 목록으로 덮이지 않게).
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session


class StaleCache:
    def __init__(self, name: str, ttl_seconds: float, build: Callable[[Session], Any]):
        self._name = name
        self._ttl = ttl_seconds
        self._build = build
        self._lock = threading.Lock()
        self._value: Optional[Any] = None
        self._at = 0.0
        self._generation = 0
        self._refreshing = False

    def clear(self) -> None:
        with self._lock:
            self._value = None
            self._at = 0.0
            self._generation += 1

    def get(self, db: Session) -> Any:
        with self._lock:
            value, generation = self._value, self._generation
            refresh = (
                value is not None
                and time.monotonic() - self._at >= self._ttl
                and not self._refreshing
            )
            if refresh:
                self._refreshing = True
        if value is None:
            value = self._build(db)
            self._store(value, generation)
            return value
        if refresh:
            threading.Thread(
                target=self._refresh, args=(generation,), name=f"spend-{self._name}", daemon=True
            ).start()
        return value

    def _store(self, value: Any, generation: int) -> None:
        with self._lock:
            if generation == self._generation:
                self._value, self._at = value, time.monotonic()

    def _refresh(self, generation: int) -> None:
        from database import SessionLocal  # 요청 세션은 요청이 끝나면 닫히므로 따로 연다

        db = SessionLocal()
        try:
            self._store(self._build(db), generation)
        except Exception:  # noqa: BLE001 - 실패하면 아는 목록을 계속 쓰고 다음 호출이 다시 시도한다
            pass
        finally:
            db.close()
            with self._lock:
                self._refreshing = False
