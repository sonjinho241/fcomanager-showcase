# schemas.py
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from players import crud
from players.season_image import season_image_url


class SeasonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    season_id: int
    class_name: str
    season_img: Optional[str] = None
    # 클래스 필터 줄 배치 오버라이드(player.season_display). 행이 없으면 None → 앱은
    # 하드코딩 순서를 그대로 쓴다. meta 의 seasons 에서만 채우고 PlayerResponse.season 은 None.
    display_row: Optional[int] = None
    display_position: Optional[int] = None
    search_opt_in_only: Optional[bool] = None
    # 개편 배치(클래스 필터 개편 이후 앱). 덩어리 키(icon·recent·award·league·competition), 덩어리 안
    # 순서, 지난 클래스(접힌 영역) 여부. 행이 없으면 None → 앱은 recent 맨 앞에 둔다.
    display_group: Optional[str] = None
    group_position: Optional[int] = None
    is_legacy: Optional[bool] = None
    # 크롤된 선수 수. 0이면 앱이 클래스 카드를 숨긴다(출시 당일 시즌 행만 먼저 들어온 상태).
    player_count: Optional[int] = None

    # 넥슨 자사망이 막힌 네트워크에서도 시즌 이미지가 뜨도록 CDN 경유 주소로 바꿔
    # 내려준다. DB 값은 원본 그대로 두고 여기서만 변환한다(players/season_image.py).
    # SeasonResponse 를 쓰는 곳이 PlayerResponse.season 과 meta 의 seasons 둘뿐이라,
    # 이 한 곳이면 전부 덮인다.
    @field_validator("season_img")
    @classmethod
    def _to_cdn_url(cls, value: Optional[str]) -> Optional[str]:
        return season_image_url(value)


class NationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    image_url: Optional[str] = None
    continent_id: Optional[int] = None


class ContinentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class LeagueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ClubResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    league_id: int


class ClassSectionResponse(BaseModel):
    """클래스 필터 덩어리(운영자 콘솔 편집). 목록에 없는 기본 덩어리는 앱 기본값으로 그린다."""
    display_group: str
    is_legacy: bool
    title: str
    note: Optional[str] = None
    position: int = 0
    series_gap: bool = False


class TraitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    image_url: Optional[str] = None
    description: Optional[str] = None


class TeamColorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    team_color_type: str
    max_tier: int = 0
    tier_requirements: dict[int, int] = Field(default_factory=dict)
    # 관계컬러만: 멤버 카드 전부가 함께 가진 소속컬러 id. 그 밖의 종류는 빈 목록.
    related_club_ids: List[int] = Field(default_factory=list)
    # 데이터센터 목록의 엠블럼 이미지. 아직 크롤되지 않았으면 None.
    icon_url: Optional[str] = None


class TeamColorSelectionRequest(BaseModel):
    team_color_id: int
    tier: int = Field(ge=1, le=4)


class TeamColorBonusLookupRequest(BaseModel):
    selections: List[TeamColorSelectionRequest] = Field(default_factory=list)


class TeamColorBonusLookupResponse(BaseModel):
    stat_bonuses: dict[str, int] = Field(default_factory=dict)


class ClubCareerEntry(BaseModel):
    year: str          # "1993 ~ 2003"
    club: str          # "맨체스터 유나이티드"
    loan: bool = False  # 임대 여부


class PlayerResponse(BaseModel):
    id: int
    spid: int
    name: str
    season_id: int
    nation_id: Optional[int] = None

    main_position: str
    sub_positions: List[str]
    main_ovr: int
    pay: int

    # 라이브 퍼포먼스로 바뀐 최근 OVR 변동량(부호 포함)과 그 시각. 선수 디테일 이름 옆
    # ▲/▼ 인디케이터용. 변동 없는 선수/신규 선수는 null.
    ovr_change: Optional[int] = None
    ovr_changed_at: Optional[datetime] = None

    height: Optional[int] = None
    weight: Optional[int] = None
    body_type: Optional[str] = None
    skill_moves: Optional[int] = None
    weak_foot: Optional[int] = None
    preferred_foot: Optional[str] = None

    pace: Optional[int] = None
    acceleration: Optional[int] = None
    finishing: Optional[int] = None
    shot_power: Optional[int] = None
    long_shot: Optional[int] = None
    positioning: Optional[int] = None
    volley: Optional[int] = None
    penalty_kick: Optional[int] = None

    short_pass: Optional[int] = None
    vision: Optional[int] = None
    crossing: Optional[int] = None
    long_pass: Optional[int] = None
    free_kick: Optional[int] = None
    curve: Optional[int] = None

    dribble: Optional[int] = None
    ball_control: Optional[int] = None
    agility: Optional[int] = None
    balance: Optional[int] = None
    reactions: Optional[int] = None

    marking: Optional[int] = None
    tackle: Optional[int] = None
    interception: Optional[int] = None
    heading: Optional[int] = None
    sliding_tackle: Optional[int] = None

    strength: Optional[int] = None
    stamina: Optional[int] = None
    aggression: Optional[int] = None
    jumping: Optional[int] = None
    composure: Optional[int] = None

    gk_diving: Optional[int] = None
    gk_handling: Optional[int] = None
    gk_kick: Optional[int] = None
    gk_reflexes: Optional[int] = None
    gk_positioning: Optional[int] = None

    trait_ids: List[int]
    team_color_ids: List[int]
    traits: List[TraitResponse] = Field(default_factory=list)
    team_colors: List[TeamColorResponse] = Field(default_factory=list)

    # 선수 상세 페이지 누적 조회수 (인기 선수 랭킹 기준)
    view_count: int = 0

    season: Optional[SeasonResponse] = None
    nation: Optional[NationResponse] = None

    # 실존 선수(pid = spid % 1000000)의 클럽 경력. 상세 조회에서만 채워진다.
    career: List[ClubCareerEntry] = Field(default_factory=list)

    # 강화단계가 지정된 검색에서만 채워진다(해당 강화단계의 최신 시세).
    latest_price: Optional[int] = None
    latest_price_strong: Optional[int] = None
    latest_price_date: Optional[str] = None

    created_at: datetime
    updated_at: datetime


class PlayerLookupRequest(BaseModel):
    """저장된 스쿼드를 되살릴 때 쓰는 spid 묶음 조회.

    스쿼드는 선수 데이터를 복사해 두지 않고 spid 만 들고 있다. 화면을 그리려면
    카드 정보를 한 번에 받아야 해서, 선수당 한 번씩 /players/{id} 를 부르는 대신
    이 경로로 묶어 조회한다.
    """

    spids: List[int] = Field(default_factory=list, max_length=crud.MAX_LOOKUP_SPIDS)


class PlayerLookupResponse(BaseModel):
    items: List[PlayerResponse]


class PlayerSearchResponse(BaseModel):
    items: List[PlayerResponse]
    limit: int
    has_next: bool
    next_cursor: Optional[str] = None


class PlayerNameSuggestionsResponse(BaseModel):
    names: List[str]


class PopularPlayersResponse(BaseModel):
    items: List[PlayerResponse]


class PlayerViewResponse(BaseModel):
    # 조회수 1 증가 후의 누적 조회수
    view_count: int


class PlayerMetaResponse(BaseModel):
    seasons: List[SeasonResponse]
    nations: List[NationResponse]
    traits: List[TraitResponse]
    team_colors: List[TeamColorResponse]
    positions: List[str]
    continents: List[ContinentResponse] = Field(default_factory=list)
    leagues: List[LeagueResponse] = Field(default_factory=list)
    clubs: List[ClubResponse] = Field(default_factory=list)
    class_sections: List[ClassSectionResponse] = Field(default_factory=list)


# --- 팀컬러별 포지션별 인기 선수 (랭커 스쿼드 집계) ---------------------------
class TeamColorUsagePlayer(BaseModel):
    spid: int
    player_name: Optional[str] = None
    # 이 팀컬러 덱에서 이 자리에 이 선수를 쓴 랭커 수
    user_cnt: int
    # 그 자리를 채운 랭커 수 대비 점유율(0~1)
    share: float
    avg_build_up: float


class TeamColorUsagePosition(BaseModel):
    # FW / CAM / WING / CM / CDM / CB / FB / GK
    position_group: str
    position_user_cnt: int
    players: List[TeamColorUsagePlayer]


class TeamColorUsageResponse(BaseModel):
    collected_on: date
    team_color_name: str
    team_color_id: Optional[int] = None
    # 이 팀컬러 덱을 쓴 랭커 수
    ranker_cnt: int
    positions: List[TeamColorUsagePosition]


class TeamColorUsageRanking(BaseModel):
    team_color_name: str
    team_color_id: Optional[int] = None
    ranker_cnt: int


class TeamColorUsageRankingResponse(BaseModel):
    collected_on: date
    items: List[TeamColorUsageRanking]
