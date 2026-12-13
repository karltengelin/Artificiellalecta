"""Låst syntetisk marknad och obligatoriska riskkontroller för Paket D:s orderprov."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from services.errors import BlockedError, InvalidInputError
from services.paper_portfolio import ClosingPrice, PortfolioValue, allocation_violations
from simulation.paper_portfolio_month import INSTRUMENTS, demo_prices, opening_portfolio
from utils.bank_calendar import is_bank_day
from utils.checksums import canonical_hash

D = Decimal
ZERO = D(0)
SCENARIO = "capital-order-diagnostic-2026-v1"
POLICY = "SD-KAP-001 v0.1 · syntetisk orderpolicy v1"
GUIDELINE = Path(__file__).resolve().parents[2] / "05_styrdokument/03_riktlinjer/placeringsriktlinje.md"
FIRST_DAY = date(2026, 10, 26)
LAST_DAY = date(2026, 11, 6)
MAX_FUND = D(".60")
MAX_ISSUER = D(".05")
MAX_GROUP = D(".10")
MAX_FX = D(".35")
MAX_STRESS = D(".20")
WARN_STRESS = D(".15")
CASH_FLOOR = D(".05")
CASH_NEED = D("3000")


@dataclass(frozen=True)
class Exposure:
    issuer: str
    group: str
    fraction: Decimal
    foreign_currency: bool = False
    credit: str | None = None


@dataclass(frozen=True)
class FundRisk:
    exposure: tuple[Exposure, ...]
    duration: Decimal
    liquid: bool


def _exposure(prefix: str, number: int, fraction: str, *, fx: bool = False, credit: str | None = None):
    return tuple(Exposure(f"{prefix}-{i}", f"{prefix}-{i}", D(fraction), fx, credit) for i in range(1, number + 1))


RISK_INPUT = {
    "TEST-RANTA": FundRisk((Exposure("syntetiska-staten", "syntetiska-staten", D(".80"), credit="sovereign"),
                           *_exposure("säkerställd", 4, ".05", credit="AA")), D("4"), True),
    "TEST-GLOBAL": FundRisk(_exposure("global", 10, ".10", fx=True), ZERO, True),
    "TEST-SVERIGE": FundRisk(_exposure("svensk", 5, ".20"), ZERO, True),
}


def at(day: date, clock: time) -> datetime:
    return datetime.combine(day, clock, tzinfo=UTC)


def known_at(day: date) -> datetime:
    return at(day, time(17))


def validate_day(day: date) -> None:
    if not FIRST_DAY <= day <= LAST_DAY or not is_bank_day(day):
        raise InvalidInputError("Välj en bankdag i den låsta provperioden 26 oktober–6 november 2026.")


class OrderMarket:
    """Förklarad, ändlig provkalender. Fondernas NAV blir känd 30 minuter efter observation."""

    def __init__(self) -> None:
        days = (FIRST_DAY + timedelta(days=n) for n in range((LAST_DAY - FIRST_DAY).days + 1))
        self._prices = {
            day: {key: replace(quote, available_at=known_at(day), price_kind="unadjusted_nav")
                  for key, quote in demo_prices(day).items()}
            for day in days if is_bank_day(day)
        }
        self.risk_input = RISK_INPUT.copy()
    @property
    def market_version(self) -> str:
        return canonical_hash({
            "scenario": SCENARIO, "currency": "SEK", "fund_events": "none_declared",
            "prices": {day.isoformat(): {key: quote.basis() for key, quote in rows.items()}
                       for day, rows in self._prices.items()},
        })

    @property
    def policy_version(self) -> str:
        guideline = GUIDELINE.read_text(encoding="utf-8")
        return canonical_hash({
            "policy": POLICY, "guideline_sha256": sha256(guideline.encode()).hexdigest(),
            "issuer": MAX_ISSUER, "group": MAX_GROUP, "fund": MAX_FUND, "fx": MAX_FX,
            "cash_floor": CASH_FLOOR, "cash_need": CASH_NEED, "stress_stop": MAX_STRESS,
            "stress_warning": WARN_STRESS, "risk_input": {key: asdict(value) for key, value in self.risk_input.items()},
        })

    def quotes(self, day: date, cutoff: datetime) -> dict[str, ClosingPrice]:
        validate_day(day)
        quotes = {key: quote for key, quote in self._prices.get(day, {}).items()
                  if quote.available_at <= cutoff}
        if (
            quotes.keys() != INSTRUMENTS.keys()
            or any(quote.price_kind != "unadjusted_nav" for quote in quotes.values())
        ):
            raise BlockedError("Giltig ojusterad NAV för alla tre fonder måste vara tillgänglig vid kontrolltidpunkten.")
        return quotes

    def portfolio(self):
        item = opening_portfolio()
        item.scenario_code = SCENARIO
        item.guideline_reference = POLICY
        item.guideline_hash = self.policy_version
        item.scenario_basis = item.scenario_basis | {"market_data_sha256": self.market_version}
        return item


def risk_report(value: PortfolioValue, market: OrderMarket, *, funds=None, fixed_income="TEST-RANTA") -> dict:
    violations = allocation_violations(value.weights)
    issuers: dict[str, Decimal] = {}
    groups: dict[str, Decimal] = {}
    currency = ZERO
    duration = ZERO
    sovereign = ZERO
    credit_share = ZERO
    liquid_value = ZERO
    max_fund = ZERO
    for fund, amount in value.market_values_sek.items():
        profile = market.risk_input.get(fund)
        if profile is None or sum(row.fraction for row in profile.exposure) != 1:
            raise BlockedError(f"Obligatorisk risksammansättning saknas för {fund}.")
        weight = amount / value.nav_sek
        if funds is None or fund in funds:
            max_fund = max(max_fund, weight)
        if profile.liquid:
            liquid_value += weight
        if fund == fixed_income:
            duration = profile.duration
            if not 2 <= duration <= 8:
                violations["duration"] = D(1)
        for row in profile.exposure:
            share = row.fraction * weight
            currency += share if row.foreign_currency else ZERO
            if row.credit == "sovereign":
                if fund == fixed_income:
                    sovereign += row.fraction
                continue
            if fund == fixed_income:
                if row.credit not in {"AAA", "AA+", "AA", "AA-"}:
                    raise BlockedError("Tillåtet kreditbetyg saknas i det syntetiska ränteunderlaget.")
                credit_share += share
            issuers[row.issuer] = issuers.get(row.issuer, ZERO) + share
            groups[row.group] = groups.get(row.group, ZERO) + share
    max_issuer = max(issuers.values(), default=ZERO)
    max_group = max(groups.values(), default=ZERO)
    equity = value.weights["global_equity"] + value.weights["swedish_equity"]
    # Kombinerat stressfall. FX appliceras på de globala innehav som återstår efter aktiefallet.
    stress = D(".35") * equity + D(".15") * D(".65") * currency
    stress += D(".01") * duration * (value.weights["sek_fixed_income"] + credit_share)
    cash_required = max(CASH_NEED, CASH_FLOOR * value.nav_sek)
    checks = {
        "fondvikt": max_fund - MAX_FUND, "emittent": max_issuer - MAX_ISSUER, "grupp": max_group - MAX_GROUP,
        "valuta": currency - MAX_FX, "andel svensk stat i räntedelen": D(".50") - sovereign,
        "stress": stress - MAX_STRESS, "likviditet": (cash_required - value.free_cash_sek) / value.nav_sek,
        "fondlikviditet": D(1) if any(not fund.liquid for fund in market.risk_input.values()) else ZERO,
    }
    violations.update({key: max(number, ZERO) for key, number in checks.items()})
    return {
        "weights": value.weights, "issuer_max": max_issuer, "group_max": max_group, "fund_max": max_fund,
        "foreign_currency": currency, "duration": duration, "sovereign_share": sovereign,
        "credit_share": credit_share, "liquid_share": liquid_value, "stress_loss": stress,
        "stress_warning": stress > WARN_STRESS, "cash_required": cash_required,
        "violations": {key: number for key, number in violations.items() if number > ZERO},
    }


def check_transition(before: dict, after: dict, *, allow_reduction: bool) -> None:
    current = after["violations"]
    if not current:
        return
    prior = before["violations"]
    if (
        allow_reduction and prior
        and all(value <= prior.get(key, ZERO) for key, value in current.items())
        and current != prior
    ):
        return
    raise BlockedError("Risk- eller likviditetsgräns stoppar ordergruppen: " + ", ".join(sorted(current)) + ".")
