# 아키텍처

## 구성 요소

| 구성 요소 | 역할 |
|---|---|
| Flutter 앱 | 검색·팀 시뮬·개봉 시뮬·커뮤니티 화면. 개봉 시뮬의 추첨은 기기에서 합니다. |
| FastAPI 서버 | 선수·시세 조회, 스쿼드 저장, 개봉 시뮬 회차·확률 트리 제공, 커뮤니티. 컨테이너 서버리스로 서울 리전에 띄웁니다. |
| PostgreSQL | 관리형 무료 플랜(서울). 스키마를 기능별로 나눕니다(`player`, `spend`, `app_user`, `community` 등). |
| 이미지 CDN | 업로드 이미지와 일부 외부 이미지를 경유합니다. |
| 수집 배치 | 별도 레포의 GitHub Actions. 선수 메타·시세·클럽 경력을 넥슨 공개 페이지와 Open API에서 받아 DB에 씁니다. |

## 서버 레이어

```text
main → app_factory → <feature>/router → <feature>/crud → models / database
                          │
                          └→ <feature>/schemas
```

- `router`: HTTP 계약과 의존성 주입만 맡습니다. 쿼리를 만들지 않습니다(공개본에서는 뺌).
- `crud` / `service`: 쿼리와 비즈니스 로직.
- `policy`, `optimizer` 같은 파일은 DB·HTTP를 모르는 순수 로직이라 단위 테스트로 검증합니다.

## 앱 레이어

```text
pages / widgets → providers → repositories
       │              │
       └──────────────┴──→ domain / models
```

- `domain/`은 Flutter·Riverpod·HTTP·저장소를 import하지 않습니다. 이 레포의 `app/`에는 이 부분만 넣었습니다.
- 디자인 토큰은 `core/theme` 한곳에 둡니다. 라이트/다크 두 테마를 모두 지원하므로 색은 하드코딩하지 않습니다.

## 운영 제약과 대응

| 제약 | 대응 |
|---|---|
| DB 용량 500MB | 시세 히스토리(약 27GB)는 저장하지 않습니다. 상세 화면은 조회 시점에 받아 짧게 캐시하고, 필터·시뮬에 필요한 최신값만 카드당 한 행으로 둡니다. |
| DB 접속 상한 | 트랜잭션 모드 풀러 + 인스턴스당 작은 풀([장애 01](incidents/01-pooler-client-limit.md)) |
| Disk IO 예산 | 대량 쿼리의 배열은 문자열 하나로 바인드합니다([장애 02](incidents/02-pgss-text-bloat.md)). |
| 콜드 스타트 | 시작할 때 DDL은 멱등 SQL로 돌리되, 버전 마커가 같으면 통째로 건너뜁니다. |
| 서버 송신 비용 | 응답 압축. 개발용 호출도 압축 헤더를 강제합니다([작업 방식](ai-workflow.md)). |
| 외부 사이트 부하 | 수집은 초당 요청 상한과 공동 백오프를 지키며 몇 시간에 걸쳐 나눠 받습니다([데이터 파이프라인](features/04-data-pipeline.md)). |
