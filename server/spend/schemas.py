# spend/schemas.py
"""개봉 시뮬레이터 운영자 API 요청/응답 모델."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator

from .config import EVENT_KINDS, PRODUCT_EVENT_KIND, PRODUCT_KINDS

# 상품·상자 그림 주소. 넥슨 상점 이미지를 그대로 붙여 넣는다(*.nexon.com 은 응답 때 CDN 으로 감싼다).
ImageUrl = Annotated[str, Field(max_length=500, pattern=r"^https://[^\s]+$")]


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    product_kind: str
    sn: Optional[int] = Field(default=None, ge=1)
    bundle_count: int = Field(default=1, ge=1, le=1000)
    # 판매가는 FC 와 캐시(원) 중 하나다. 캐시 상품([FCO 전용] 묶음 등)은 fc_price 를 0 으로 둔다.
    fc_price: int = Field(default=0, ge=0, le=10_000_000)
    list_fc_price: Optional[int] = Field(default=None, gt=0, le=10_000_000)
    cash_price: Optional[int] = Field(default=None, gt=0, le=100_000_000)
    account_limit: Optional[int] = Field(default=None, ge=1, le=1000)
    coin_reward: int = Field(default=0, ge=0, le=100_000)
    config: Dict[str, Any] = Field(default_factory=dict)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0)
    note: Optional[str] = Field(default=None, max_length=200)
    image_url: Optional[ImageUrl] = None
    # 열쇠 상자·크리스탈 참여권·절구 참여권이 속한 회차. pack 은 비운다.
    event_id: Optional[int] = Field(default=None, ge=1)
    sim_visible: bool = True

    @model_validator(mode="after")
    def _check(self) -> "ProductIn":
        if self.product_kind not in PRODUCT_KINDS:
            raise ValueError(f"product_kind 는 {PRODUCT_KINDS} 중 하나입니다")
        if (self.fc_price > 0) == (self.cash_price is not None):
            raise ValueError("판매가는 FC 와 캐시 중 하나만 적습니다")
        if self.cash_price is not None and self.list_fc_price is not None:
            raise ValueError("캐시 상품은 정가 FC 를 비웁니다")
        # 크리스탈 참여권은 판 확률표가 공개되지 않을 수 있어 sn 이 없어도 된다(칸마다 같은 확률).
        if self.product_kind in ("pack", "key_box") and self.sn is None:
            raise ValueError("이 종류는 확률표 sn 이 필요합니다")
        if (self.product_kind in PRODUCT_EVENT_KIND) != (self.event_id is not None):
            raise ValueError("열쇠·크리스탈·절구 상품은 회차가 필요하고, pack 은 회차가 없습니다")
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("종료가 시작보다 늦어야 합니다")
        return self


class ProductOrderIn(BaseModel):
    """콘솔 상품 목록을 끌어 놓은 뒤의 id 순서(위에서 아래로)."""
    ids: List[int] = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def _check(self) -> "ProductOrderIn":
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("같은 상품 id 가 두 번 들어 있습니다")
        return self


class EventIn(BaseModel):
    """이벤트 회차. 규칙은 config(종류별 검사는 spend.config), 상품은 product.event_id 로 붙는다."""
    title: str = Field(min_length=1, max_length=60)
    event_kind: str
    config: Dict[str, Any] = Field(default_factory=dict)
    starts_at: datetime
    ends_at: datetime
    is_active: bool = True
    # 켜져 있어도 운영자 계정 앱에만 보인다(출시 전 폰 시험). 끄면 공개된다.
    is_preview: bool = False
    sort_order: int = Field(default=0, ge=0)
    note: Optional[str] = Field(default=None, max_length=200)
    image_url: Optional[ImageUrl] = None

    @model_validator(mode="after")
    def _check(self) -> "EventIn":
        if self.event_kind not in EVENT_KINDS:
            raise ValueError(f"event_kind 는 {EVENT_KINDS} 중 하나입니다")
        if self.ends_at <= self.starts_at:
            raise ValueError("종료가 시작보다 늦어야 합니다")
        return self


class EventCloneIn(BaseModel):
    """지난 회차 복제. 규칙·상품을 그대로 베끼고 이름·기간만 새로 받는다. sn 은 콘솔에서 고친다."""
    title: str = Field(min_length=1, max_length=60)
    starts_at: datetime
    ends_at: datetime

    @model_validator(mode="after")
    def _check(self) -> "EventCloneIn":
        if self.ends_at <= self.starts_at:
            raise ValueError("종료가 시작보다 늦어야 합니다")
        return self


class PoolRule(BaseModel):
    season_ids: List[int] = Field(default_factory=list, max_length=300)
    strongs: List[int] = Field(default_factory=list, max_length=13)
    min_ovr: Optional[int] = Field(default=None, ge=1, le=300)

    @model_validator(mode="after")
    def _strongs(self) -> "PoolRule":
        if any(s < 1 or s > 13 for s in self.strongs):
            raise ValueError("강화 단계는 1~13 입니다")
        return self


class PoolCard(BaseModel):
    spid: int = Field(ge=1)
    strong: int = Field(ge=1, le=13)


class PoolSaveRequest(BaseModel):
    rule: PoolRule = Field(default_factory=PoolRule)
    cards: List[PoolCard] = Field(max_length=20_000)
    confirm: bool = False
    note: Optional[str] = Field(default=None, max_length=200)


class TableImageIn(BaseModel):
    """하위 상자(확률표) 그림. 비우면 지운다."""
    image_url: Optional[ImageUrl] = None
