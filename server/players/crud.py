# crud.py
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import (
    Date,
    String,
    and_,
    asc,
    case,
    cast,
    delete,
    desc,
    func,
    literal,
    or_,
    select,
    text,
    update,
)
from sqlalchemy import BigInteger
from sqlalchemy.dialects.postgresql import ARRAY as pg_array
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import PLAYER_SCHEMA, any_of, pg_array_literal
from prices.price_rows import price_rows
from . import career_crud, models


logger = logging.getLogger(__name__)


MAIN_POSITION_GROUPS = {
    "FW": ["ST", "CF", "LW", "RW"],
    "MF": ["CAM", "CM", "LM", "RM", "CDM"],
    "DF": ["LB", "RB", "LWB", "RWB", "CB", "SW"],
    "GK": ["GK"],
}


# 강화단계별 오버롤 상승치. 강화는 모든 능력치를 같은 정수만큼 올리므로,
# 가중평균을 내림한 오버롤도 정확히 이 값만큼 오른다 → main_ovr 에 더하면 된다.
# (프론트 attribute_calculator.dart 의 enhancementAttributeBonus 와 동일해야 한다.)
ENHANCEMENT_OVR_BONUS = {
    1: 0, 2: 1, 3: 2, 4: 4, 5: 6, 6: 8, 7: 11,
    8: 15, 9: 17, 10: 19, 11: 21, 12: 24, 13: 27,
}


# 목록성 조회(검색·자동완성·인기·메타 집계)에서 숨긴 카드를 뺀다. 상세 조회와 spid
# lookup 은 일부러 거르지 않는다 — 링크나 저장된 스쿼드로 이미 들고 있는 카드는 보여야 한다.
_VISIBLE = models.Player.hidden.is_(False)


PLAYER_COLUMNS = [
    "id",
    "spid",
    "name",
    "season_id",
    "nation_id",
    "main_position",
    "sub_positions",
    "main_ovr",
    "pay",
    "height",
    "weight",
    "body_type",
    "skill_moves",
    "weak_foot",
    "preferred_foot",
    "pace",
    "acceleration",
    "finishing",
    "shot_power",
    "long_shot",
    "positioning",
    "volley",
    "penalty_kick",
    "short_pass",
    "vision",
    "crossing",
    "long_pass",
    "free_kick",
    "curve",
    "dribble",
    "ball_control",
    "agility",
    "balance",
    "reactions",
    "marking",
    "tackle",
    "interception",
    "heading",
    "sliding_tackle",
    "strength",
    "stamina",
    "aggression",
    "jumping",
    "composure",
    "gk_diving",
    "gk_handling",
    "gk_kick",
    "gk_reflexes",
    "gk_positioning",
    "trait_ids",
    "team_color_ids",
    "view_count",
    "ovr_change",
    "ovr_changed_at",
    "created_at",
    "updated_at",
]

# 강화/적응/강화컬러/팀컬러로 "상승된 능력치" 기준 검색이 가능한 능력치 컬럼들.
# (강화·적응·팀컬러는 모든 능력치를 같은 정수만큼 올리고, 강화컬러는 일부 능력치만 올린다.)
# 키/약발/급여 등은 강화로 오르지 않으므로 제외한다.
BOOSTABLE_STAT_COLUMNS = {
    "pace",
    "acceleration",
    "finishing",
    "shot_power",
    "long_shot",
    "positioning",
    "volley",
    "penalty_kick",
    "short_pass",
    "vision",
    "crossing",
    "long_pass",
    "free_kick",
    "curve",
    "dribble",
    "ball_control",
    "agility",
    "balance",
    "reactions",
    "marking",
    "tackle",
    "interception",
    "heading",
    "sliding_tackle",
    "strength",
    "stamina",
    "aggression",
    "jumping",
    "composure",
    "gk_diving",
    "gk_handling",
    "gk_kick",
    "gk_reflexes",
    "gk_positioning",
}

# team_color_bonuses.stat_key 는 player 컬럼명과 표기가 다르다(크롤러 stat_map 기준).
# 강화컬러(물결) 보너스를 능력치 컬럼에 더하려면 이 매핑으로 변환한다.
# 'all_stats_flat'/'all_stats_percent' 는 별도 처리(전체 가산/무시).
STAT_KEY_TO_COLUMN = {
    "speed": "pace",
    "pace": "pace",
    "acceleration": "acceleration",
    "shoot": "finishing",
    "finishing": "finishing",
    "shoot_power": "shot_power",
    "shot_power": "shot_power",
    "long_shoot": "long_shot",
    "long_shot": "long_shot",
    "volley": "volley",
    "penalty": "penalty_kick",
    "penalty_kick": "penalty_kick",
    "positioning": "positioning",
    "short_pass": "short_pass",
    "vision": "vision",
    "crossing": "crossing",
    "long_pass": "long_pass",
    "fk_accuracy": "free_kick",
    "free_kick": "free_kick",
    "curve": "curve",
    "dribble": "dribble",
    "ball_control": "ball_control",
    "agility": "agility",
    "balance": "balance",
    "reaction": "reactions",
    "reactions": "reactions",
    "marking": "marking",
    "tackle": "tackle",
    "interception": "interception",
    "heading": "heading",
    "sliding_tackle": "sliding_tackle",
    "strength": "strength",
    "stamina": "stamina",
    "aggression": "aggression",
    "jumping": "jumping",
    "composure": "composure",
    "gk_dive": "gk_diving",
    "gk_diving": "gk_diving",
    "gk_handling": "gk_handling",
    "gk_kicking": "gk_kick",
    "gk_kick": "gk_kick",
    "gk_reflex": "gk_reflexes",
    "gk_reflexes": "gk_reflexes",
    "gk_positioning": "gk_positioning",
}


NUMERIC_FILTER_COLUMNS = {
    "main_ovr",
    "pay",
    "height",
    "weight",
    "skill_moves",
    "weak_foot",
    "pace",
    "acceleration",
    "finishing",
    "shot_power",
    "long_shot",
    "positioning",
    "volley",
    "penalty_kick",
    "short_pass",
    "vision",
    "crossing",
    "long_pass",
    "free_kick",
    "curve",
    "dribble",
    "ball_control",
    "agility",
    "balance",
    "reactions",
    "marking",
    "tackle",
    "interception",
    "heading",
    "sliding_tackle",
    "strength",
    "stamina",
    "aggression",
    "jumping",
    "composure",
    "gk_diving",
    "gk_handling",
    "gk_kick",
    "gk_reflexes",
    "gk_positioning",
}

SORT_COLUMNS = NUMERIC_FILTER_COLUMNS | {"id", "name", "season_id", "nation_id"}

SEARCH_SORT_COLUMNS = {
    "overall": "main_ovr",
    "height": "height",
    "weight": "weight",
    "pay": "pay",
    **{column_name: column_name for column_name in BOOSTABLE_STAT_COLUMNS},
}
SEARCH_SORT_KEYS = set(SEARCH_SORT_COLUMNS) | {"price"}
SEARCH_SORT_NULL_LOW = -1
SEARCH_SORT_NULL_HIGH = 1_000_000_000


def body_type_match_targets(
    body_types: Optional[list[str]], body_type_unique: bool
) -> set[str]:
    """체형 필터가 비교할 공백 제거 문자열 집합을 만든다.

    "고유 체형만 보기"를 켜면 (고유) 체형만, 끄면 일반 체형과
    (고유) 체형을 함께 포함한다.
    """
    targets: set[str] = set()
    for body_type in body_types or []:
        name = body_type.strip()
        if not name:
            continue
        targets.add(f"{name}(고유)".replace(" ", ""))
        if not body_type_unique:
            targets.add(name.replace(" ", ""))
    return targets


def normalize_search_sort(sort_by: Optional[str], sort_order: Optional[str]) -> tuple[str, str]:
    sort_key = (sort_by or "overall").strip().lower()
    if sort_key == "main_ovr":
        sort_key = "overall"
    if sort_key not in SEARCH_SORT_KEYS:
        raise HTTPException(status_code=400, detail="sort_by 값이 올바르지 않습니다.")

    order = (sort_order or "desc").strip().lower()
    if order not in {"asc", "desc"}:
        raise HTTPException(status_code=400, detail="sort_order 값이 올바르지 않습니다.")

    return sort_key, order


def _sort_null_value(sort_order: str) -> int:
    return SEARCH_SORT_NULL_HIGH if sort_order == "asc" else SEARCH_SORT_NULL_LOW


def _coalesced_player_sort_expr(sort_key: str, sort_order: str):
    column = getattr(models.Player, SEARCH_SORT_COLUMNS[sort_key])
    return func.coalesce(column, _sort_null_value(sort_order))


def _player_sort_value(player: models.Player, sort_key: str, sort_order: str) -> int:
    column_name = SEARCH_SORT_COLUMNS[sort_key]
    value = getattr(player, column_name)
    if value is None:
        return _sort_null_value(sort_order)
    return int(value)


def parse_player_cursor(cursor: Optional[str]) -> tuple[int, int] | None:
    if not cursor:
        return None

    try:
        ovr_text, spid_text = cursor.split(":", 1)
        return int(ovr_text), int(spid_text)
    except (AttributeError, ValueError):
        raise HTTPException(status_code=400, detail="cursor 형식이 올바르지 않습니다.")


def build_player_cursor(sort_value: int, spid: int) -> str:
    return f"{sort_value}:{spid}"


def parse_strong_cursor(cursor: Optional[str]) -> tuple[int, int, int] | None:
    """강화단계 범위 검색용 커서 'sort_value:spid:strong' 를 파싱한다."""
    if not cursor:
        return None

    try:
        ovr_text, spid_text, strong_text = cursor.split(":", 2)
        return int(ovr_text), int(spid_text), int(strong_text)
    except (AttributeError, ValueError):
        raise HTTPException(status_code=400, detail="cursor 형식이 올바르지 않습니다.")


def _apply_sort_cursor(
    query,
    sort_expr,
    sort_order: str,
    cursor: Optional[str],
):
    parsed_cursor = parse_player_cursor(cursor)
    if parsed_cursor is None:
        return query

    cursor_value, cursor_spid = parsed_cursor
    if sort_order == "asc":
        return query.filter(
            or_(
                sort_expr > cursor_value,
                and_(sort_expr == cursor_value, models.Player.spid > cursor_spid),
            )
        )

    return query.filter(
        or_(
            sort_expr < cursor_value,
            and_(sort_expr == cursor_value, models.Player.spid > cursor_spid),
        )
    )


def _apply_strong_sort_cursor(
    query,
    sort_expr,
    sort_order: str,
    strong_col,
    cursor: Optional[str],
):
    parsed_cursor = parse_strong_cursor(cursor)
    if parsed_cursor is None:
        return query

    cursor_value, cursor_spid, cursor_strong = parsed_cursor
    tie_breakers = or_(
        and_(sort_expr == cursor_value, models.Player.spid > cursor_spid),
        and_(
            sort_expr == cursor_value,
            models.Player.spid == cursor_spid,
            strong_col > cursor_strong,
        ),
    )
    if sort_order == "asc":
        return query.filter(or_(sort_expr > cursor_value, tie_breakers))

    return query.filter(or_(sort_expr < cursor_value, tie_breakers))


def _sort_order_by(sort_expr, sort_order: str):
    return asc(sort_expr) if sort_order == "asc" else desc(sort_expr)


def parse_numeric_filters(query_params: Any) -> dict[str, tuple[Optional[int], Optional[int]]]:
    filters: dict[str, tuple[Optional[int], Optional[int]]] = {}

    for key, raw_value in query_params.items():
        if key.startswith("min_"):
            operator = "min"
            column_name = key[4:]
        elif key.startswith("max_"):
            operator = "max"
            column_name = key[4:]
        else:
            continue

        if column_name not in NUMERIC_FILTER_COLUMNS:
            continue

        try:
            value = int(raw_value)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail=f"{key} 값은 숫자여야 합니다.")

        current_min, current_max = filters.get(column_name, (None, None))
        if operator == "min":
            filters[column_name] = (value, current_max)
        else:
            filters[column_name] = (current_min, value)

    return filters


def _apply_numeric_filters(query, numeric_filters: dict[str, tuple[Optional[int], Optional[int]]]):
    for column_name, (min_value, max_value) in numeric_filters.items():
        column = getattr(models.Player, column_name)
        if min_value is not None:
            query = query.filter(column >= min_value)
        if max_value is not None:
            query = query.filter(column <= max_value)
    return query


def parse_boosted_filters(
    query_params: Any,
) -> dict[str, tuple[Optional[int], Optional[int]]]:
    """`min_attr_<col>` / `max_attr_<col>` 를 능력치 이상/이하 필터로 파싱한다.

    여기서 들어오는 값은 강화/적응/강화컬러/팀컬러까지 반영한 "상승된 능력치" 기준
    임계값이다. 실제 비교는 search_players 에서 보너스만큼 임계값을 낮춰 원본 컬럼에
    적용한다(인덱스를 그대로 쓰기 위함).
    """
    filters: dict[str, tuple[Optional[int], Optional[int]]] = {}

    for key, raw_value in query_params.items():
        if key.startswith("min_attr_"):
            operator = "min"
            column_name = key[len("min_attr_"):]
        elif key.startswith("max_attr_"):
            operator = "max"
            column_name = key[len("max_attr_"):]
        else:
            continue

        if column_name not in BOOSTABLE_STAT_COLUMNS:
            continue

        try:
            value = int(raw_value)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail=f"{key} 값은 숫자여야 합니다.")

        current_min, current_max = filters.get(column_name, (None, None))
        if operator == "min":
            filters[column_name] = (value, current_max)
        else:
            filters[column_name] = (current_min, value)

    return filters


def compute_boost_offsets(
    db: Session,
    adaptation: Optional[int],
    enhance_color_id: Optional[int],
    enhance_color_tier: Optional[int],
    team_color_flat: Optional[int],
) -> tuple[int, dict[str, int]]:
    """강화단계를 제외한 능력치 상승분을 (전체 가산, 능력치별 가산)으로 계산한다.

    - 적응 5단계: 전체 +4 (프론트 adaptationAttributeBonus 와 동일)
    - 팀컬러: 전체 +0~+9 (DB 소속컬러가 아니라 단순 전체 플랫 가산)
    - 강화컬러(물결): team_color_bonuses 조회. 'all_stats_flat' 은 전체 가산,
      특정 stat_key 는 해당 능력치 컬럼에만 가산. 'all_stats_percent' 는 선형 역변환이
      불가능하고 강화컬러 물결엔 사실상 없으므로 무시한다.
    강화단계 보너스는 단계마다 달라 여기서 더하지 않고 호출부에서 단계별로 더한다.
    """
    flat = 0
    if adaptation == 5:
        flat += 4
    if team_color_flat:
        flat += max(0, min(int(team_color_flat), 9))

    specific: dict[str, int] = {}
    if enhance_color_id and enhance_color_tier:
        bonuses = lookup_team_color_bonuses(db, [(enhance_color_id, enhance_color_tier)])
        for stat_key, value in bonuses.items():
            if stat_key == "all_stats_flat":
                flat += value
            elif stat_key == "all_stats_percent":
                continue
            else:
                column = STAT_KEY_TO_COLUMN.get(stat_key)
                if column in BOOSTABLE_STAT_COLUMNS:
                    specific[column] = specific.get(column, 0) + value

    return flat, specific


def _get_team_color_max_tiers(
    db: Session,
    team_color_ids: set[int] | list[int],
) -> dict[int, int]:
    if not team_color_ids:
        return {}

    rows = (
        db.query(
            models.TeamColorBonus.team_color_id,
            func.max(models.TeamColorBonus.tier),
        )
        .filter(any_of(models.TeamColorBonus.team_color_id, team_color_ids))
        .group_by(models.TeamColorBonus.team_color_id)
        .all()
    )
    return {team_color_id: max_tier for team_color_id, max_tier in rows}


def _get_team_color_tier_requirements(
    db: Session,
    team_color_ids: set[int] | list[int],
) -> dict[int, dict[int, int]]:
    if not team_color_ids:
        return {}

    rows = (
        db.query(
            models.TeamColorTierRequirement.team_color_id,
            models.TeamColorTierRequirement.tier,
            models.TeamColorTierRequirement.required_players,
        )
        .filter(any_of(models.TeamColorTierRequirement.team_color_id, team_color_ids))
        .all()
    )
    requirements: dict[int, dict[int, int]] = {}
    for team_color_id, tier, required_players in rows:
        requirements.setdefault(team_color_id, {})[tier] = required_players
    return requirements


def _serialize_team_color(
    team_color: models.TeamColor,
    max_tiers: dict[int, int],
    tier_requirements: dict[int, dict[int, int]] | None = None,
    related_club_ids: dict[int, list[int]] | None = None,
) -> dict[str, Any]:
    return {
        "id": team_color.id,
        "name": team_color.name,
        "team_color_type": team_color.team_color_type,
        "max_tier": max_tiers.get(team_color.id, 0),
        "tier_requirements": (tier_requirements or {}).get(team_color.id, {}),
        "related_club_ids": (related_club_ids or {}).get(team_color.id, []),
        "icon_url": team_color.icon_url,
    }


# 관계컬러 ↔ 소속컬러 연결. DB 에 따로 적혀 있지 않아, 관계컬러가 붙은 카드
# **전부**가 함께 가진 소속컬러를 그 관계컬러의 소속으로 본다. 일부 멤버만 거쳐 간
# 클럽(예: 블루문 기적의 우승의 발로텔리 → 리버풀)은 걸러진다.
#
# 카드 데이터는 목요일 크롤 때만 바뀌므로 meta(10분)보다 길게 들고 있는다.
_RELATION_CLUB_LINKS_SQL = text(
    "WITH relation_cards AS ("
    "  SELECT DISTINCT p.id AS player_id, rc.team_color_id AS relation_id"
    f'  FROM "{PLAYER_SCHEMA}".players p'
    "  CROSS JOIN LATERAL unnest(p.team_color_ids) AS rc(team_color_id)"
    f'  JOIN "{PLAYER_SCHEMA}".team_colors t'
    "    ON t.id = rc.team_color_id AND t.team_color_type = 'relation'"
    "  WHERE p.hidden IS FALSE"
    "), totals AS ("
    "  SELECT relation_id, COUNT(*) AS card_count"
    "  FROM relation_cards GROUP BY relation_id"
    "), pairs AS ("
    "  SELECT rc.relation_id, cc.team_color_id AS club_id,"
    "         COUNT(DISTINCT rc.player_id) AS card_count"
    "  FROM relation_cards rc"
    f'  JOIN "{PLAYER_SCHEMA}".players p ON p.id = rc.player_id'
    "  CROSS JOIN LATERAL unnest(p.team_color_ids) AS cc(team_color_id)"
    f'  JOIN "{PLAYER_SCHEMA}".team_colors t'
    "    ON t.id = cc.team_color_id AND t.team_color_type = 'club'"
    "  GROUP BY rc.relation_id, cc.team_color_id"
    ")"
    " SELECT pairs.relation_id, pairs.club_id"
    " FROM pairs JOIN totals ON totals.relation_id = pairs.relation_id"
    " WHERE pairs.card_count = totals.card_count"
)
_RELATION_CLUB_LINKS_TTL = timedelta(hours=6)
_relation_club_links_cache: dict[str, Any] = {"expires_at": None, "links": None}


def build_relation_club_links(
    rows: list[tuple[int, int]],
    tiered_club_ids: set[int],
) -> dict[int, list[int]]:
    """(관계컬러 id, 소속컬러 id) 쌍을 관계컬러별 소속 목록으로 묶는다.

    요구 인원이 없는 소속컬러(단일팀·단일국가)는 모든 카드에 붙어 있어 어느
    관계컬러에나 걸리므로 뺀다.
    """
    links: dict[int, list[int]] = {}
    for relation_id, club_id in rows:
        if club_id not in tiered_club_ids:
            continue
        links.setdefault(relation_id, []).append(club_id)
    return {relation_id: sorted(ids) for relation_id, ids in links.items()}


def _get_relation_club_links(
    db: Session,
    tier_requirements: dict[int, dict[int, int]],
) -> dict[int, list[int]]:
    now = datetime.now(timezone.utc)
    expires_at = _relation_club_links_cache["expires_at"]
    cached = _relation_club_links_cache["links"]
    if cached is not None and expires_at is not None and now < expires_at:
        return cached

    try:
        rows = [(int(r[0]), int(r[1])) for r in db.execute(_RELATION_CLUB_LINKS_SQL).all()]
    except SQLAlchemyError:
        # 연결은 부가 정보다. 실패해도 meta 자체는 내려간다.
        logger.exception("relation club links query failed")
        db.rollback()
        return cached or {}

    tiered_club_ids = {
        team_color_id
        for team_color_id, requirements in tier_requirements.items()
        if requirements
    }
    links = build_relation_club_links(rows, tiered_club_ids)
    _relation_club_links_cache["links"] = links
    _relation_club_links_cache["expires_at"] = now + _RELATION_CLUB_LINKS_TTL
    return links


def _lookup_maps(db: Session, players: list[models.Player]) -> dict[str, dict[int, Any]]:
    season_ids = {player.season_id for player in players}
    nation_ids = {player.nation_id for player in players if player.nation_id is not None}
    trait_ids = {trait_id for player in players for trait_id in (player.trait_ids or [])}
    team_color_ids = {
        team_color_id
        for player in players
        for team_color_id in (player.team_color_ids or [])
    }

    seasons = {}
    if season_ids:
        seasons = {
            season.season_id: season
            for season in db.query(models.SeasonId).filter(any_of(models.SeasonId.season_id, season_ids)).all()
        }

    nations = {}
    if nation_ids:
        nations = {
            nation.id: nation
            for nation in db.query(models.Nation).filter(any_of(models.Nation.id, nation_ids)).all()
        }

    traits = {}
    if trait_ids:
        traits = {
            trait.id: trait
            for trait in db.query(models.Trait).filter(any_of(models.Trait.id, trait_ids)).all()
        }

    team_colors = {}
    if team_color_ids:
        team_colors = {
            team_color.id: team_color
            for team_color in db.query(models.TeamColor).filter(any_of(models.TeamColor.id, team_color_ids)).all()
        }

    team_color_max_tiers = _get_team_color_max_tiers(db, team_color_ids)
    team_color_tier_requirements = _get_team_color_tier_requirements(db, team_color_ids)

    return {
        "seasons": seasons,
        "nations": nations,
        "traits": traits,
        "team_colors": team_colors,
        "team_color_max_tiers": team_color_max_tiers,
        "team_color_tier_requirements": team_color_tier_requirements,
    }


def _serialize_player(player: models.Player, lookups: dict[str, dict[int, Any]]) -> dict[str, Any]:
    data = {column: getattr(player, column) for column in PLAYER_COLUMNS}
    data["season"] = lookups["seasons"].get(player.season_id)
    data["nation"] = lookups["nations"].get(player.nation_id) if player.nation_id is not None else None
    data["traits"] = [
        lookups["traits"][trait_id]
        for trait_id in (player.trait_ids or [])
        if trait_id in lookups["traits"]
    ]
    data["team_colors"] = [
        _serialize_team_color(
            lookups["team_colors"][team_color_id],
            lookups["team_color_max_tiers"],
            lookups["team_color_tier_requirements"],
        )
        for team_color_id in (player.team_color_ids or [])
        if team_color_id in lookups["team_colors"]
    ]
    return data


def get_player_name_suggestions(
    db: Session,
    q: str,
    limit: int,
) -> list[str]:
    """이름 자동완성에 필요한 중복 없는 문자열만 가볍게 조회한다."""
    normalized_query = q.strip()
    if not normalized_query:
        return []

    # 사용자가 입력한 %, _ 를 LIKE 와일드카드가 아닌 일반 문자로 취급한다.
    escaped_query = (
        normalized_query.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
    contains_pattern = f"%{escaped_query}%"
    prefix_pattern = f"{escaped_query}%"
    normalized_lower = normalized_query.lower()
    match_priority = case(
        (func.lower(models.Player.name) == normalized_lower, 0),
        (models.Player.name.ilike(prefix_pattern, escape="\\"), 1),
        else_=2,
    )

    rows = (
        db.query(models.Player.name)
        .filter(_VISIBLE)
        .filter(models.Player.name.ilike(contains_pattern, escape="\\"))
        .group_by(models.Player.name)
        .order_by(
            match_priority.asc(),
            func.max(models.Player.main_ovr).desc(),
            models.Player.name.asc(),
        )
        .limit(limit)
        .all()
    )
    return [name for (name,) in rows if name]


def search_players(
    db: Session,
    q: Optional[str],
    main_position: Optional[str],
    main_position_group: Optional[str],
    positions: Optional[list[str]],
    sub_position: Optional[str],
    season_id: Optional[int],
    season_ids: Optional[list[int]],
    nation_id: Optional[int],
    continent_id: Optional[int],
    league_id: Optional[int],
    club_id: Optional[int],
    active_only: bool,
    trait_ids: Optional[list[int]],
    excluded_trait_ids: Optional[list[int]],
    team_color_ids: Optional[list[int]],
    preferred_foot: Optional[str],
    body_types: Optional[list[str]],
    body_type_unique: bool,
    numeric_filters: dict[str, tuple[Optional[int], Optional[int]]],
    boosted_filters: dict[str, tuple[Optional[int], Optional[int]]],
    adaptation: Optional[int],
    enhance_color_id: Optional[int],
    enhance_color_tier: Optional[int],
    team_color_flat: Optional[int],
    strong: Optional[int],
    min_strong: Optional[int],
    max_strong: Optional[int],
    min_price: Optional[int],
    max_price: Optional[int],
    sort_by: Optional[str],
    sort_order: Optional[str],
    cursor: Optional[str],
    limit: int,
) -> dict[str, Any]:
    query = db.query(models.Player).filter(_VISIBLE)
    sort_key, normalized_sort_order = normalize_search_sort(sort_by, sort_order)

    if q:
        query = query.filter(models.Player.name.ilike(f"%{q.strip()}%"))
    selected_positions = [
        position.strip().upper()
        for position in (positions or [])
        if position and position.strip()
    ]
    if selected_positions:
        query = query.filter(
            or_(
                models.Player.main_position.in_(selected_positions),
                models.Player.sub_positions.overlap(selected_positions),
            )
        )
    elif main_position:
        query = query.filter(models.Player.main_position == main_position.strip().upper())
    elif main_position_group:
        positions = MAIN_POSITION_GROUPS.get(main_position_group.strip().upper())
        if positions:
            query = query.filter(models.Player.main_position.in_(positions))
    if sub_position:
        query = query.filter(models.Player.sub_positions.contains([sub_position.strip().upper()]))
    selected_season_ids = sorted({season_id for season_id in (season_ids or []) if season_id > 0})
    if selected_season_ids:
        query = query.filter(models.Player.season_id.in_(selected_season_ids))
    elif season_id is not None:
        query = query.filter(models.Player.season_id == season_id)
    if nation_id is not None:
        query = query.filter(models.Player.nation_id == nation_id)
    elif continent_id is not None:
        # 국적 미지정 + 대륙 지정: 그 대륙에 속한 국적의 선수만.
        query = query.filter(
            models.Player.nation_id.in_(
                select(models.Nation.id).where(
                    models.Nation.continent_id == continent_id
                )
            )
        )

    # 리그/팀·현역 필터: 실존 선수(pid = spid % 1000000)의 클럽경력 파생 테이블과
    # 세미조인한다. active_only(= 앱의 "클럽 경력" 토글 OFF)면 현재 소속(is_current)
    # 클럽만 매칭 → 지금 그 리그/팀에서 뛰는 현역 선수 검색.
    if league_id is not None or club_id is not None or active_only:
        pid_expr = models.Player.spid % career_crud.PID_MOD
        pcc_subquery = select(models.PlayerCareerClub.pid)
        if league_id is not None:
            pcc_subquery = pcc_subquery.where(
                models.PlayerCareerClub.league_id == league_id
            )
        if club_id is not None:
            pcc_subquery = pcc_subquery.where(
                models.PlayerCareerClub.club_id == club_id
            )
        if active_only:
            pcc_subquery = pcc_subquery.where(
                models.PlayerCareerClub.is_current.is_(True)
            )
        query = query.filter(pid_expr.in_(pcc_subquery.distinct()))

    selected_trait_ids = sorted({trait_id for trait_id in (trait_ids or []) if trait_id > 0})
    if selected_trait_ids:
        query = query.filter(models.Player.trait_ids.contains(selected_trait_ids))
    selected_excluded_trait_ids = sorted(
        {trait_id for trait_id in (excluded_trait_ids or []) if trait_id > 0}
    )
    if selected_excluded_trait_ids:
        query = query.filter(~models.Player.trait_ids.overlap(selected_excluded_trait_ids))
    if team_color_ids:
        query = query.filter(models.Player.team_color_ids.contains(team_color_ids))
    if preferred_foot:
        normalized_preferred_foot = preferred_foot.strip().upper()
        if normalized_preferred_foot in {"L", "R"}:
            query = query.filter(models.Player.preferred_foot == normalized_preferred_foot)
    normalized_body_targets = body_type_match_targets(body_types, body_type_unique)
    if normalized_body_targets:
        normalized_body_type = func.replace(models.Player.body_type, " ", "")
        query = query.filter(normalized_body_type.in_(normalized_body_targets))

    query = _apply_numeric_filters(query, numeric_filters)

    # 강화/적응/강화컬러/팀컬러로 "상승된 능력치" 기준 이상/이하 필터.
    # 강화단계 보너스를 제외한 상승분(전체 가산 + 능력치별 가산)을 한 번만 계산한다.
    # 강화단계 보너스는 단계마다 다르므로 단일 강화/강화단계 범위 각 경로에서 더한다.
    boosted_flat_offset = 0
    boosted_specific_offset: dict[str, int] = {}
    if boosted_filters:
        boosted_flat_offset, boosted_specific_offset = compute_boost_offsets(
            db,
            adaptation=adaptation,
            enhance_color_id=enhance_color_id,
            enhance_color_tier=enhance_color_tier,
            team_color_flat=team_color_flat,
        )

    # 강화단계 + 시세(BP) 필터.
    price_filter_active = min_price is not None or max_price is not None
    price_sort_active = sort_key == "price"
    # 가격을 보려면 강화단계가 필요하다. 명시 안 했는데 가격 필터만 있으면 1강 기준.
    if strong is not None:
        effective_strong_range = (strong, strong)
    elif min_strong is not None or max_strong is not None:
        range_min = min_strong if min_strong is not None else max_strong
        range_max = max_strong if max_strong is not None else min_strong
        effective_strong_range = (
            min(range_min, range_max),
            max(range_min, range_max),
        )
    elif price_filter_active or price_sort_active:
        effective_strong_range = (1, 1)
    else:
        effective_strong_range = None

    # 강화단계 "범위"(lo<hi)면 같은 선수를 강화단계마다 카드로 펼치고,
    # 강화 반영 오버롤(main_ovr + 단계별 보너스)을 기준으로 전체를 다시 정렬한다.
    if effective_strong_range is not None and effective_strong_range[0] != effective_strong_range[1]:
        return _search_players_by_strong_range(
            db,
            query,
            effective_strong_range,
            min_price=min_price,
            max_price=max_price,
            boosted_filters=boosted_filters,
            boosted_flat_offset=boosted_flat_offset,
            boosted_specific_offset=boosted_specific_offset,
            sort_key=sort_key,
            sort_order=normalized_sort_order,
            cursor=cursor,
            limit=limit,
        )

    # --- 단일 강화단계(또는 강화단계 미지정) ---
    # 상승 능력치 필터: 강화단계가 하나로 정해지므로 상승분이 상수다.
    # boosted = 원본 + 강화단계보너스 + 상승오프셋 ≥ 임계값  →  원본 ≥ 임계값 - 총오프셋.
    if boosted_filters:
        single_strong = effective_strong_range[0] if effective_strong_range else 1
        enhancement_bonus = ENHANCEMENT_OVR_BONUS.get(single_strong, 0)
        for column_name, (min_value, max_value) in boosted_filters.items():
            column = getattr(models.Player, column_name)
            total_offset = (
                enhancement_bonus
                + boosted_flat_offset
                + boosted_specific_offset.get(column_name, 0)
            )
            if min_value is not None:
                query = query.filter(column >= min_value - total_offset)
            if max_value is not None:
                query = query.filter(column <= max_value - total_offset)

    # 가격 범위가 지정되면 그 강화단계의 최신 시세가 범위 안인 선수만 남긴다
    # (그 강화단계 시세가 없는 선수 = 시세 없음 → 자동 제외).
    # 정렬/커서는 건드리지 않으려고 JOIN 대신 spid 세미조인(IN 서브쿼리)으로 좁힌다.
    if price_filter_active and not price_sort_active:
        filter_prices = price_rows(effective_strong_range[0], effective_strong_range[1])
        price_subquery = select(filter_prices.c.spid)
        if min_price is not None:
            price_subquery = price_subquery.where(filter_prices.c.price >= min_price)
        if max_price is not None:
            price_subquery = price_subquery.where(filter_prices.c.price <= max_price)
        query = query.filter(models.Player.spid.in_(price_subquery.distinct()))

    if price_sort_active:
        single_strong = effective_strong_range[0]
        sort_prices = price_rows(single_strong, single_strong)
        sort_expr = sort_prices.c.price
        priced_query = query.join(sort_prices, sort_prices.c.spid == models.Player.spid)
        if min_price is not None:
            priced_query = priced_query.filter(sort_prices.c.price >= min_price)
        if max_price is not None:
            priced_query = priced_query.filter(sort_prices.c.price <= max_price)
        priced_query = _apply_sort_cursor(
            priced_query,
            sort_expr,
            normalized_sort_order,
            cursor,
        )
        rows = (
            priced_query
            .with_entities(
                models.Player,
                sort_prices.c.price.label("price"),
                sort_prices.c.price_date.label("price_date"),
            )
            .order_by(
                _sort_order_by(sort_expr, normalized_sort_order),
                asc(models.Player.spid),
            )
            .limit(limit + 1)
            .all()
        )
        has_next = len(rows) > limit
        if has_next:
            rows = rows[:limit]

        players = [row[0] for row in rows]
        lookups = _lookup_maps(db, players)
        next_cursor = None
        if has_next and rows:
            last = rows[-1]
            next_cursor = build_player_cursor(int(last.price), last[0].spid)

        ovr_bonus = ENHANCEMENT_OVR_BONUS.get(single_strong, 0)
        items = []
        for row in rows:
            player = row[0]
            data = _serialize_player(player, lookups)
            data["main_ovr"] = player.main_ovr + ovr_bonus
            data["latest_price"] = row.price
            data["latest_price_strong"] = single_strong
            data["latest_price_date"] = (
                row.price_date.isoformat() if row.price_date else None
            )
            items.append(data)

        return {
            "items": items,
            "limit": limit,
            "has_next": has_next,
            "next_cursor": next_cursor,
        }

    sort_expr = _coalesced_player_sort_expr(sort_key, normalized_sort_order)
    query = _apply_sort_cursor(query, sort_expr, normalized_sort_order, cursor)

    players = (
        query
        .order_by(_sort_order_by(sort_expr, normalized_sort_order), asc(models.Player.spid))
        .limit(limit + 1)
        .all()
    )
    has_next = len(players) > limit
    if has_next:
        players = players[:limit]

    lookups = _lookup_maps(db, players)
    next_cursor = (
        build_player_cursor(
            _player_sort_value(players[-1], sort_key, normalized_sort_order),
            players[-1].spid,
        )
        if has_next and players
        else None
    )

    # 단일 강화단계가 정해졌으면 그 강의 최신 시세를 붙이고, 강화 반영 오버롤로 표시한다.
    price_map: dict[int, tuple[int, Any]] = {}
    ovr_bonus = 0
    if effective_strong_range is not None:
        single_strong = effective_strong_range[0]
        ovr_bonus = ENHANCEMENT_OVR_BONUS.get(single_strong, 0)
        if players:
            page_spids = [player.spid for player in players]
            page_prices = price_rows(single_strong, single_strong)
            price_rows_query = db.query(
                page_prices.c.spid,
                page_prices.c.price,
                page_prices.c.price_date,
            ).filter(any_of(page_prices.c.spid, page_spids, BigInteger))
            if min_price is not None:
                price_rows_query = price_rows_query.filter(page_prices.c.price >= min_price)
            if max_price is not None:
                price_rows_query = price_rows_query.filter(page_prices.c.price <= max_price)
            for spid, price, price_date in price_rows_query.all():
                price_map[spid] = (price, price_date)

    items = []
    for player in players:
        data = _serialize_player(player, lookups)
        if effective_strong_range is not None:
            entry = price_map.get(player.spid)
            data["main_ovr"] = player.main_ovr + ovr_bonus
            data["latest_price"] = entry[0] if entry else None
            data["latest_price_strong"] = effective_strong_range[0]
            data["latest_price_date"] = (
                entry[1].isoformat() if entry and entry[1] else None
            )
        items.append(data)

    return {
        "items": items,
        "limit": limit,
        "has_next": has_next,
        "next_cursor": next_cursor,
    }


def _search_players_by_strong_range(
    db: Session,
    query,
    strong_range: tuple[int, int],
    *,
    min_price: Optional[int],
    max_price: Optional[int],
    boosted_filters: dict[str, tuple[Optional[int], Optional[int]]],
    boosted_flat_offset: int,
    boosted_specific_offset: dict[str, int],
    sort_key: str,
    sort_order: str,
    cursor: Optional[str],
    limit: int,
) -> dict[str, Any]:
    """강화단계 범위 검색: (선수 × 강화단계)로 펼쳐 강화 반영 오버롤로 정렬한다.

    같은 선수라도 범위 내 강화단계마다 카드가 1장씩 나오고, 각 카드의 오버롤은
    그 강화단계를 반영한 값이다. 정렬은 강화 오버롤 내림차순 → spid 오름차순 →
    강화단계 오름차순. 시세가 있는 (spid, strong)만 펼친다.
    """
    lo, hi = strong_range
    range_prices = price_rows(lo, hi)
    strong_col = range_prices.c.strong
    bonus_case = case(
        *[
            (strong_col == level, bonus)
            for level, bonus in ENHANCEMENT_OVR_BONUS.items()
            if lo <= level <= hi
        ],
        else_=0,
    )
    enhanced_ovr = models.Player.main_ovr + bonus_case

    expanded = query.join(range_prices, range_prices.c.spid == models.Player.spid)
    if min_price is not None:
        expanded = expanded.filter(range_prices.c.price >= min_price)
    if max_price is not None:
        expanded = expanded.filter(range_prices.c.price <= max_price)

    # 상승 능력치 필터: 카드(=강화단계)마다 강화 보너스가 달라 bonus_case 로 단계별
    # 보너스를 더한다. boosted = 원본 + 강화보너스(case) + 상승오프셋.
    for column_name, (min_value, max_value) in boosted_filters.items():
        column = getattr(models.Player, column_name)
        boosted_value = column + bonus_case + boosted_specific_offset.get(column_name, 0)
        if min_value is not None:
            expanded = expanded.filter(boosted_value >= min_value - boosted_flat_offset)
        if max_value is not None:
            expanded = expanded.filter(boosted_value <= max_value - boosted_flat_offset)

    if sort_key == "price":
        sort_expr = range_prices.c.price
    elif sort_key == "overall":
        sort_expr = enhanced_ovr
    else:
        sort_expr = _coalesced_player_sort_expr(sort_key, sort_order)

    expanded = _apply_strong_sort_cursor(
        expanded,
        sort_expr,
        sort_order,
        strong_col,
        cursor,
    )

    rows = (
        expanded.with_entities(
            models.Player,
            strong_col.label("strong"),
            range_prices.c.price.label("price"),
            range_prices.c.price_date.label("price_date"),
            enhanced_ovr.label("enhanced_ovr"),
            sort_expr.label("sort_value"),
        )
        .order_by(
            _sort_order_by(sort_expr, sort_order),
            asc(models.Player.spid),
            asc(strong_col),
        )
        .limit(limit + 1)
        .all()
    )
    has_next = len(rows) > limit
    if has_next:
        rows = rows[:limit]

    players_on_page = [row[0] for row in rows]
    lookups = _lookup_maps(db, players_on_page)

    next_cursor = None
    if has_next and rows:
        last = rows[-1]
        next_cursor = f"{int(last.sort_value)}:{last[0].spid}:{last.strong}"

    items = []
    for row in rows:
        player = row[0]
        data = _serialize_player(player, lookups)
        data["main_ovr"] = int(row.enhanced_ovr)
        data["latest_price"] = row.price
        data["latest_price_strong"] = row.strong
        data["latest_price_date"] = (
            row.price_date.isoformat() if row.price_date else None
        )
        items.append(data)

    return {
        "items": items,
        "limit": limit,
        "has_next": has_next,
        "next_cursor": next_cursor,
    }


def get_player(db: Session, player_id: int) -> Optional[dict[str, Any]]:
    player = db.query(models.Player).filter(models.Player.id == player_id).first()
    if not player:
        return None
    lookups = _lookup_maps(db, [player])
    data = _serialize_player(player, lookups)
    # 클럽 경력은 실존 선수(pid = spid % 1000000) 단위로 저장되므로 pid 로 조인한다.
    data["career"] = career_crud.get_career(db, career_crud.pid_of(player.spid)) or []
    return data


# 인기(트렌딩) 랭킹 다이얼 — 조회수만 사용한다(OVR·시세 미사용).
#  - WINDOW_DAYS: 순위에 넣을 최근 조회 기간(오늘 포함 N일). 짧을수록 자주 바뀐다.
#  - DECAY: 하루 지날 때마다 그날 조회에 곱하는 가중치(<1). 작을수록 급상승 편향이 세다.
# get_popular_players 의 SQL 점수식과 recent_view_score() 가 서로 일치해야 한다.
# DECAY 0.5 = 반감기 1일, 최근 2일이 점수의 약 3/4. 창을 줄이는 대신 감쇠로 신선도를
# 올린다 — 창을 줄이면 창 끝 날의 무게가 커져 자정마다 순위가 크게 뒤집힌다.
POPULAR_WINDOW_DAYS = 7
POPULAR_DECAY = 0.5

# 일별 조회 버킷 보존 기간. 창(WINDOW_DAYS) 밖 버킷은 순위에 다시 쓰이지 않지만,
# 창을 넓히는 튜닝을 해도 곧바로 데이터가 비지 않도록 창의 4배까지 남긴다.
# 그 밖은 지우지 않으면 조회가 쌓이는 만큼 테이블·인덱스가 무한히 커진다.
POPULAR_RETENTION_DAYS = POPULAR_WINDOW_DAYS * 4

# 버킷 날짜는 KST 기준이다(SQL 쪽 timezone('Asia/Seoul', now()) 와 같은 기준).
_KST = timezone(timedelta(hours=9))

# 마지막으로 오래된 버킷을 정리한 KST 날짜. 프로세스 로컬이라 인스턴스마다 하루
# 한 번씩 돌지만, DELETE 는 멱등하고 인덱스를 타므로 중복 실행이 문제되지 않는다.
_last_view_bucket_prune: Optional[date] = None


def _prune_old_view_buckets(db: Session) -> None:
    """보존 기간이 지난 일별 조회 버킷을 지운다 — 인스턴스당 하루 1회.

    조회수 기록이 **커밋된 뒤에** 별도 트랜잭션으로 돌려야 한다. 같은 트랜잭션에
    넣으면 정리가 실패할 때 조회수 증가까지 함께 롤백된다.
    """
    global _last_view_bucket_prune
    today = datetime.now(_KST).date()
    if _last_view_bucket_prune == today:
        return
    # 실패해도 오늘은 다시 시도하지 않는다(요청마다 재시도가 몰리는 것을 막는다).
    _last_view_bucket_prune = today

    cutoff = today - timedelta(days=POPULAR_RETENTION_DAYS)
    try:
        db.execute(
            delete(models.PlayerViewDaily).where(
                models.PlayerViewDaily.view_date < cutoff
            )
        )
        db.commit()
    except SQLAlchemyError:
        # 조회수는 이미 커밋됐다. 정리는 부가 작업이므로 요청을 실패시키지 않는다.
        db.rollback()
        logger.warning(
            "player_view_daily 정리 실패 (cutoff=%s)", cutoff, exc_info=True
        )


def increment_player_view(db: Session, player_id: int) -> Optional[int]:
    """선수 상세 조회수를 1 올리고, 갱신된 누적 조회수를 돌려준다.

    동시 조회에도 정확하도록 DB에서 원자적으로 증가시킨다(읽고-더하고-쓰기 X).
    존재하지 않는 선수면 None.

    누적 view_count 와 함께, 인기(트렌딩) 랭킹용 '오늘(KST)' 조회 버킷도 같은
    트랜잭션에서 +1 upsert 한다([PlayerViewDaily]). 존재하지 않는 선수면 버킷을
    남기지 않는다.

    커밋 뒤에는 보존 기간이 지난 버킷 정리를 하루 한 번 태운다
    ([_prune_old_view_buckets]). 실패해도 이 함수의 결과에는 영향이 없다.
    """
    new_count = db.execute(
        update(models.Player)
        .where(models.Player.id == player_id)
        .values(view_count=models.Player.view_count + 1)
        .returning(models.Player.view_count)
    ).scalar_one_or_none()

    if new_count is None:
        db.commit()
        return None

    today_kst = cast(func.timezone("Asia/Seoul", func.now()), Date)
    bucket = pg_insert(models.PlayerViewDaily).values(
        player_id=player_id,
        view_date=today_kst,
        views=1,
    )
    bucket = bucket.on_conflict_do_update(
        index_elements=["player_id", "view_date"],
        set_={"views": models.PlayerViewDaily.views + 1},
    )
    db.execute(bucket)
    db.commit()

    _prune_old_view_buckets(db)
    return new_count


def recent_view_score(views_by_days_ago: dict[int, int]) -> float:
    """며칠 전(0=오늘)별 조회수 → 감쇠 가중 합산 점수.

    창(POPULAR_WINDOW_DAYS) 밖이거나 음수(미래)인 날은 무시한다. get_popular_players
    의 SQL 이 계산하는 점수와 동일한 규칙이며, 이 순수 함수로 단위 검증한다.
    """
    return sum(
        views * (POPULAR_DECAY**days_ago)
        for days_ago, views in views_by_days_ago.items()
        if 0 <= days_ago < POPULAR_WINDOW_DAYS
    )


def get_popular_players(
    db: Session,
    limit: int,
) -> dict[str, Any]:
    """인기 선수 목록 — 최근 창의 조회수를 감쇠 가중 합산한 '트렌딩' 점수 기준.

    최근 POPULAR_WINDOW_DAYS 일 동안의 일별 조회수([PlayerViewDaily])를, 오래된
    날일수록 POPULAR_DECAY 만큼 깎아 합산한다. 창이 매일 미끄러지고 최근 조회에
    무게를 줘, 지금 급상승 중인 선수가 위로 온다.

    최근 조회가 아직 충분치 않아(콜드스타트) 창 안에서 뽑히는 선수가 limit 보다
    적으면, 누적 조회수(view_count) 상위로 남는 자리를 채운다. 두 경로 모두 조회수만
    사용한다(OVR·시세 미사용).
    """
    limit = max(1, min(limit, 50))

    today_kst = cast(func.timezone("Asia/Seoul", func.now()), Date)
    days_ago = today_kst - models.PlayerViewDaily.view_date
    weight = func.power(POPULAR_DECAY, days_ago)
    score = func.sum(models.PlayerViewDaily.views * weight)

    trending = (
        db.query(
            models.PlayerViewDaily.player_id.label("player_id"),
            score.label("score"),
        )
        .filter(models.PlayerViewDaily.view_date > today_kst - POPULAR_WINDOW_DAYS)
        .group_by(models.PlayerViewDaily.player_id)
        .subquery()
    )

    ranked = (
        db.query(models.Player)
        .join(trending, trending.c.player_id == models.Player.id)
        .filter(_VISIBLE)
        .order_by(desc(trending.c.score), asc(models.Player.spid))
        .limit(limit)
        .all()
    )

    # 콜드스타트/희소 구간: 최근 조회가 적어 자리가 비면 누적 조회수 상위로 채운다.
    # 이미 뽑힌 선수와 겹칠 수 있으니 넉넉히 받아 파이썬에서 걸러낸다(IN 리스트 바인드
    # 는 pg_stat_statements 텍스트를 늘리므로 피한다).
    if len(ranked) < limit:
        have = {player.id for player in ranked}
        fillers = (
            db.query(models.Player)
            .filter(_VISIBLE)
            .order_by(desc(models.Player.view_count), asc(models.Player.spid))
            .limit(limit + len(ranked))
            .all()
        )
        for player in fillers:
            if len(ranked) >= limit:
                break
            if player.id not in have:
                ranked.append(player)
                have.add(player.id)

    if not ranked:
        return {"items": []}

    lookups = _lookup_maps(db, ranked)
    return {"items": [_serialize_player(player, lookups) for player in ranked]}


def _serialize_seasons(db: Session) -> list[dict[str, Any]]:
    """meta 의 seasons. 시즌 행에 (1) 줄 배치 오버라이드(season_display, 없으면 None)와
    (2) 크롤된 선수 수를 붙인다. 선수 수 집계는 season_id 그룹 1회(8.8만 행)지만 meta 는
    라우터에서 10분 캐시되므로 요청마다 돌지 않는다."""
    counts = dict(
        db.query(models.Player.season_id, func.count(models.Player.id))
        .filter(_VISIBLE)
        .group_by(models.Player.season_id)
        .all()
    )
    displays = {row.season_id: row for row in db.query(models.SeasonDisplay).all()}
    seasons = []
    for season in (
        db.query(models.SeasonId).order_by(models.SeasonId.season_id.desc()).all()
    ):
        display = displays.get(season.season_id)
        seasons.append(
            {
                "season_id": season.season_id,
                "class_name": season.class_name,
                "season_img": season.season_img,
                "display_row": display.display_row if display else None,
                "display_position": display.display_position if display else None,
                "search_opt_in_only": display.search_opt_in_only if display else None,
                "display_group": display.display_group if display else None,
                "group_position": display.group_position if display else None,
                "is_legacy": display.is_legacy if display else None,
                "player_count": counts.get(season.season_id, 0),
            }
        )
    return seasons




# 새 행에 넣는 구버전 앱용 줄 배치: 두 번째 줄(일반 클래스) 맨 앞. 구버전 앱이 미배치
# 신규 시즌을 두는 자리와 같아서, 콘솔로 새로 배치해도 구버전 화면은 달라지지 않는다.
_LEGACY_APP_DEFAULT_ROW = 1
_LEGACY_APP_DEFAULT_POSITION = 0


def list_class_sections(db: Session) -> list[dict[str, Any]]:
    """클래스 필터 덩어리 목록(영역 → 순서). 콘솔이 한 번도 저장하지 않았으면 빈 목록이고,
    앱은 기본 덩어리로 그린다."""
    rows = (
        db.query(models.SeasonDisplaySection)
        .order_by(
            models.SeasonDisplaySection.is_legacy.asc(),
            models.SeasonDisplaySection.position.asc(),
        )
        .all()
    )
    return [
        {
            "display_group": row.display_group,
            "is_legacy": row.is_legacy,
            "title": row.title,
            "note": row.note,
            "position": row.position,
            "series_gap": row.series_gap,
        }
        for row in rows
    ]




def get_player_meta(db: Session) -> dict[str, Any]:
    positions = [
        position
        for (position,) in db.query(models.Player.main_position)
        .filter(_VISIBLE)
        .distinct()
        .order_by(models.Player.main_position.asc())
        .all()
        if position
    ]

    team_colors = db.query(models.TeamColor).order_by(models.TeamColor.name.asc()).all()
    team_color_max_tiers = _get_team_color_max_tiers(
        db,
        [team_color.id for team_color in team_colors],
    )
    team_color_tier_requirements = _get_team_color_tier_requirements(
        db,
        [team_color.id for team_color in team_colors],
    )
    relation_club_links = _get_relation_club_links(db, team_color_tier_requirements)

    return {
        "seasons": _serialize_seasons(db),
        "nations": db.query(models.Nation).order_by(models.Nation.name.asc()).all(),
        "traits": db.query(models.Trait).order_by(models.Trait.name.asc()).all(),
        "team_colors": [
            _serialize_team_color(
                team_color,
                team_color_max_tiers,
                team_color_tier_requirements,
                relation_club_links,
            )
            for team_color in team_colors
        ],
        "positions": positions,
        "continents": db.query(models.Continent).order_by(models.Continent.name.asc()).all(),
        "leagues": db.query(models.League).order_by(models.League.name.asc()).all(),
        "clubs": db.query(models.Club).order_by(models.Club.name.asc()).all(),
        "class_sections": list_class_sections(db),
    }


def lookup_team_color_bonuses(
    db: Session,
    selections: list[tuple[int, int]],
) -> dict[str, int]:
    if not selections:
        return {}

    stat_bonuses: dict[str, int] = {}
    for team_color_id, tier in selections:
        rows = (
            db.query(models.TeamColorBonus)
            .filter(
                models.TeamColorBonus.team_color_id == team_color_id,
                models.TeamColorBonus.tier == tier,
            )
            .all()
        )
        for row in rows:
            stat_bonuses[row.stat_key] = stat_bonuses.get(row.stat_key, 0) + row.stat_value

    return stat_bonuses


# 한 번에 되살릴 수 있는 선수 수의 상한. 스쿼드 20개(팀당 최대 38명)를 꽉 채운
# 계정이 한 번에 요청하는 최악의 경우를 그대로 잡았다.
MAX_LOOKUP_SPIDS = 800


def normalize_lookup_spids(raw) -> list[int]:
    """조회할 spid 를 중복 없이 정렬해 돌려준다.

    여기서 정렬·중복 제거를 끝내야 같은 팀 구성이면 언제나 같은 배열 리터럴이 되어
    쿼리 계획과 캐시가 재사용된다.
    """
    unique: set[int] = set()
    for value in raw:
        try:
            spid = int(value)
        except (TypeError, ValueError):
            continue
        if spid > 0:
            unique.add(spid)
    return sorted(unique)[:MAX_LOOKUP_SPIDS]


def spid_in_array(spids):
    """`spid = ANY(:배열)` 조건. 배열은 문자열 하나로 바인드한다.

    배열 리터럴은 반드시 **문자열로 바인드한 뒤 SQL 에서 캐스팅**해야 한다.
    파이썬 str 을 그대로 `cast(..., ARRAY(BigInteger))` 에 넣으면 드라이버가 그
    문자열을 배열로 보고 한 글자씩 원소로 풀어, 첫 글자 '{' 를 bigint 로 바꾸려다
    죽는다(프로덕션에서 `POST /players/lookup` 이 이 이유로 500 이었다).

    문자열 하나만 바인드하는 이유는 [pg_array_literal] 주석에 있다(쿼리 텍스트를
    한 가지로 고정해 pg_stat_statements 비대를 막는다).
    """
    return models.Player.spid == func.any(
        cast(literal(pg_array_literal(spids), String), pg_array(BigInteger))
    )


def get_players_by_spids(db: Session, spids) -> list[dict[str, Any]]:
    """spid 목록으로 선수 카드를 통째로 돌려준다(저장된 스쿼드 되살리기용).

    `spid IN (...)` 로 쓰면 psycopg2 가 원소 수만큼 상수를 인라인해, 요청 크기별로
    pg_stat_statements 에 별개 엔트리가 쌓인다(2026-07 Disk IO 사고의 원인).
    배열 리터럴 문자열 하나를 바인드해 쿼리 텍스트를 항상 한 가지로 고정한다.
    """
    normalized = normalize_lookup_spids(spids)
    if not normalized:
        return []

    players = db.query(models.Player).filter(spid_in_array(normalized)).all()
    if not players:
        return []

    lookups = _lookup_maps(db, players)
    # 요청한 순서(spid 오름차순)를 그대로 유지한다. 앱은 spid 로 찾아 쓰므로 순서에
    # 의존하지 않지만, 응답이 결정적이면 디버깅과 캐싱이 쉬워진다.
    players.sort(key=lambda player: player.spid)
    return [_serialize_player(player, lookups) for player in players]


# =============================================================================
# 팀컬러별 포지션별 인기 선수 (별도 레포 크롤러가 채우는 집계 테이블 읽기)
# =============================================================================
# 이 테이블들은 SQLAlchemy 모델이 아니라 크롤러(fco-price-crawler/ranker_squad_job.py)가
# 직접 채운다. 앱은 최신 회차(collected_on) 하나만 읽으면 되므로 텍스트 쿼리로 둔다.
_LATEST_COLLECTED_ON_SQL = text(
    f'SELECT MAX(collected_on) FROM "{PLAYER_SCHEMA}".team_color_player_usage'
)


def _latest_usage_date(db: Session) -> Optional[date]:
    return db.execute(_LATEST_COLLECTED_ON_SQL).scalar()


def get_team_color_usage_ranking(db: Session, *, limit: int = 30) -> Optional[dict]:
    """랭커가 많이 쓴 팀컬러 순위. 분모는 '그 팀컬러 덱을 쓴 랭커 수'다.

    한 랭커는 팀컬러 하나에만 속하므로(랭킹 표의 팀컬러 = 그 경기의 덱),
    스냅샷의 서로 다른 nexon_sn 수를 세면 된다.
    """
    collected_on = _latest_usage_date(db)
    if collected_on is None:
        return None

    # team_color_id 를 LEFT JOIN 으로 끌어오면 안 된다. 스냅샷 11만 행(랭커 1만 ×
    # 선발 11) 하나하나에 그 팀컬러의 usage 행(포지션 × 선수, 수백 개)이 곱해져
    # 수천만 행을 만든 뒤 집계한다. 실측 11.3초가 그 비용이었다. 순위를 먼저
    # limit 개로 줄이고, id 는 줄어든 이름마다 스칼라 서브쿼리로 한 번씩만 찾는다
    # (usage 의 PK 앞부분 (collected_on, team_color_name) 을 그대로 탄다).
    rows = db.execute(
        text(
            "WITH ranking AS ("
            "  SELECT team_color_name, COUNT(DISTINCT nexon_sn) AS ranker_cnt "
            f'  FROM "{PLAYER_SCHEMA}".ranker_squad_snapshot '
            "  WHERE collected_on = :collected_on "
            "  GROUP BY team_color_name "
            "  ORDER BY ranker_cnt DESC, team_color_name "
            "  LIMIT :limit"
            ") "
            "SELECT r.team_color_name, r.ranker_cnt, "
            "  (SELECT MIN(u.team_color_id) "
            f'     FROM "{PLAYER_SCHEMA}".team_color_player_usage u '
            "    WHERE u.collected_on = :collected_on "
            "      AND u.team_color_name = r.team_color_name) AS team_color_id "
            "FROM ranking r "
            "ORDER BY r.ranker_cnt DESC, r.team_color_name"
        ),
        {"collected_on": collected_on, "limit": limit},
    ).all()

    return {
        "collected_on": collected_on,
        "items": [
            {
                "team_color_name": row.team_color_name,
                "team_color_id": row.team_color_id,
                "ranker_cnt": row.ranker_cnt,
            }
            for row in rows
        ],
    }


def get_team_color_usage(
    db: Session,
    *,
    team_color_name: str,
    limit_per_position: int = 10,
) -> Optional[dict]:
    """팀컬러 하나의 포지션별 인기 선수. 없는 팀컬러면 None."""
    collected_on = _latest_usage_date(db)
    if collected_on is None:
        return None

    ranker_cnt = db.execute(
        text(
            "SELECT COUNT(DISTINCT nexon_sn) "
            f'FROM "{PLAYER_SCHEMA}".ranker_squad_snapshot '
            "WHERE collected_on = :collected_on AND team_color_name = :name"
        ),
        {"collected_on": collected_on, "name": team_color_name},
    ).scalar()
    if not ranker_cnt:
        return None

    # 포지션마다 상위 N명만. ROW_NUMBER 로 서버에서 잘라야 팀컬러가 커도 전송량이 일정하다.
    rows = db.execute(
        text(
            "SELECT position_group, position_user_cnt, spid, user_cnt, avg_build_up "
            "FROM ("
            "  SELECT u.*, ROW_NUMBER() OVER ("
            "    PARTITION BY u.position_group ORDER BY u.user_cnt DESC, u.spid"
            "  ) AS rn "
            f'  FROM "{PLAYER_SCHEMA}".team_color_player_usage u '
            "  WHERE u.collected_on = :collected_on AND u.team_color_name = :name"
            ") ranked "
            "WHERE rn <= :limit "
            "ORDER BY position_group, user_cnt DESC, spid"
        ),
        {
            "collected_on": collected_on,
            "name": team_color_name,
            "limit": limit_per_position,
        },
    ).all()

    team_color_id = db.execute(
        text(
            "SELECT team_color_id "
            f'FROM "{PLAYER_SCHEMA}".team_color_player_usage '
            "WHERE collected_on = :collected_on AND team_color_name = :name "
            "  AND team_color_id IS NOT NULL LIMIT 1"
        ),
        {"collected_on": collected_on, "name": team_color_name},
    ).scalar()

    names = _snapshot_player_names(db, collected_on, team_color_name)

    positions: dict[str, dict] = {}
    for row in rows:
        bucket = positions.setdefault(
            row.position_group,
            {
                "position_group": row.position_group,
                "position_user_cnt": row.position_user_cnt,
                "players": [],
            },
        )
        bucket["players"].append(
            {
                "spid": row.spid,
                "player_name": names.get(row.spid),
                "user_cnt": row.user_cnt,
                "share": (
                    row.user_cnt / row.position_user_cnt if row.position_user_cnt else 0.0
                ),
                "avg_build_up": float(row.avg_build_up),
            }
        )

    return {
        "collected_on": collected_on,
        "team_color_name": team_color_name,
        "team_color_id": team_color_id,
        "ranker_cnt": ranker_cnt,
        "positions": list(positions.values()),
    }


def _snapshot_player_names(
    db: Session, collected_on: date, team_color_name: str
) -> dict[int, str]:
    """spid → 선수 이름. 크롤러가 스냅샷에 넣어둔 이름을 그대로 쓴다.

    players 테이블을 조인하지 않는 이유: 신규 시즌 카드는 메타 크롤이 따라잡기 전이라
    players 에 없을 수 있는데, 스냅샷에는 넥슨이 준 이름이 그대로 들어있다.
    """
    rows = db.execute(
        text(
            "SELECT DISTINCT spid, player_name "
            f'FROM "{PLAYER_SCHEMA}".ranker_squad_snapshot '
            "WHERE collected_on = :collected_on AND team_color_name = :name "
            "  AND player_name IS NOT NULL AND player_name <> ''"
        ),
        {"collected_on": collected_on, "name": team_color_name},
    ).all()
    return {row.spid: row.player_name for row in rows}
