# spend/config.py
"""운영자 콘솔이 쓰는 상품·회차 config(JSONB) 의 모양 검사. 순수 pydantic.

열쇠상점·SSS절구·크리스탈 상점은 회차마다 이름·기간·sn·배율만 바뀌어 다시 나온다(10/19 확정).
그래서 규칙은 회차(spend.event) config 에 두고, 코드는 종류별 엔진만 가진다. 잘못된 값이
저장되면 시뮬레이터가 조용히 틀리므로 저장 전에 여기서 막는다.

처음 보는 형식은 범용 회차 flow(아래)로 부품을 엮어 세운다.

세 종류 모두 "상자를 열어 재화를 받고 → 재화로 교환소에서 상자를 받는다" 구조라 재화와
교환 목록(Currency·ExchangeOffer)을 같이 쓴다. 상품 config 는 비어 있다(규칙은 회차 몫).
예외는 선수팩(pack)의 재료 교환이다: 상자에서 나온 아이템 N개로 다른 상자를 연다
(예: 두꺼비의 반달 2개 → 두꺼비의 보름달). 회차 없이 그 상품 하나에 딸린 규칙이라 상품 config 에 둔다.
같은 재료로 여러 상자 중 하나를 고를 수도 있다(반달 2개 → 보름달 또는 반달 1개 → BP 2500만).
또 하나는 패키지의 구성품이다: 넥슨 "패키지"는 상자 하나에 선수팩 몇 개를 얹어 판다
(예: 10~11강 확정 상자 1개 + 26UP Top Price 1435 3개). 넥슨 상점 '구성품' 목록을 그대로 적는다.
"""
from __future__ import annotations

from typing import Annotated, Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

PRODUCT_KINDS = ("pack", "key_box", "crystal_ticket", "sss_special", "sss_normal")
EVENT_KINDS = ("crystal_shop", "key_shop", "sss_board", "flow")

# 상품 종류 → 그 상품이 속해야 하는 회차 종류. pack 은 회차 없이 판다.
PRODUCT_EVENT_KIND = {
    "key_box": "key_shop",
    "crystal_ticket": "crystal_shop",
    "sss_special": "sss_board",
    "sss_normal": "sss_board",
}


# sn·열쇠 개수 같은 양의 정수. 콘솔 예시의 자리표시자 0 이 그대로 저장되는 것을 막는다.
PositiveId = Annotated[int, Field(ge=1)]


class _Strict(BaseModel):
    model_config = {"extra": "forbid"}


# ---- 상품 config ---------------------------------------------------------


class ProductConfig(_Strict):
    pass


class PackExchange(_Strict):
    """선수팩에서 나온 재료 아이템 [cost] 개로 상자 [sn] 하나를 연다. 확률표에서 아이템 이름에
    [match] 가 든 행이 재료이고, 그 행의 개수만큼 쌓인다. [name] 은 앱 보관함에 적는 짧은 이름.
    [image_url] 은 재료 그림(넥슨 CDN 주소 그대로). 재료는 확률표가 아니라 그림 자리가 여기뿐이다."""
    name: str = Field(min_length=1, max_length=20)
    match: str = Field(min_length=1, max_length=40)
    cost: int = Field(ge=1, le=100)
    sn: PositiveId
    image_url: Optional[str] = Field(default=None, max_length=500, pattern=r"^https://[^\s]+$")


class PackContent(_Strict):
    """패키지 구성품 한 줄: 상자·선수팩 확률표 [sn] 을 [qty] 개. 다른 이벤트 재화(도깨비 등)는
    시뮬레이터가 다루지 않아 적지 않는다(쓸돌 코인과 같다, 2026-11-01)."""
    sn: PositiveId
    qty: int = Field(default=1, ge=1, le=100)


class PackConfig(_Strict):
    exchange: List[PackExchange] = Field(default_factory=list, max_length=5)
    # 패키지 구성품(넥슨 상점 '구성품' 순서 그대로). 비어 있으면 상품 sn 상자 하나를 판다.
    contents: List[PackContent] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _distinct_offer(self) -> "PackConfig":
        # 같은 재료(match)는 받는 상자(sn)가 다르면 여러 줄 둔다. 출시본 앱은 같은 재료의 첫 줄만
        # 쓰므로 기본 교환을 맨 앞에 둔다.
        offers = [(x.match, x.sn) for x in self.exchange]
        if len(offers) != len(set(offers)):
            raise ValueError("같은 재료(match)로 같은 상자(sn)를 받는 줄이 두 번 있습니다")
        return self


PRODUCT_CONFIG = {kind: ProductConfig for kind in PRODUCT_KINDS}
PRODUCT_CONFIG["pack"] = PackConfig


def _drop_empty_images(config: Dict[str, Any]) -> Dict[str, Any]:
    """그림 없는 재료 줄은 image_url 키를, 구성품이 없으면 contents 키를 두지 않는다
    (저장된 config 모양을 그대로 둔다)."""
    for x in config.get("exchange", []):
        if x.get("image_url") is None:
            x.pop("image_url", None)
    if "contents" in config and not config["contents"]:
        del config["contents"]
    return config


def product_exchange_sns(config: Optional[Dict[str, Any]]) -> List[int]:
    """선수팩 config 의 재료 교환으로 열리는 상자 sn. 검사를 통과한 config 를 받는다."""
    return sorted({int(x["sn"]) for x in (config or {}).get("exchange", [])})


def product_content_sns(config: Optional[Dict[str, Any]]) -> List[int]:
    """패키지 구성품 상자·선수팩 sn. 검사를 통과한 config 를 받는다."""
    return sorted({int(c["sn"]) for c in (config or {}).get("contents", [])})


def check_package(sn: Optional[int], bundle_count: int, config: Dict[str, Any]) -> None:
    """구성품이 있는 상품(패키지)의 sn·묶음 개수가 구성품과 맞는지. 검사를 통과한 config 를 받는다.

    패키지는 한 개가 한 칸(개봉권 1장)이고, 상품 sn 은 구성품 중 대표 상자라 목록에 있어야 한다 —
    목록에 없으면 앱이 그 상자를 열지 않는데 상점은 그 상자 기준으로 준비 여부를 본다."""
    if not config.get("contents"):
        return
    if bundle_count != 1:
        raise ConfigError("구성품이 있는 패키지는 묶음 개수가 1입니다(구성품 개수는 qty 로 적습니다)")
    if sn not in product_content_sns(config):
        raise ConfigError(f"contents: 상품 sn {sn} 이 구성품에 없습니다")


# ---- 회차 공통: 재화 · 교환소 ------------------------------------------------


class Currency(_Strict):
    """회차 재화(열쇠·크리스탈·프리미엄 코인). 상자 확률표에서 아이템 이름에 [match] 가 든
    행이 이 재화이고, 그 행의 개수가 받는 양이다(예 '[26.10] 크리스탈' ×3)."""
    name: str = Field(min_length=1, max_length=20)
    match: str = Field(min_length=1, max_length=40)


class SecondChance(_Strict):
    """세컨드찬스: A/B/C 중 하나. C 면 그대로 받기 / 치얼업(BP) / 재화를 더 내고 B 로 올리기."""
    cheer_up_bp: int = Field(ge=1)
    cheer_up_limit: Optional[int] = Field(default=None, ge=1)
    upgrade_cost: int = Field(ge=1)


class ExchangeOffer(_Strict):
    cost: int = Field(ge=1)
    sn: PositiveId
    label: str = Field(min_length=1, max_length=40)
    # 받는 것을 바꾸는 계정 한도만 둔다(가격 한도는 시뮬레이터에 없다, 10/19 확정).
    account_limit: Optional[int] = Field(default=None, ge=1)
    # open = 확률표를 연다 / double_draw = 두 번 뽑아 하나 고른다 / second_chance = 위 규칙
    mode: Literal["open", "double_draw", "second_chance"] = "open"
    second_chance: Optional[SecondChance] = None

    @model_validator(mode="after")
    def _mode_fields(self) -> "ExchangeOffer":
        if (self.mode == "second_chance") != (self.second_chance is not None):
            raise ValueError("second_chance 는 mode 가 second_chance 일 때만 씁니다")
        return self


Exchange = Annotated[List[ExchangeOffer], Field(min_length=1, max_length=40)]


# ---- 회차 종류별 config ------------------------------------------------------


class BoostConfig(_Strict):
    gauge_size: int = Field(ge=1, le=100)
    cycle: List[int] = Field(min_length=1, max_length=32)
    reset_after_normal: int = Field(ge=0)
    reset_after_rare: int = Field(ge=0)

    @field_validator("cycle")
    @classmethod
    def _positive(cls, value: List[int]) -> List[int]:
        if any(m < 1 for m in value):
            raise ValueError("배율은 1 이상이어야 합니다")
        return value

    @model_validator(mode="after")
    def _resets_within_gauge(self) -> "BoostConfig":
        if max(self.reset_after_normal, self.reset_after_rare) > self.gauge_size:
            raise ValueError("리셋 칸이 게이지보다 큽니다")
        return self


class CrystalShopConfig(_Strict):
    currency: Currency
    # 참여권을 열 때 둘레에 도는 칸의 배수(게임 화면 순서, 왼쪽 위부터 시계 방향).
    # 참여권 상품에 확률표 sn 이 있으면 그 표로 뽑고 뽑힌 배수 칸에 멈춘다. 넥슨이 판 확률을
    # 공개하지 않으면(2026-10 TOTS 크리스탈 상점) 상품 sn 을 비우고, 앱이 칸마다 같은 확률로
    # 가정해 뽑으며 화면에 가정이라고 적는다(10/19 결정).
    ring: List[PositiveId] = Field(min_length=1, max_length=64)
    exchange: Exchange


class KeyShopConfig(_Strict):
    currency: Currency
    boost: BoostConfig
    # 받은 열쇠 개수가 이 목록에 들면 '레어'(부스트 리셋 칸이 달라진다).
    rare_amounts: List[PositiveId] = Field(min_length=1)
    exchange: Exchange


class BoardCell(_Strict):
    grade: str = Field(min_length=1, max_length=8)
    count: int = Field(ge=1)
    # 이 칸이 주는 보상 확률표. 여러 개면 당첨 뒤 사용자가 하나를 고른다.
    choice_sns: List[PositiveId] = Field(min_length=1, max_length=8)
    # 스페셜판: 보상 대신 받을 수 있는 프리미엄 코인 수.
    coin: Optional[int] = Field(default=None, ge=0)


class BoardConfig(_Strict):
    board_size: int = Field(ge=1, le=200)
    cells: List[BoardCell] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def _cells_fill_board(self) -> "BoardConfig":
        grades = [c.grade for c in self.cells]
        if len(grades) != len(set(grades)):
            raise ValueError("같은 등급 칸이 두 번 있습니다")
        total = sum(c.count for c in self.cells)
        if total != self.board_size:
            raise ValueError(f"칸 수 합 {total} ≠ 판 크기 {self.board_size}")
        return self


class SssBoardConfig(_Strict):
    # 스페셜판은 sss_special 참여권, 일반판은 sss_normal 참여권으로 연다.
    special: Optional[BoardConfig] = None
    normal: Optional[BoardConfig] = None
    coin: Currency
    exchange: Exchange

    @model_validator(mode="after")
    def _some_board(self) -> "SssBoardConfig":
        if self.special is None and self.normal is None:
            raise ValueError("special·normal 판 중 하나는 있어야 합니다")
        return self


# ---- 범용 회차(flow) ---------------------------------------------------------
# 넥슨 스페셜 상점은 회차마다 이름이 바뀌어도 대개 같은 부품(참여권·재화·판·확률표 뽑기·등급
# 사다리·교환소)의 조합이다(2026-10-26 조사). flow 는 그 부품을 config 로 엮어 앱 출시 없이 새
# 형식을 세운다. 앱은 부품마다 엔진과 화면 조각만 가진다.
# - requires: 이 회차에 필요한 앱 부품 세트 버전. 앱이 아는 버전보다 크면 앱이 회차를 숨긴다.
#   새 부품을 추가하면 FLOW_ENGINE_VERSION 과 앱의 kFlowEngineVersion 을 같이 올린다.
# - 상품(product)이 필요 없다. 참여권은 개봉권으로 사고(개봉권 1장 = per_open 장) 그림·이름은 config 에 둔다.

FLOW_ENGINE_VERSION = 1

# 웹 스킨 브리지 버전. 스킨이 쓰는 메시지를 추가하면 이 값과 앱 kSkinBridgeVersion 을 같이 올린다.
# 앱은 skin.bridge 가 자기 버전보다 크면 스킨 없이 네이티브 화면으로 연다(spend/skins.py).
SKIN_BRIDGE_VERSION = 1

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,19}$")]
Amounts = Dict[Key, Annotated[int, Field(ge=1, le=1_000_000)]]
FlowImage = Optional[Annotated[str, Field(max_length=500, pattern=r"^https://[^\s]+$")]]


class FlowTicketPack(_Strict):
    """참여권 구매 상품 하나(넥슨 '참여권 4개 묶음' 등). 어느 상품이든 개봉권 1장으로 [count] 장을 산다.
    [limit] 은 회차 동안 살 수 있는 횟수(넥슨 '[특별할인] 10회 구매제한')."""
    label: str = Field(min_length=1, max_length=30)
    count: int = Field(ge=1, le=100)
    limit: Optional[int] = Field(default=None, ge=1, le=1000)
    image_url: FlowImage = None
    # 넥슨 표시가(FC). 보여 주기만 하고 차감은 늘 개봉권 1장이다. [fc_was] 는 할인 전 값(취소선).
    fc: Optional[int] = Field(default=None, ge=1, le=10_000_000)
    fc_was: Optional[int] = Field(default=None, ge=1, le=10_000_000)


class FlowTicket(_Strict):
    """참여권. 개봉권 1장으로 [per_open] 장을 산다. 살 때 재화 [bonus] 를 장마다 준다(참여권 구매 기본 보상).

    [packs] 가 있으면 구매 다이얼로그가 그 상품들을 보여 주고 per_open 은 쓰지 않는다. packs 를 모르는
    옛 앱은 그대로 per_open 묶음 하나로 판다(그래서 requires 를 올리지 않는다, 2026-11-06)."""
    key: Key
    name: str = Field(min_length=1, max_length=20)
    per_open: int = Field(default=10, ge=1, le=100)
    bonus: Amounts = Field(default_factory=dict)
    image_url: FlowImage = None
    packs: List[FlowTicketPack] = Field(default_factory=list, max_length=6)

    @field_validator("packs")
    @classmethod
    def _pack_labels(cls, value):
        labels = [p.label for p in value]
        if len(labels) != len(set(labels)):
            raise ValueError("같은 이름의 참여권 상품이 두 번 있습니다")
        return value


class FlowCurrency(_Strict):
    """재화(코인·포인트·크리스탈). [match] 가 있으면 확률표 아이템 이름에 그 글자가 든 행을 이 재화로 받는다."""
    key: Key
    name: str = Field(min_length=1, max_length=20)
    match: Optional[str] = Field(default=None, min_length=1, max_length=40)


class FlowExtra(_Strict):
    """참여할 때마다 [chance] 확률로 덤을 준다(예: 참여권 3배 당첨)."""
    label: str = Field(min_length=1, max_length=30)
    chance: float = Field(gt=0, le=1)
    give: Amounts = Field(min_length=1)


class FlowCell(_Strict):
    grade: str = Field(min_length=1, max_length=8)
    count: int = Field(ge=1)
    choice_sns: List[PositiveId] = Field(min_length=1, max_length=8)
    # 상자 대신 받을 수 있는 재화(재화 키 하나 → 개수).
    coin: Optional[Amounts] = None

    @field_validator("coin")
    @classmethod
    def _one_coin(cls, value):
        if value is not None and len(value) != 1:
            raise ValueError("coin 은 재화 하나만 적습니다")
        return value


class FlowBoard(_Strict):
    """비복원 판(빠칭코 계열). 칸은 위 등급부터 적는다. 판 크기 = 칸 수 합."""
    type: Literal["board"]
    key: Key
    name: str = Field(min_length=1, max_length=20)
    ticket: Key
    cells: List[FlowCell] = Field(min_length=1, max_length=20)
    # 힌트: hint_every 번째 참여 전마다 hint_grade 이상 칸 하나를 알려 준다(넥슨 '4의 힌트').
    hint_every: Optional[int] = Field(default=None, ge=2, le=50)
    hint_grade: Optional[str] = None
    # 이 등급 칸은 이어진 번호에 놓이지 않는다(넥슨 'C의 힌트').
    no_adjacent: Optional[str] = None
    # 판을 다 열면 주는 것(예: 같은 참여권 1장).
    clear_bonus: Amounts = Field(default_factory=dict)
    # 연속 참여 버튼(예: [4]). 맨 윗등급이 다 나오면 멈춘다.
    multi: List[Annotated[int, Field(ge=2, le=20)]] = Field(default_factory=list, max_length=3)
    extras: List[FlowExtra] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def _grades(self) -> "FlowBoard":
        grades = [c.grade for c in self.cells]
        if len(grades) != len(set(grades)):
            raise ValueError("같은 등급 칸이 두 번 있습니다")
        if sum(c.count for c in self.cells) > 200:
            raise ValueError("판은 200칸까지입니다")
        if (self.hint_every is None) != (self.hint_grade is None):
            raise ValueError("hint_every·hint_grade 는 같이 적습니다")
        for g in (self.hint_grade, self.no_adjacent):
            if g is not None and g not in grades:
                raise ValueError(f"판에 없는 등급: {g}")
        return self


class FlowBoost(BoostConfig):
    # 받은 개수가 이 목록에 들면 '레어'(부스트 뒤 게이지 시작 칸이 달라진다).
    rare_amounts: List[PositiveId] = Field(default_factory=list)


class FlowDraw(_Strict):
    """확률표 뽑기(복원). 참여권 1장으로 표 [sn] 을 한 번 연다. 재화 행은 지갑에, 상자 행은 보관함에.
    표가 공개되지 않았으면 sn 을 비우고 ring 칸마다 같은 확률로 [currency] 를 받는다."""
    type: Literal["draw"]
    key: Key
    name: str = Field(min_length=1, max_length=20)
    ticket: Key
    sn: Optional[PositiveId] = None
    currency: Optional[Key] = None
    ring: List[PositiveId] = Field(default_factory=list, max_length=64)
    boost: Optional[FlowBoost] = None

    @model_validator(mode="after")
    def _source(self) -> "FlowDraw":
        if self.sn is None and not (self.ring and self.currency):
            raise ValueError("sn 이 없으면 ring 과 currency 가 필요합니다")
        if self.boost is not None and self.currency is None:
            raise ValueError("boost 는 currency 에 배율을 겁니다")
        return self


class FlowOutcome(_Strict):
    """등급 사다리 결과 한 줄. 상자 [sn] 또는 포인트 [points] 중 고른다(둘 다 있으면 고른다)."""
    label: str = Field(min_length=1, max_length=20)
    weight: float = Field(gt=0)
    sn: Optional[PositiveId] = None
    points: Optional[int] = Field(default=None, ge=1)
    # 자동 진행을 멈추는 결과(럭키 당첨 등).
    stop: bool = False

    @model_validator(mode="after")
    def _reward(self) -> "FlowOutcome":
        if self.sn is None and self.points is None:
            raise ValueError("결과에는 sn 이나 points 가 필요합니다")
        return self


class FlowTier(_Strict):
    name: str = Field(min_length=1, max_length=12)
    min_points: int = Field(ge=0)
    outcomes: List[FlowOutcome] = Field(min_length=1, max_length=12)


class FlowLadder(_Strict):
    """등급 사다리(럭키 핸드 계열). 포인트 [points] 보유량으로 등급이 정해지고 등급마다 결과표가 다르다.
    포인트를 교환하면 등급이 내려간다."""
    type: Literal["ladder"]
    key: Key
    name: str = Field(min_length=1, max_length=20)
    ticket: Key
    points: Key
    play_label: str = Field(default="도전", min_length=1, max_length=10)
    tiers: List[FlowTier] = Field(min_length=1, max_length=10)
    multi: List[Annotated[int, Field(ge=2, le=20)]] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def _ascending(self) -> "FlowLadder":
        mins = [t.min_points for t in self.tiers]
        if mins[0] != 0 or any(b <= a for a, b in zip(mins, mins[1:])):
            raise ValueError("등급 min_points 는 0 부터 커지는 순서입니다")
        return self


class FlowScript(_Strict):
    """script 게임: 규칙은 웹 스킨의 rules.js 가 쓰고(docs/web-skin-script-plan.md), 앱은 차감·난수·
    지급 범위·저장만 지킨다. 여기 적는 것은 그 범위다. 규칙 숫자(칸 배치·확률)는 rules.js 몫.
    스킨이 없으면 열 수 없다 — 저장은 받고 공개 판정(spend/events.py)에서 막는다."""
    type: Literal["script"]
    key: Key
    name: str = Field(min_length=1, max_length=20)
    # 한 턴 기본 비용(1장)의 참여권.
    ticket: Key
    # 이 게임이 줄 수 있는 상자(보관함 지급·보상 고르기 후보).
    sns: List[PositiveId] = Field(default_factory=list, max_length=40)
    # 턴 안에서 열 수 있는 공식 확률표.
    tables: List[PositiveId] = Field(default_factory=list, max_length=8)
    # 한 턴에 줄 수 있는 재화·참여권 상한. 없는 key 는 못 준다.
    grant_max: Amounts = Field(default_factory=dict)
    box_max: int = Field(default=5, ge=1, le=20)
    max_rolls: int = Field(default=64, ge=1, le=256)
    note: Optional[str] = Field(default=None, max_length=120)


FlowGame = Annotated[Union[FlowBoard, FlowDraw, FlowLadder, FlowScript], Field(discriminator="type")]


class FlowOffer(_Strict):
    """교환소 한 줄: 재화 [cost] 로 상자 [sn] 또는 다른 재화·참여권 [give]."""
    label: str = Field(min_length=1, max_length=40)
    cost: Amounts
    sn: Optional[PositiveId] = None
    give: Amounts = Field(default_factory=dict)
    limit: Optional[int] = Field(default=None, ge=1)
    # 표시 전용 횟수 제한: 스킨이 '최대 N회'로 알리기만 하고 앱 엔진은 막지 않는다. 실제로 막으려면 limit.
    # 코인 교환은 이쪽을 쓴다(2026-11-11 결정, skins/README.md).
    limit_note: Optional[int] = Field(default=None, ge=1)
    image_url: FlowImage = None

    @model_validator(mode="after")
    def _one(self) -> "FlowOffer":
        if len(self.cost) != 1:
            raise ValueError("cost 는 재화 하나만 적습니다")
        if (self.sn is None) == (not self.give):
            raise ValueError("sn 과 give 중 하나만 적습니다")
        return self


class FlowSkin(_Strict):
    """웹 스킨 연결: spend.event_skin 의 [version] 을 게임판으로 쓴다. 버전이 실제로 있는지는 운영자
    API 가 저장 때 확인한다(spend/skins.py). 롤백은 이전 버전 번호로 바꾸면 된다."""
    version: int = Field(ge=1)
    bridge: int = Field(default=1, ge=1, le=SKIN_BRIDGE_VERSION)


class FlowConfig(_Strict):
    requires: int = Field(default=1, ge=1, le=FLOW_ENGINE_VERSION)
    kicker: Optional[str] = Field(default=None, max_length=20)
    tickets: List[FlowTicket] = Field(min_length=1, max_length=4)
    currencies: List[FlowCurrency] = Field(default_factory=list, max_length=6)
    games: List[FlowGame] = Field(min_length=1, max_length=4)
    exchange: List[FlowOffer] = Field(default_factory=list, max_length=60)
    note: Optional[str] = Field(default=None, max_length=300)
    skin: Optional[FlowSkin] = None

    @model_validator(mode="after")
    def _keys(self) -> "FlowConfig":
        tickets = [t.key for t in self.tickets]
        currencies = [c.key for c in self.currencies]
        games = [g.key for g in self.games]
        for name, keys in (("참여권", tickets), ("재화", currencies), ("게임", games)):
            if len(keys) != len(set(keys)):
                raise ValueError(f"같은 {name} key 가 두 번 있습니다")
        if set(tickets) & set(currencies):
            raise ValueError("참여권과 재화 key 가 겹칩니다")
        owned = set(tickets) | set(currencies)

        def need(keys, where: str, allowed=owned):
            for k in keys:
                if k not in allowed:
                    raise ValueError(f"{where}: 없는 key {k}")

        for t in self.tickets:
            need(t.bonus, f"참여권 {t.key} bonus", set(currencies))
        for g in self.games:
            need([g.ticket], f"게임 {g.key} ticket", set(tickets))
            if isinstance(g, FlowBoard):
                need(g.clear_bonus, f"게임 {g.key} clear_bonus")
                for x in g.extras:
                    need(x.give, f"게임 {g.key} extras")
                for c in g.cells:
                    need(c.coin or {}, f"게임 {g.key} {c.grade} coin", set(currencies))
            elif isinstance(g, FlowDraw):
                if g.currency is not None:
                    need([g.currency], f"게임 {g.key} currency", set(currencies))
            elif isinstance(g, FlowScript):
                need(g.grant_max, f"게임 {g.key} grant_max")
            else:
                need([g.points], f"게임 {g.key} points", set(currencies))
        for o in self.exchange:
            need(o.cost, f"교환 {o.label} cost", set(currencies))
            need(o.give, f"교환 {o.label} give")
        return self


EVENT_CONFIG = {
    "crystal_shop": CrystalShopConfig,
    "key_shop": KeyShopConfig,
    "sss_board": SssBoardConfig,
    "flow": FlowConfig,
}


def has_script(kind: str, config: Dict[str, Any]) -> bool:
    """규칙을 웹 스킨이 쓰는 script 게임이 있는 회차인지(스킨 없이는 못 연다)."""
    return kind == "flow" and any(g.get("type") == "script" for g in config.get("games", []))


def reward_sns(kind: str, config: Dict[str, Any]) -> List[int]:
    """회차 config 가 가리키는 보상 확률표 sn(교환 목록·판 칸). 검사를 통과한 config 를 받는다."""
    sns = [int(o["sn"]) for o in config.get("exchange", []) if o.get("sn") is not None]
    if kind == "sss_board":
        for board in (config.get("special"), config.get("normal")):
            for cell in (board or {}).get("cells", []):
                sns.extend(int(sn) for sn in cell["choice_sns"])
    elif kind == "flow":
        for game in config.get("games", []):
            for cell in game.get("cells", []):
                sns.extend(int(sn) for sn in cell["choice_sns"])
            if game.get("sn") is not None:
                sns.append(int(game["sn"]))
            for tier in game.get("tiers", []):
                sns.extend(int(o["sn"]) for o in tier["outcomes"] if o.get("sn") is not None)
            sns.extend(int(sn) for sn in game.get("sns", []))
            sns.extend(int(sn) for sn in game.get("tables", []))
    return sorted(set(sns))


class ConfigError(ValueError):
    pass


def _validate(table: Dict[str, type], kind: str, config: Any) -> Dict[str, Any]:
    model = table.get(kind)
    if model is None:
        raise ConfigError(f"알 수 없는 종류: {kind}")
    try:
        return model.model_validate(config or {}).model_dump(mode="json")
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first.get("loc", ())) or "config"
        raise ConfigError(f"{where}: {first.get('msg')}") from None


def validate_product_config(kind: str, config: Any) -> Dict[str, Any]:
    return _drop_empty_images(_validate(PRODUCT_CONFIG, kind, config))


def validate_event_config(kind: str, config: Any) -> Dict[str, Any]:
    return _validate(EVENT_CONFIG, kind, config)

