# players/career_crud.py
"""클럽 경력 테이블(player.player_career) 전용 DB 헬퍼.

배치(career_job.py)와 API(crud.get_player) 양쪽에서 쓴다. 배치는 로컬 Python 3.9
에서도 도므로, 이 모듈은 PEP 604(`X | None`) 같은 3.10 전용 문법을 쓰지 않는다.
"""

import json
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from database import PLAYER_SCHEMA, pg_array_literal

from .models import PlayerCareer

PID_MOD = 1000000


def pid_of(spid: int) -> int:
    """spid(앞3=시즌, 뒤6=선수) 에서 실존 선수 고유 번호(pid)를 뽑는다."""
    return spid % PID_MOD


def get_pending_pids(db: Session, limit: int = 0) -> List[dict]:
    """아직 경력을 안 받은 pid 목록을 대표 spid 와 함께 반환.

    [{"pid": 250, "rep_spid": 101000250}, ...]
    같은 pid(실존 선수)는 한 번만 크롤하면 되므로 pid 당 대표 spid(MIN) 하나만 뽑는다.
    이미 player_career 에 있는 pid 는 제외 → 배치가 중간에 죽어도 재실행하면 이어서 채운다.
    """
    sql = """
        SELECT (p.spid % :mod) AS pid, MIN(p.spid) AS rep_spid
        FROM player.players AS p
        WHERE NOT EXISTS (
            SELECT 1 FROM player.player_career AS c
            WHERE c.pid = (p.spid % :mod)
        )
        GROUP BY (p.spid % :mod)
        ORDER BY pid
    """
    if limit and limit > 0:
        sql += "\n        LIMIT :limit"
    params = {"mod": PID_MOD, "limit": limit}
    rows = db.execute(text(sql), params).all()
    return [{"pid": int(r[0]), "rep_spid": int(r[1])} for r in rows]


# 배치 행 수와 무관하게 SQL 텍스트가 항상 같도록 UNNEST(배열) 로 upsert 한다.
# insert().values(rows) 는 행 수별로 pg_stat_statements 에 별개 엔트리를 만들어
# 쿼리 텍스트 파일을 부풀리고, 그 파일이 커지면 DB 제공사 모니터링의
# pg_stat_statements 조회가 매번 대용량 temp 파일을 쓰게 된다(Disk IO 예산 소진).
_UPSERT_CAREER_SQL = text(f"""
    INSERT INTO {PLAYER_SCHEMA}.player_career (pid, career)
    SELECT * FROM unnest(
        CAST(:pids AS integer[]),
        CAST(:careers AS jsonb[])
    )
    ON CONFLICT (pid) DO UPDATE SET
        career = EXCLUDED.career,
        crawled_at = now()
""")


def bulk_upsert_career(db: Session, rows: List[dict]) -> int:
    """크롤한 경력들을 player_career 에 한 번에 upsert.

    rows: [{"pid": int, "career": [ {year, club, loan}, ... ]}, ...]
    같은 pid 가 이미 있으면 career/crawled_at 을 갱신한다(멱등).
    반환값: upsert 한 행 수.
    """
    if not rows:
        return 0

    db.execute(
        _UPSERT_CAREER_SQL,
        {
            "pids": pg_array_literal(r["pid"] for r in rows),
            # JSON 문자열들을 배열 리터럴 문자열 하나로 묶고 서버가 jsonb[] 로 캐스팅.
            # 리스트로 바인드하면 psycopg2 가 ARRAY[...] 인라인 → pgss 비대 재발.
            "careers": pg_array_literal(
                json.dumps(r["career"], ensure_ascii=False) for r in rows
            ),
        },
    )
    db.commit()
    return len(rows)


def get_career(db: Session, pid: int) -> Optional[list]:
    """pid 의 클럽 경력 리스트. 없으면 None."""
    row = db.get(PlayerCareer, pid)
    return row.career if row else None
