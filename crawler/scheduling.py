"""시세 수집 스케줄링(발췌본: 별도 크롤러 레포의 crawler_job.py 에서 순수 로직만 뽑았다).

카드 약 9만 장 × 강화 13단계를 모두 매일 받으면 넥슨에 하루 100만 건이 넘는 요청을
보내게 된다. 그래서 카드를 두 층으로 나눈다.

- hot: 최근 7일 조회된 카드·서버에 저장된 스쿼드의 카드·개봉 시뮬 후보 카드 → 24시간에 한 바퀴
- tail: 나머지 → 168시간(1주)에 한 바퀴

카드는 spid 고정 해시로 "하루의 시각"(hot) 또는 "한 주의 시각"(tail) 버킷에 묶인다.
실행 하나가 몇 시간 머물며 정시마다 버킷을 하나씩, 낮은 속도로 받는다. 진행 상황은
DB 의 상태 행 하나(마지막으로 끝낸 버킷 시각)에만 적으므로, 실행이 중간에 죽어도
다음 실행이 밀린 버킷부터 이어 받는다.

요청 실행·HTML 파싱·DB 쓰기 부분은 공개본에서 뺐다.
"""
from __future__ import annotations

import logging
import threading
import time
import zlib
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

_KST = timezone(timedelta(hours=9))

# ---- 시각 버킷 ----------------------------------------------------------------
HOT_BUCKETS = 24             # 하루 시각(KST 0~23시)
TAIL_BUCKETS = 168           # 주간 시각(KST 월 00시 = 0 … 일 23시 = 167)
MAX_LAG = timedelta(days=7)  # 이보다 밀리면 지금 버킷부터 새로 시작한다
# 버킷 하나의 평균 요청 수(전 카드×13÷168 + hot×13÷24 ≈ 9,000, 2026-10-30 실측). 준비 전 예산 판단용.
BUCKET_TASKS_GUESS = 9000
VACUUM_EVERY_HOURS = 6       # KST 04·10·16·22시 버킷이 끝나면 VACUUM (이전 6토막과 같은 하루 4~6회 수준)


def bucket_of(spid: int, n: int) -> int:
    """spid 의 고정 버킷(0..n-1). 파이썬 hash() 는 실행마다 달라지므로 crc32 를 쓴다.

    spid 는 시즌×100만 + 선수 번호라 spid % n 은 시즌 경계에 따라 몰릴 수 있다. 해시로 섞는다.
    """
    return zlib.crc32(str(int(spid)).encode("ascii")) % n


def floor_hour(at: datetime) -> datetime:
    return at.astimezone(_KST).replace(minute=0, second=0, microsecond=0)


def hot_slot(bucket_at: datetime) -> int:
    return bucket_at.astimezone(_KST).hour


def tail_slot(bucket_at: datetime) -> int:
    kst = bucket_at.astimezone(_KST)
    return kst.weekday() * 24 + kst.hour


def pending_buckets(last: Optional[datetime], now: datetime,
                    limit: int = 1, max_lag: timedelta = MAX_LAG) -> List[datetime]:
    """이번 실행이 처리할 시각 버킷(정시, 오래된 순).

    마지막으로 끝낸 버킷 다음 정시부터 지금 정시까지가 밀린 몫이고, 앞에서 [limit] 개만 한다.
    상태가 없거나 [max_lag] 넘게 밀렸으면 지금 버킷 하나부터 새로 시작한다(밀린 tail 은 다음 주기에 돈다).
    """
    current = floor_hour(now)
    if last is None or current - floor_hour(last) > max_lag:
        return [current]
    out: List[datetime] = []
    at = floor_hour(last) + timedelta(hours=1)
    while at <= current and len(out) < limit:
        out.append(at)
        at += timedelta(hours=1)
    return out


def bucket_spids(bucket_at: datetime, all_spids: Iterable[int], hot: Set[int],
                 skip: Set[int] = frozenset()) -> Tuple[List[int], List[int]]:
    """버킷 하나에서 받을 카드 → (hot, tail). tail 버킷에 걸린 hot 카드는 건너뛴다(hot 쪽에서 받는다).

    hot 도 [all_spids] 안에 있는 것만 받는다(지워진 카드·잘못된 스쿼드 값 제외). [skip] 은 이번
    실행에서 이미 받은 카드(신규).
    """
    h, t = hot_slot(bucket_at), tail_slot(bucket_at)
    hot_out: List[int] = []
    tail_out: List[int] = []
    for spid in sorted(set(all_spids)):
        if spid in skip:
            continue
        if spid in hot:
            if bucket_of(spid, HOT_BUCKETS) == h:
                hot_out.append(spid)
        elif bucket_of(spid, TAIL_BUCKETS) == t:
            tail_out.append(spid)
    return hot_out, tail_out


# ---- 넥슨 요청 속도 ------------------------------------------------------------
HARD_MAX_RATE = 5.0  # 어떤 설정으로도 넘기지 않는 초당 요청 수


def _retry_after(raw: Optional[str], default: int) -> int:
    """Retry-After 초(숫자만 믿는다). 없거나 이상하면 [default], 너무 길면 5분으로 자른다."""
    try:
        return max(1, min(300, int(raw)))
    except (TypeError, ValueError):
        return default


class RateGate:
    """모든 워커가 함께 지나는 넥슨 요청 문(iteminfo_job.Fetcher 와 같은 규칙).

    - 요청 사이 간격을 1/[max_rate] 초 이상으로 벌린다(워커 수와 무관한 전체 상한, 최대 5 req/s).
    - 429·403 을 받으면 Retry-After(없으면 30·60·120초)만큼 모든 워커가 함께 쉰다. 쉬는 동안
      이미 나가 있던 요청이 돌려준 429 는 같은 파도로 보고 더 세지 않는다.
    - 그래도 막히면 [blocked] 를 세워 수집을 멈춘다 — 막힌 채 계속 두드리면 더 오래 막힌다.
    - 성공 응답이 오면 단계를 처음으로 되돌린다.
    """

    BACKOFF = (30, 60, 120)

    def __init__(self, max_rate: float, sleep=time.sleep, clock=time.monotonic):
        rate = min(max_rate, HARD_MAX_RATE) if max_rate > 0 else HARD_MAX_RATE
        self.min_interval = 1.0 / rate
        self.sleep, self.clock = sleep, clock
        self._lock = threading.Lock()
        self._next_at = 0.0
        self._paused_until = 0.0
        self._strikes = 0
        self.blocked = False
        self.throttled = 0  # 429·403 을 받은 횟수(로그용)

    def wait(self) -> None:
        with self._lock:
            now = self.clock()
            at = max(now, self._next_at, self._paused_until)
            self._next_at = at + self.min_interval
        if at > now:
            self.sleep(at - now)

    def ok(self) -> None:
        with self._lock:
            self._strikes = 0

    def throttle(self, status: int, retry_after: Optional[str]) -> None:
        with self._lock:
            self.throttled += 1
            now = self.clock()
            if now < self._paused_until:
                return
            if self._strikes >= len(self.BACKOFF):
                self.blocked = True
                return
            wait = _retry_after(retry_after, self.BACKOFF[self._strikes])
            self._strikes += 1
            self._paused_until = now + wait
        logger.warning("넥슨 HTTP %s — 모든 워커가 %s초 쉽니다", status, wait)


# 따라잡은 뒤 다음 버킷을 기다릴 때 정시보다 조금 늦게 깬다(시계 오차·정시 혼잡 회피).
WAKE_DELAY = timedelta(seconds=90)
# 아직 속도를 못 쟀을 때 버킷 소요 시간 추정에 쓰는 속도(스모크·첫 실행 실측 3.1~3.3 req/s).
ASSUMED_RATE = 3.0


def next_action(last: Optional[datetime], now: datetime, elapsed: float, budget: float,
                bucket_estimate: float) -> Tuple[str, Optional[datetime], float]:
    """긴 실행이 다음에 할 일 → ("crawl", 버킷, 0) / ("sleep", None, 초) / ("stop", None, 0).

    밀린 버킷이 있으면 가장 오래된 하나를 받는다(한 번에 하나씩, 몰아 받지 않는다). 없으면 다음 정시까지
    잔다. 받는 데([bucket_estimate] 초)나 기다렸다 받는 데 실행 예산([budget] 초)을 넘기면 멈춘다 —
    워크플로가 다음 실행을 바로 이어 띄운다.
    """
    pending = pending_buckets(last, now, limit=1)
    if pending:
        if elapsed + bucket_estimate > budget:
            return "stop", None, 0.0
        return "crawl", pending[0], 0.0
    wait = (floor_hour(now) + timedelta(hours=1) + WAKE_DELAY - now).total_seconds()
    if elapsed + wait + bucket_estimate > budget:
        return "stop", None, 0.0
    return "sleep", None, wait


