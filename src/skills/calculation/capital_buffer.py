"""Kapitalbufferten E_min enligt PR-ITP1-028 som ren beräkning (A8 steg b, B-059 punkt 2, P6-A8-001 A8-3).

    E_min = Σ_i max(0, V_stress_i − C_i) + 12 × ΣM_nästa månad

per uttagsdel i. V_stress värderar delens låsta garanti på varje garantidels historiska grund (SIM-HIST eller
SIM-G) med dödsrisken × 0,80 till och med ålder 100, svansens ankare omräknat från den lägre q100, noll
nettoränta och full oändlig svans (`stress_model`). Per del:

    V_stress = Σ_j G_j × A_j_stress + (ceil_öre(ΣG_j) − ΣG_j) × max_j A_j_stress

och minst `golv × max_j A_j_stress` när ett bindande livsvarigt beloppsgolv är högre än ceil_öre(ΣG_j). Golvet
värderas så över hela livslängden – en medvetet försiktig buffertvärdering, som regeln säger.

Detta är vald simuleringsbuffert, inte LTF:s kapitalkrav eller solvens. Beloppen räknas i Decimal med
faktorerna i utdragets precision; E_min avrundas uppåt till öre först i rapporteringen.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal

from skills.calculation import actuarial_annuity as aa
from skills.calculation.payout_plan import ceil_cents

#: Dödsrisken i stressen relativt delens egen garantigrund (PR-ITP1-028)
STRESS_RISK = 0.80
#: Likviditetsdelen: så många månader av nästa månads pågående pension
LIQUIDITY_MONTHS = 12
ZERO = Decimal(0)
AMOUNT = Decimal("0.000001")
CENT = Decimal("0.01")


def stress_model(model: tuple[aa.MortalityBasis, float]) -> tuple[aa.MortalityBasis, float]:
    """En garantigrunds (dödlighet, nettoränta) i stressen: risken × 0,80 och noll ränta.

    `MortalityBasis.scaled` multiplicerar riskfaktorn, så den lägre q100 flyttar även svansens ankare;
    intensitetsökningen och taket är grundens egna.
    """
    mortality, _ = model
    return mortality.scaled(STRESS_RISK), 0.0


@dataclass(frozen=True)
class PartStress:
    """V_stress för en uttagsdel och dess delar."""

    value: Decimal  # V_stress
    guarantees: Decimal  # Σ G_j × A_j_stress
    rounding: Decimal  # (ceil_öre(ΣG_j) − ΣG_j) × max A_j_stress
    floor: Decimal | None  # golv × max A_j_stress när golvet är högre än ceil_öre(ΣG_j), annars None


NONE = PartStress(ZERO, ZERO, ZERO, None)


def part_stress(rows: Sequence[tuple[Decimal, Decimal]], floor: Decimal | None = None) -> PartStress:
    """V_stress ur delens (G_j, A_j_stress) och ett eventuellt bindande livsvarigt golv (PR-ITP1-009)."""
    if not rows:
        return NONE
    total = sum((g for g, _ in rows), ZERO)
    biggest = max(a for _, a in rows)
    guarantees = sum((g * a for g, a in rows), ZERO).quantize(AMOUNT)
    rounding = ((ceil_cents(total) - total) * biggest).quantize(AMOUNT)
    floor_value = (floor * biggest).quantize(AMOUNT) if floor is not None and floor > ceil_cents(total) else None
    value = guarantees + rounding
    if floor_value is not None:
        value = max(value, floor_value)
    return PartStress(value, guarantees, rounding, floor_value)


def stress_gap(value: Decimal, capital: Decimal) -> Decimal:
    """max(0, V_stress − C): det kundkapitalet inte täcker i stressen."""
    return max(ZERO, value - capital)


def liquidity(amounts: Sequence[Decimal]) -> Decimal:
    """12 × ΣM för nästa månads pågående pension."""
    return LIQUIDITY_MONTHS * sum(amounts, ZERO)


def e_min(gap: Decimal, liquidity_part: Decimal) -> Decimal:
    """E_min = stressgap + likviditetsdel, avrundat uppåt till öre."""
    return (gap + liquidity_part).quantize(CENT, ROUND_CEILING)


__all__ = ["LIQUIDITY_MONTHS", "STRESS_RISK", "PartStress", "e_min", "liquidity", "part_stress", "stress_gap",
           "stress_model"]
