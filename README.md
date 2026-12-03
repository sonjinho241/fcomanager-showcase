# FCO 매니저 — 서버 발췌본

FC 온라인 이용자를 위한 선수 검색·팀 시뮬레이션·개봉 시뮬레이터 앱입니다.
Google Play와 App Store에 출시해 운영하고 있습니다. 기획·디자인·앱·서버·데이터 수집·운영을 혼자 맡고 있습니다.

> 이 레포는 **열람용 발췌본**입니다. 전체 레포는 비공개이며, 인증·권한·방어 로직·인프라 설정·외부 사이트 요청 코드는 공개본에서 뺐습니다.
> 그래서 이 레포만으로는 서버가 뜨지 않습니다. 순수 로직 테스트는 그대로 돌아갑니다(아래 "테스트").

- Google Play: https://play.google.com/store/apps/details?id=com.fcomanager.app
- App Store: https://apps.apple.com/kr/app/id6789055526

<!-- TODO: 스크린샷 3장 -->

## 지표

2026-12-03 기준입니다. 본인 계정은 뺐습니다.

| 항목 | 값 |
|---|---|
| 개발 시작 | 2026년 6월 |
| 첫 출시 | Android 2026-08-29, iOS 2026-09-18 (이후 Play 프로덕션 배포 11회) |
| 가입자 | 34명 (최근 30일 신규 14명) |
| 월간 활성 기기 (Android) | 28대 (Play Console, 최근 28일) |
| 개봉 시뮬레이터 | 가입자 23명이 사용, 8명은 서로 다른 날 2일 이상 사용 |
| 선수 카드 데이터 | 약 9만 장 × 강화 13단계 시세 |

## 무엇을 만들었나

| 기능 | 하는 일 | 볼 곳 |
|---|---|---|
| **선수 검색·시세** | 능력치·포지션·팀컬러·소속·강화 보정 상세 필터, 최근 7일 조회수 기반 인기 선수, 강화 단계별 시세 | [docs/features/01-player-search-price.md](docs/features/01-player-search-price.md) |
| **팀 시뮬레이션** | 포메이션에 선수를 배치하면 팀컬러 효과·구단 가치·급여를 계산, 최근 경기 기록으로 내 스쿼드 가져오기 | [docs/features/02-team-sim.md](docs/features/02-team-sim.md) |
| **개봉 시뮬레이터** | 실제 이벤트 상점(열쇠·절구판·크리스탈 등)을 회차 설정만으로 재현해 확률표대로 뽑아 보기 | [docs/features/03-pack-sim.md](docs/features/03-pack-sim.md) |
| **데이터 파이프라인** | 선수 메타 변경 감지, 9만 장 시세의 2층 순환 수집, 클럽 경력 갱신 | [docs/features/04-data-pipeline.md](docs/features/04-data-pipeline.md) |

이 밖에 커뮤니티(글·댓글·투표·스쿼드 첨부·익명·신고·차단)가 있습니다. 앱 스토어 UGC 요건을 맞추는 부분이라 공개본에는 넣지 않았습니다.

## 구조

```text
         Flutter 앱 (Android · iOS)
                  │  HTTPS
                  ▼
   FastAPI 서버 (컨테이너 서버리스, 서울)
        │                         │
        ▼                         ▼
 PostgreSQL (관리형, 서울)     이미지 CDN
        ▲
        │ 매시·매주 배치
 수집 배치 (GitHub Actions, 별도 레포)
```

자세한 설명은 [docs/architecture.md](docs/architecture.md)에 있습니다.

## 이 레포에서 먼저 볼 곳

1. **운영하며 겪은 장애 3건**: [docs/incidents/](docs/incidents/)
   - 간헐 500 → 커넥션 풀러 상한
   - Disk IO 경고 → 쿼리 통계 텍스트 비대(첫 수정이 왜 효과가 없었는지까지)
   - DB 인스턴스 멈춤 → 경고 메일만 보고 오진하지 않는 진단 순서
2. **9만 장 시세를 넥슨에 무리 없이 받는 스케줄러**: [crawler/scheduling.py](crawler/scheduling.py)
3. **회차 설정으로 이벤트 상점을 재현하는 엔진**: [app/lib/feature/pack_sim/domain/flow_engine.dart](app/lib/feature/pack_sim/domain/flow_engine.dart), [server/spend/](server/spend/)
4. **예산 안에서 자리별 비중을 지키는 스쿼드 추천(개발 중)**: [server/squad_recommend/optimizer.py](server/squad_recommend/optimizer.py)
5. **코딩 에이전트와 일하는 방식**: [docs/ai-workflow.md](docs/ai-workflow.md)

## 기술 선택

| 선택 | 이유 |
|---|---|
| FastAPI + SQLAlchemy | 혼자 빠르게 만들고 고치기 좋습니다. 요청·응답 스키마가 pydantic 하나로 정리됩니다. |
| 관리형 PostgreSQL(무료 플랜) | 비용을 0에 가깝게 두려고 골랐습니다. 대신 500MB 용량과 Disk IO 예산이 제약이 되어 시세 저장 구조를 두 번 바꿨습니다. |
| 트랜잭션 모드 커넥션 풀러 | 서버리스 인스턴스가 늘었다 줄었다 해도 DB 접속 상한에 걸리지 않게 했습니다(장애 01). |
| 컨테이너 서버리스 | 트래픽이 적은 시간에 비용이 들지 않습니다. 콜드 스타트 DDL은 버전 마커로 건너뜁니다. |
| GitHub Actions 배치 | 수집 배치를 서버와 떼어 놓아 서버 비용과 장애가 서로 번지지 않게 했습니다. |
| Flutter + Riverpod | 한 코드로 두 스토어에 냅니다. 도메인 로직은 Flutter에 의존하지 않게 `domain/`에 따로 둡니다. |

## 디렉터리

```text
server/     FastAPI 서버의 기능 로직 (players · prices · squads · squad_import · squad_recommend · spend)
crawler/    시세 수집 스케줄링 (별도 크롤러 레포에서 순수 로직만 발췌)
app/        Flutter 앱의 domain 로직과 디자인 토큰 (화면 코드는 뺐음)
docs/       기능 설계, 장애 기록, 작업 방식
```

## 테스트

```bash
cd server  && python -m unittest discover -s tests   # 132개
cd crawler && python -m unittest discover -s tests   # 26개
```

전체 레포 열람이 필요하면 요청해 주세요.
