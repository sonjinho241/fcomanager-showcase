# models.py
from sqlalchemy import BigInteger, Boolean, CHAR, Column, Date, DateTime, Index, Integer, PrimaryKeyConstraint, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.sql import func

from database import Base, PLAYER_SCHEMA


class Player(Base):
    __tablename__ = "players"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    id = Column(BigInteger, primary_key=True)
    spid = Column(BigInteger, nullable=False)
    name = Column(String, nullable=False)
    season_id = Column(SmallInteger, nullable=False)
    nation_id = Column(Integer)

    main_position = Column(String, nullable=False)
    sub_positions = Column(ARRAY(String), nullable=False)
    main_ovr = Column(SmallInteger, nullable=False)
    pay = Column(SmallInteger, nullable=False)

    height = Column(SmallInteger)
    weight = Column(SmallInteger)
    body_type = Column(String)
    skill_moves = Column(SmallInteger)
    weak_foot = Column(SmallInteger)
    preferred_foot = Column(CHAR)

    pace = Column(SmallInteger)
    acceleration = Column(SmallInteger)
    finishing = Column(SmallInteger)
    shot_power = Column(SmallInteger)
    long_shot = Column(SmallInteger)
    positioning = Column(SmallInteger)
    volley = Column(SmallInteger)
    penalty_kick = Column(SmallInteger)

    short_pass = Column(SmallInteger)
    vision = Column(SmallInteger)
    crossing = Column(SmallInteger)
    long_pass = Column(SmallInteger)
    free_kick = Column(SmallInteger)
    curve = Column(SmallInteger)

    dribble = Column(SmallInteger)
    ball_control = Column(SmallInteger)
    agility = Column(SmallInteger)
    balance = Column(SmallInteger)
    reactions = Column(SmallInteger)

    marking = Column(SmallInteger)
    tackle = Column(SmallInteger)
    interception = Column(SmallInteger)
    heading = Column(SmallInteger)
    sliding_tackle = Column(SmallInteger)

    strength = Column(SmallInteger)
    stamina = Column(SmallInteger)
    aggression = Column(SmallInteger)
    jumping = Column(SmallInteger)
    composure = Column(SmallInteger)

    gk_diving = Column(SmallInteger)
    gk_handling = Column(SmallInteger)
    gk_kick = Column(SmallInteger)
    gk_reflexes = Column(SmallInteger)
    gk_positioning = Column(SmallInteger)

    trait_ids = Column(ARRAY(SmallInteger), nullable=False)
    team_color_ids = Column(ARRAY(SmallInteger), nullable=False)

    # 선수 상세 페이지 누적 조회수. 인기 선수 랭킹의 기준값.
    view_count = Column(BigInteger, nullable=False, server_default="0")

    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)
    content_hash = Column(Text)

    # 라이브 퍼포먼스(금 11:00 KST)로 바뀐 최근 OVR 변동량(부호 포함)과 그 시각.
    # 선수 디테일 이름 옆 ▲/▼ 인디케이터용. 금요일 풀크롤이 해시 diff 로 바뀐 카드에만
    # 기록한다(delta==0 이면 미변경). 콘텐츠 해시엔 포함하지 않아 크롤 change-detection 무영향.
    ovr_change = Column(SmallInteger)
    ovr_changed_at = Column(DateTime)

    # 넥슨이 spid.json 에서 내린 카드처럼 검색에 띄우지 않을 카드. 행은 지우지 않는다 —
    # 상세 조회와 저장된 스쿼드 복원(spid lookup)은 그대로 되고, 목록성 조회만 거른다.
    hidden = Column(Boolean, nullable=False, server_default="false")


# -----------------------------
# PlayerViewDaily 테이블 (인기 선수 "트렌딩" 랭킹용 일별 조회수)
# -----------------------------
# 누적 view_count 하나로는 "최근/급상승"을 구분할 수 없으므로, 조회를 날짜(KST)별로
# 쪼개 쌓는다. 선수 상세를 열 때 increment_player_view 가 오늘 버킷을 +1 upsert 한다.
# get_popular_players 는 최근 창(7일)의 조회를 오래된 날일수록 감쇠(0.5)시켜 합산한
# 점수로 순위를 매긴다 → 창이 매일 미끄러져 목록이 날마다 재편되고, 지금 뜨는 선수가
# 위로 온다. 조회가 실제로 발생한 선수·날짜만 쌓이므로 테이블은 아주 작게 유지된다.
class PlayerViewDaily(Base):
    __tablename__ = "player_view_daily"
    __table_args__ = (
        Index("ix_player_view_daily_date", "view_date"),
        {"schema": PLAYER_SCHEMA},
    )

    player_id = Column(BigInteger, primary_key=True)
    view_date = Column(Date, primary_key=True)  # KST 기준 날짜
    views = Column(Integer, nullable=False, server_default="0")


class Spid(Base):
    __tablename__ = "spid"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    spid = Column(BigInteger, primary_key=True)
    name = Column(String, nullable=False)
    crawled = Column(Boolean, nullable=False, default=False)
    crawled_at = Column(DateTime)


# -----------------------------
# PlayerCareer 테이블 (실존 선수의 클럽 경력)
# -----------------------------
# 클럽 경력은 카드(spid)가 아니라 "실존 선수"의 속성이다. spid = 시즌(앞3) + pid(뒤6)
# 이고, 같은 pid 는 시즌이 달라도 동일 인물이라 클럽 경력이 같다. 따라서 spid 단위가
# 아니라 pid(= spid % 1000000) 단위로 한 번만 크롤링해 저장한다(중복 크롤 제거).
#  - career: [{"year": "1993 ~ 2003", "club": "맨체스터 유나이티드", "loan": false}, ...]
#            (넥슨 PlayerInfo 페이지 순서 = 최신→과거)
# 조회 시엔 players.spid % 1000000 = player_career.pid 로 조인한다.
class PlayerCareer(Base):
    __tablename__ = "player_career"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    pid = Column(Integer, primary_key=True)  # spid 뒤 6자리(실존 선수 고유 번호)
    career = Column(JSONB, nullable=False)
    crawled_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SeasonId(Base):
    __tablename__ = "seasonid"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    season_id = Column(Integer, primary_key=True)
    class_name = Column(String, nullable=False)
    season_img = Column(Text)


class SeasonDisplay(Base):
    """클래스 필터 줄 배치 오버라이드. 앱 하드코딩 순서를 시즌 단위로 덮어쓴다(운영자가
    SQL 로 직접 관리, 앱 업데이트 없이 신규 시즌 위치를 바꾸기 위한 것)."""

    __tablename__ = "season_display"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    season_id = Column(Integer, primary_key=True)
    display_row = Column(Integer, nullable=False)
    display_position = Column(Integer, nullable=False, default=0)
    search_opt_in_only = Column(Boolean, nullable=False, default=False)
    note = Column(Text)
    # 2026-10 개편 배치(클래스 필터 개편 이후 앱). display_row/position 은 구버전 앱 전용으로 얼려 두고,
    # 새 앱은 덩어리(icon·recent·award·league·competition)·덩어리 안 순서·지난 클래스 여부를 쓴다.
    display_group = Column(Text)
    group_position = Column(Integer, nullable=False, default=0)
    is_legacy = Column(Boolean, nullable=False, default=False)


class SeasonDisplaySection(Base):
    """클래스 필터 덩어리(섹션). (덩어리 키, 지난 클래스 여부)마다 한 줄로, 운영자가 콘솔에서
    추가·삭제·순서 변경한다. 행이 없는 기본 덩어리(icon·recent 등)는 앱 기본값으로 그린다."""

    __tablename__ = "season_display_section"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    display_group = Column(Text, primary_key=True)
    is_legacy = Column(Boolean, primary_key=True)
    title = Column(Text, nullable=False)
    note = Column(Text)  # 제목 뒤 옅은 보조 문구(" · 최신순" 의 "최신순"). 없으면 생략
    position = Column(Integer, nullable=False, default=0)  # 같은 영역(주요/지난) 안 순서
    series_gap = Column(Boolean, nullable=False, default=False)  # 시리즈 사이만 띄우기


class Nation(Base):
    __tablename__ = "nations"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    image_url = Column(Text)
    # 대륙 필터용. 데이터센터 상세필터에서 국가명으로 매칭해 채운다(continents.id 참조).
    continent_id = Column(Integer)


# -----------------------------
# 리그 / 클럽 / 대륙 (데이터센터 상세필터 분류)
# -----------------------------
# 넥슨 공식 static 메타에는 리그/팀이 없어, https://fconline.nexon.com/datacenter 의
# 상세필터 셀렉터(리그·클럽·대륙·국적)를 1회 크롤해 채운다(scripts/crawl_leagues_clubs.py).
# id 는 데이터센터가 부여한 번호를 그대로 쓴다(내부 일관성용). 선수↔클럽 연결은
# 카드 데이터가 아니라 실존 선수 클럽경력(player_career)의 클럽명으로 잇는다.
class Continent(Base):
    __tablename__ = "continents"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)


class League(Base):
    __tablename__ = "leagues"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)


class Club(Base):
    __tablename__ = "clubs"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    league_id = Column(Integer, nullable=False)


# 실존 선수(pid)가 뛴 클럽 목록(클럽경력에서 파생). 리그/팀·현역 필터의 조인 대상.
#  - is_current: 그 클럽이 현재 소속인지(클럽경력 최신 항목의 연도가 "2020 ~"처럼 끝이
#    열려 있으면 현역이고, 그 클럽이 현재 소속). pid 당 최대 하나만 true.
# (pid, club_id) 를 PK 로 둬 같은 클럽 재입단(임대 복귀 등)은 자연히 한 행으로 합친다.
class PlayerCareerClub(Base):
    __tablename__ = "player_career_clubs"
    __table_args__ = (
        PrimaryKeyConstraint("pid", "club_id"),
        {"schema": PLAYER_SCHEMA},
    )

    pid = Column(Integer, nullable=False)
    club_id = Column(Integer, nullable=False)
    league_id = Column(Integer, nullable=False)
    is_current = Column(Boolean, nullable=False, server_default="false")


class TeamColor(Base):
    __tablename__ = "team_colors"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    team_color_type = Column(String, nullable=False)
    # 데이터센터 목록의 엠블럼 이미지(구단 crest·국기·특수 배지). 없으면 None.
    icon_url = Column(String, nullable=True)


class TeamColorBonus(Base):
    __tablename__ = "team_color_bonuses"
    __table_args__ = (
        PrimaryKeyConstraint("team_color_id", "tier", "stat_key"),
        {"schema": PLAYER_SCHEMA},
    )

    team_color_id = Column(SmallInteger, nullable=False)
    tier = Column(SmallInteger, nullable=False)
    stat_key = Column(String(30), nullable=False)
    stat_value = Column(SmallInteger, nullable=False)


class TeamColorTierRequirement(Base):
    __tablename__ = "team_color_tier_requirements"
    __table_args__ = (
        PrimaryKeyConstraint("team_color_id", "tier"),
        {"schema": PLAYER_SCHEMA},
    )

    team_color_id = Column(SmallInteger, nullable=False)
    tier = Column(SmallInteger, nullable=False)
    required_players = Column(SmallInteger, nullable=False)


class Trait(Base):
    __tablename__ = "traits"
    __table_args__ = {"schema": PLAYER_SCHEMA}

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    image_url = Column(Text)
    description = Column(Text)
