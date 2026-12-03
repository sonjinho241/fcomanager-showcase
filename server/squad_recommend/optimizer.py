# squad_recommend/optimizer.py
"""예산·급여 안에서 자리별 비중을 따라 선발 11명을 고르는 순수 로직.

DB·HTTP 를 모른다. 호출부가 자리마다 후보(`CardOption`)를 만들어 넘긴다.

순서
1. 자리마다 후보를 지배 제거로 줄인다(`pareto_layers`). 더 싸고 급여도 같거나 낮은데
   OVR 이 같거나 높은 후보가 있으면 버린다. 같은 실존 선수를 두 자리에 못 쓰므로
   1등 경계만이 아니라 몇 겹을 남긴다.
2. 자리 상한을 `λ × 비중 × 예산` 으로 두고, 비중이 큰 자리부터 상한 안에서 OVR 이 가장
   높은 후보를 고른다. 급여가 넘으면 자리 상한 안에서 OVR 을 가장 적게 잃으며 급여를
   줄이는 교체를 반복한다.
3. 총액이 예산 안에 드는 가장 큰 λ 를 이분 탐색한다. 모든 자리 상한이 같은 비율로
   커지므로 분배 모양(어느 자리에 돈을 몰지)이 유지된다.
4. 남은 자투리 돈으로, 자리 상한을 조금(UPGRADE_SLACK) 넘는 데까지만 업그레이드한다.

목표는 "OVR 합 최대"가 아니라 "랭커(또는 사용자)가 정한 분배를 지키면서 그 안에서 가장
강하게"다. 남은 돈을 돈 대비 OVR 이 가장 오르는 곳에 제한 없이 쓰게 했더니 500억 예산에서
풀백 한 명이 예산의 43% 를 가져갔다(2026-11-12 스모크). 그래서 4단계에 상한을 둔다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

DEFAULT_SALARY_CAP = 315


@dataclass(frozen=True)
class CardOption:
    """한 자리에 놓을 수 있는 카드 × 강화단계 하나."""

    spid: int
    grade: int
    price: int
    pay: int
    ovr: int

    @property
    def pid(self) -> int:
        # spid = 시즌(앞) + 실존 선수 번호(뒤 6자리). 같은 pid 는 한 스쿼드에 한 장만.
        return self.spid % 1_000_000


@dataclass(frozen=True)
class SlotPick:
    slot: str
    option: CardOption
    target_share: float
    locked: bool = False


@dataclass
class Recommendation:
    picks: list[SlotPick]
    budget: int
    salary_cap: int
    notes: list[str] = field(default_factory=list)

    @property
    def total_price(self) -> int:
        return sum(p.option.price for p in self.picks)

    @property
    def total_pay(self) -> int:
        return sum(p.option.pay for p in self.picks)

    @property
    def total_ovr(self) -> int:
        return sum(p.option.ovr for p in self.picks)


class InfeasibleSquad(ValueError):
    """예산·급여 안에 11명을 채울 수 없다."""


def pareto_layers(options: Iterable[CardOption], layers: int = 3) -> list[CardOption]:
    """(가격↓, 급여↓, OVR↑) 지배 제거를 `layers` 겹 반복해 남긴 후보(가격 오름차순)."""
    remaining = sorted(options, key=lambda o: (o.price, -o.ovr, o.pay))
    kept: list[CardOption] = []
    for _ in range(layers):
        if not remaining:
            break
        front, rest = _pareto_front(remaining)
        kept.extend(front)
        remaining = rest
    kept.sort(key=lambda o: (o.price, -o.ovr, o.pay))
    return kept


def _pareto_front(sorted_options: Sequence[CardOption]) -> tuple[list[CardOption], list[CardOption]]:
    # 가격 오름차순으로 훑으며 "급여 p 이하에서 지금까지 본 최고 OVR" 을 유지한다.
    # 급여 종류는 수십 개라 급여별 최고값 dict 를 매번 훑어도 충분히 싸다.
    best_by_pay: dict[int, int] = {}
    front: list[CardOption] = []
    rest: list[CardOption] = []
    for option in sorted_options:
        best = max((ovr for pay, ovr in best_by_pay.items() if pay <= option.pay), default=None)
        if best is not None and best >= option.ovr:
            rest.append(option)
            continue
        front.append(option)
        if best_by_pay.get(option.pay, -1) < option.ovr:
            best_by_pay[option.pay] = option.ovr
    return front, rest


UPGRADE_SLACK = 1.15
_SEARCH_STEPS = 30
_MAX_SCALE = 64.0


def recommend(
    slots: Sequence[str],
    shares: Mapping[str, float],
    budget: int,
    options_by_slot: Mapping[str, Sequence[CardOption]],
    *,
    salary_cap: int = DEFAULT_SALARY_CAP,
    locked: Mapping[str, CardOption] | None = None,
) -> Recommendation:
    locked = dict(locked or {})
    open_slots = [slot for slot in slots if slot not in locked]
    open_share_total = sum(shares.get(slot, 0.0) for slot in open_slots) or 1.0
    target = {slot: shares.get(slot, 0.0) / open_share_total for slot in open_slots}
    open_budget = budget - sum(option.price for option in locked.values())
    if open_budget < 0:
        raise InfeasibleSquad("고정한 선수만으로 예산을 넘습니다.")
    for slot in open_slots:
        if not options_by_slot.get(slot):
            raise InfeasibleSquad(f"{slot} 자리에 놓을 선수가 없습니다.")

    def caps_for(scale: float) -> dict[str, float]:
        return {slot: scale * target[slot] * open_budget for slot in open_slots}

    def fits(picks: dict[str, CardOption]) -> bool:
        return sum(o.price for o in picks.values()) <= budget

    # λ=0 이면 모든 자리가 가장 싼 후보 — 이것도 안 되면 불가능.
    best_picks = _assign(open_slots, target, caps_for(0.0), options_by_slot, locked, salary_cap)
    if best_picks is None or not fits(best_picks):
        raise InfeasibleSquad("예산·급여 안에 11명을 채울 수 없습니다.")

    low, high = 0.0, 1.0
    while high < _MAX_SCALE:
        trial = _assign(open_slots, target, caps_for(high), options_by_slot, locked, salary_cap)
        if trial is None or not fits(trial):
            break
        low, best_picks = high, trial
        high *= 2
    for _ in range(_SEARCH_STEPS):
        mid = (low + high) / 2
        trial = _assign(open_slots, target, caps_for(mid), options_by_slot, locked, salary_cap)
        if trial is not None and fits(trial):
            low, best_picks = mid, trial
        else:
            high = mid

    picks = best_picks
    caps = caps_for(low)
    importance = slot_importance(target)

    def used_pids(excluding: str | None = None) -> set[int]:
        return {o.pid for s, o in picks.items() if s != excluding}

    # 4. 자투리 돈 — 자리 상한의 UPGRADE_SLACK 배까지만.
    while True:
        slack = budget - sum(o.price for o in picks.values())
        pay_room = salary_cap - sum(o.pay for o in picks.values())
        move = _best_move(
            picks, open_slots, options_by_slot, used_pids,
            accept=lambda slot, cur, alt: alt.ovr > cur.ovr
            and alt.price - cur.price <= slack
            and alt.pay - cur.pay <= pay_room
            and alt.price <= caps[slot] * UPGRADE_SLACK,
            score=lambda slot, cur, alt: importance[slot] * (alt.ovr - cur.ovr) / max(alt.price - cur.price, 1),
            prefer_low=False,
        )
        if move is None:
            break
        picks[move[0]] = move[1]

    notes = [
        f"{slot}: 자리 예산 안에 후보가 없어 가장 싼 선수를 넣었습니다."
        for slot in open_slots
        if picks[slot].price > caps[slot] * UPGRADE_SLACK
    ]
    ordered = [
        SlotPick(
            slot=slot,
            option=picks[slot],
            target_share=target.get(slot, 0.0) * open_budget / budget if budget else 0.0,
            locked=slot in locked,
        )
        for slot in slots
    ]
    return Recommendation(picks=ordered, budget=budget, salary_cap=salary_cap, notes=notes)


def slot_importance(target: Mapping[str, float]) -> dict[str, float]:
    """급여 줄이기·업그레이드에서 자리 OVR 한 점의 무게.

    비중을 그대로 곱하면 GK(0.7%)가 급여를 비우는 자리가 돼 OVR 106 짜리가 들어갔다
    (2026-11-12 스모크, 500억). 평균 자리를 1 로 두고 비중 쪽으로 반만 기울인다 —
    ST 30% ≈ 2.1, GK 0.7% ≈ 0.54.
    """
    count = len(target) or 1
    return {slot: (1 + count * share) / 2 for slot, share in target.items()}


def _assign(open_slots, target, caps, options_by_slot, locked, salary_cap):
    """자리 상한 `caps` 로 11명을 고르고 급여를 맞춘다. 급여를 못 맞추면 None."""
    importance = slot_importance(target)
    picks: dict[str, CardOption] = dict(locked)
    for slot in sorted(open_slots, key=lambda s: -target[s]):
        taken = {o.pid for o in picks.values()}
        candidates = [o for o in options_by_slot[slot] if o.pid not in taken]
        if not candidates:
            return None
        within = [o for o in candidates if o.price <= caps[slot]]
        picks[slot] = (
            max(within, key=lambda o: (o.ovr, -o.price, -o.pay))
            if within
            else min(candidates, key=lambda o: (o.price, o.pay))
        )

    def used_pids(excluding: str | None = None) -> set[int]:
        return {o.pid for s, o in picks.items() if s != excluding}

    while sum(o.pay for o in picks.values()) > salary_cap:
        move = _best_move(
            picks, open_slots, options_by_slot, used_pids,
            accept=lambda slot, cur, alt: alt.pay < cur.pay
            and alt.price <= max(caps[slot], cur.price),
            score=lambda slot, cur, alt: importance[slot] * (cur.ovr - alt.ovr) / (cur.pay - alt.pay),
            prefer_low=True,
        )
        if move is None:
            return None
        picks[move[0]] = move[1]
    return picks


def _best_move(picks, open_slots, options_by_slot, used_pids, *, accept, score, prefer_low):
    best = None
    for slot in open_slots:
        current = picks[slot]
        taken = used_pids(excluding=slot)
        for alt in options_by_slot.get(slot, ()):
            if alt == current or alt.pid in taken or not accept(slot, current, alt):
                continue
            value = score(slot, current, alt)
            key = (value, alt.price) if prefer_low else (-value, alt.price)
            if best is None or key < best[0]:
                best = (key, slot, alt)
    return None if best is None else (best[1], best[2])
