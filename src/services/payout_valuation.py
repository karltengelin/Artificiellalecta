"""Uttagsdelar med beslutad plan i värderingens journalutdrag (A8 steg a, B-059 punkt 1, P6-A8-001 A8-2).

Journalutdraget (`services.ledger_extract`) märkte tidigare en försäkring med beslutad plan som *ej beräknad*.
Här läses i stället varje uttagsdel med det värderingen och E_min behöver vid ett stängt månadsslut t:

- **Planen** är den version som gäller första månaden efter t (`payout_plans.plans_in_force`). Planer för
  månad t+1 beslutas efter att t stängts, så en värdering per t räknar med månadens planbeslut (A8-4).
  En del utan beslutad plan får referensplanen livsvarigt från 66, som i S-04.
- **Garantidelarna** räknas om till planen med samma värdebevarande omräkning som planbeslutet och
  månadsstängningen (PR-ITP1-008): `G_j_ny = G_j × A_gj(nuvarande plan) / A_gj(ny plan)` på delens egen
  garantigrund vid t. En rad som redan är räknad på planen behåller sitt G_j.
- **Golvet** är senast beslutade M för en livsvarig del (PR-ITP1-009, `payout_plan.amount_floor`). Det
  binder de återstående rättigheterna av de första 60 och värderas bara där.
- **Kapitalet** är summan av kundkapitalets spår på delen.

Ren läsning; ingenting skrivs.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from models import PayoutPart, PayoutPlan
from services import capital_ledger as cl
from services import payout_plans as pl
from services.valuation_extract import (
    GUARANTEE_FAMILIES,
    PRECISION,
    _adopted,
    _Guarantee,
)
from skills.calculation import actuarial_annuity as aa
from skills.calculation import payout_plan as pp

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class PartRow:
    """En garantidel på uttagsdelen, räknad på delens plan vid värderingsdagen."""

    source: object  # LedgerGuaranteePart
    guarantee: Decimal  # G_j på planen, kronor per månad
    factor: Decimal  # A_gj på planen och delens egen garantigrund


@dataclass(frozen=True)
class PartPlan:
    part_id: uuid.UUID
    part_number: int
    planned: bool
    schedule: pp.Schedule
    floor: Decimal | None  # bindande golv (senast beslutade M) för livsvarig del, annars None
    floor_rights: int  # återstående rättigheter efter värderingen som golvet binder
    capital: Decimal
    rows: tuple[PartRow, ...]

    @property
    def guarantee(self) -> Decimal:
        return sum((r.guarantee for r in self.rows), Decimal(0))


def plans_for(session: Session, part_ids, valuation_date: date) -> dict[uuid.UUID, PayoutPlan]:
    """Planversionen per del som gäller första månaden efter värderingsdagen."""
    if not pl.plans_present(session):
        return {}
    return pl.plans_in_force(session, part_ids, aa.first_month_after(valuation_date))


def decided_amount(session: Session, plan: PayoutPlan, month: date) -> tuple[Decimal, str]:
    """(senast beslutade M för månaden, formen beslutet gjordes för): planens M eller ett senare beloppsbeslut."""
    m, form = plan.m_sek, plan.form
    if pl.AMOUNT_TABLE in set(inspect(session.connection()).get_table_names()):
        from services import (
            pension_claims as pc,  # steg 5:s tabeller; importeras bara när de finns
        )

        row = pc.amounts_by_part(session, [plan.payout_part_id], month).get(plan.payout_part_id)
        if row is not None and row.effective_month >= plan.effective_month:
            m = row.m_sek
            form = plan.form if row.plan_id == plan.id else session.get(PayoutPlan, row.plan_id).form
    return Decimal(str(m)).quantize(Decimal("0.01")), form


def binding_floor(session: Session, plan: PayoutPlan, month: date) -> Decimal | None:
    """Senast beslutade M som golv för en livsvarig del: planens M eller ett senare beloppsbeslut (PR-ITP1-009)."""
    m, form = decided_amount(session, plan, month)
    if plan.form != "lifelong" or form != "lifelong":
        return None
    return m


def floor_rights(schedule: pp.Schedule, valuation_date: date) -> int:
    """Återstående rättigheter efter värderingen av de första 60 (golvet gäller bara dem)."""
    if schedule.form != "lifelong":
        return 0
    start = max(schedule.first_right, aa.first_month_after(valuation_date))
    return max(0, pp.FLOOR_RIGHTS - schedule.rights_before(start))


def part_plans(session: Session, valuation_date: date, birth_of: dict[uuid.UUID, date], rows_of: dict,
               tracks: list[cl.Track], plans: dict[uuid.UUID, PayoutPlan]) -> dict[uuid.UUID, PartPlan]:
    """Delarna i `birth_of` (del → modellens födelsedag) med plan, golv, kapital och omräknade garantidelar."""
    guarantee = _Guarantee([r for f in GUARANTEE_FAMILIES for r in _adopted(session, f)])
    numbers = dict(session.execute(select(PayoutPart.id, PayoutPart.part_number)
                                   .where(PayoutPart.id.in_(list(birth_of)))).all())
    capital: dict[uuid.UUID, Decimal] = defaultdict(lambda: ZERO)
    for t in tracks:
        capital[t.payout_part_id] += t.balance
    linked = pl._plans_by_id(session, [r.plan_id for rs in rows_of.values() for r in rs
                                       if r.plan_kind == "plan"])
    out = {}
    first = aa.first_month_after(valuation_date)
    for part_id, birth in birth_of.items():
        plan = plans.get(part_id)
        if plan is not None:
            schedule = pl.schedule_of(plan)
            floor = binding_floor(session, plan, first)
        else:
            schedule, floor = pp.Schedule(aa.reference_start(birth, valuation_date), None), None
        converted = []
        for row in sorted(rows_of.get(part_id, []), key=lambda r: (r.received_month, cl.origin_ref(r))):
            if plan is None or (row.plan_kind == "plan" and row.plan_id == plan.id):
                converted.append(PartRow(row, row.guarantee_sek_per_month, Decimal(row.factor)))
                continue
            model = guarantee.models[row.basis_code]
            old = pl.factor(model, birth, valuation_date, pl.guarantee_schedule(row, linked))
            new = pl.factor(model, birth, valuation_date, schedule)
            _, g_new = pp.recalculated(row.guarantee_sek_per_month, old, new)
            converted.append(PartRow(row, g_new.quantize(PRECISION), new))
        rights = floor_rights(schedule, valuation_date) if floor is not None else 0
        out[part_id] = PartPlan(part_id=part_id, part_number=numbers[part_id], planned=plan is not None,
                                schedule=schedule, floor=floor if rights else None, floor_rights=rights,
                                capital=capital.get(part_id, ZERO), rows=tuple(converted))
    return out


__all__ = ["PartPlan", "PartRow", "binding_floor", "decided_amount", "floor_rights", "part_plans", "plans_for"]
