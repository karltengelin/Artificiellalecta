"""Känsligheter vid kvartalsvärderingen: ΔFTA, ΔVÅ och ΔU per kohort (A8 steg c, B-059, kontraktet A1 §8).

Ren beräkning utan databas. Basen är värderingsgrundens modell (`fta_valuation.ValuationModel`); varje
känslighet ändrar en del av modellen och värderar samma försäkringar igen:

- **räntekurvan** ±50 och ±100 bp parallellt på spoträntorna (skatteavdraget s_y oförändrat);
- **dödsrisken** −10 % och −20 % (`MortalityBasis.scaled`, samma skalning som PR-028:s stress; svansens ankare
  följer den lägre q100);
- **driftkostnaderna** +10 % under uppskov och utbetalning (indexeringen oförändrad);
- **avkastningschocken på C** (−20 % aktier) är *ej beräknad*: den kräver aktieandelen på tillgångssidan, som
  inte finns ännu (projekt 5). Karl valde 2026-12-01 att markera den i stället för att anta en andel.

Utfallet per kohort är skillnaden mot basen i FTA, VÅ och U, med lagrade belopp (sex decimaler).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from skills.calculation import actuarial_annuity as aa
from skills.calculation import fta_valuation as fv


@dataclass(frozen=True)
class Shock:
    key: str
    label: str
    rate_shift_bp: int = 0
    mortality_factor: float = 1.0
    expense_factor: float = 1.0
    #: Skälet när känsligheten inte kan räknas; None = räknas
    not_calculated: str | None = None


C_SHOCK_REASON = ("Tillgångssidan saknas (projekt 5): aktieandelen i C är inte definierad, så chocken −20 % aktier "
                  "kan inte räknas. Karl 2026-12-01: ej beräknad tills vidare.")
SHOCKS = (
    Shock("curve_plus_50", "Räntekurvan +50 bp", rate_shift_bp=50),
    Shock("curve_minus_50", "Räntekurvan −50 bp", rate_shift_bp=-50),
    Shock("curve_plus_100", "Räntekurvan +100 bp", rate_shift_bp=100),
    Shock("curve_minus_100", "Räntekurvan −100 bp", rate_shift_bp=-100),
    Shock("mortality_minus_10", "Dödsrisken −10 %", mortality_factor=0.90),
    Shock("mortality_minus_20", "Dödsrisken −20 %", mortality_factor=0.80),
    Shock("expenses_plus_10", "Driftkostnaderna +10 %", expense_factor=1.10),
    Shock("capital_equity_minus_20", "Avkastningschock på C (−20 % aktier)", not_calculated=C_SHOCK_REASON),
)


def shocked_model(model: fv.ValuationModel, shock: Shock) -> fv.ValuationModel:
    """Värderingsgrundens modell med en känslighet."""
    if shock.not_calculated is not None:
        raise ValueError(f"{shock.key} räknas inte: {shock.not_calculated}")
    mortality = model.mortality.scaled(shock.mortality_factor) if shock.mortality_factor != 1 else model.mortality
    curve = model.curve
    if shock.rate_shift_bp:
        curve = aa.DiscountCurve(tuple((t, r + shock.rate_shift_bp / 10000) for t, r in model.curve.points),
                                 model.curve.tax_reduction)
    expenses = model.expenses
    if shock.expense_factor != 1:
        expenses = replace(expenses, deferred_per_year=expenses.deferred_per_year * shock.expense_factor,
                           payout_per_year=expenses.payout_per_year * shock.expense_factor)
    return fv.ValuationModel(mortality, curve, expenses)


@dataclass
class Delta:
    """Skillnaden mot basen för en grupp försäkringar."""

    policies: int = 0
    fta: Decimal = Decimal(0)
    surplus: Decimal = Decimal(0)
    deficit: Decimal = Decimal(0)

    def add(self, base: fv.PolicyValue, shocked: fv.PolicyValue) -> None:
        self.policies += 1
        self.fta += shocked.fta - base.fta
        self.surplus += shocked.surplus - base.surplus
        self.deficit += shocked.deficit - base.deficit


def deltas(base: Iterable[fv.PolicyValue], shocked: Iterable[fv.PolicyValue],
           cohort_of: Callable[[int], str]) -> tuple[Delta, dict[str, Delta]]:
    """(totalen, per kohort) för samma försäkringar i samma ordning."""
    total, cells = Delta(), defaultdict(Delta)
    for b, s in zip(base, shocked, strict=True):
        if b.policy_id != s.policy_id:
            raise ValueError("Basen och känsligheten ska ha samma försäkringar i samma ordning")
        total.add(b, s)
        cells[cohort_of(b.birth_year)].add(b, s)
    return total, dict(sorted(cells.items()))


def sensitivities(model: fv.ValuationModel, valuation: date, policies: list[fv.PolicyInput],
                  base: list[fv.PolicyValue], cohort_of: Callable[[int], str],
                  shocks: Iterable[Shock] = SHOCKS) -> list[tuple[Shock, tuple[Delta, dict[str, Delta]] | None]]:
    """Varje känslighet med (totalen, per kohort), eller None när den inte räknas."""
    out = []
    for shock in shocks:
        if shock.not_calculated is not None:
            out.append((shock, None))
            continue
        shocked = fv.value_policies(shocked_model(model, shock), valuation, policies)
        out.append((shock, deltas(base, shocked, cohort_of)))
    return out


__all__ = ["C_SHOCK_REASON", "SHOCKS", "Delta", "Shock", "deltas", "sensitivities", "shocked_model"]
