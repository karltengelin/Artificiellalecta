"""Läs en månadsrapport vars kontrollsumma har godkänts av operatören."""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from capital.month import verify_month
from services.valuation_extract import month_end

MAX_REPORT_BYTES = 8 * 1024 * 1024
PERIOD_TOOL = "read_capital_approved_period"
TRADE_READING_LIMIT = 20
CENT = Decimal("0.01")
FLOW_TYPES = ("premium", "pension", "tax")
NonNegative = Annotated[Decimal, Field(ge=0)]


class ApprovedPeriodUnavailable(ValueError):
    pass


class _Closing(BaseModel):
    cash_sek: NonNegative
    receivable_sek: NonNegative
    payable_sek: NonNegative
    positions: dict[str, NonNegative] | None = None


class _Balance(BaseModel):
    date: date
    nav_after_flow_sek: NonNegative
    free_cash_sek: NonNegative
    price_effect_sek: Decimal | None = None
    execution_effect_sek: Decimal | None = None
    rounding_sek: Decimal | None = None
    direct_cost_sek: Decimal | None = None
    external_flows_sek: dict[str, Decimal] | None = None


class _Price(BaseModel):
    price: Decimal = Field(gt=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


class _Mark(BaseModel):
    at: datetime
    price_date: date | None
    prices: dict[str, _Price]


class _Trade(BaseModel):
    instrument: str = Field(min_length=1, max_length=100)
    date: date
    settlement: date
    signed_quantity: Decimal
    signed_gross: Decimal
    cost: NonNegative
    execution_price: _Price
    decision: str = Field(min_length=1, max_length=128)
    group: str | None = Field(max_length=128)
    opening: bool

    @property
    def quantity(self) -> Decimal:
        return abs(self.signed_quantity)

    @property
    def gross_sek(self) -> Decimal:
        return abs(self.signed_gross)


class _Month(BaseModel):
    period: date
    portfolio: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)
    currency: Literal["SEK"]
    closing_nav_sek: NonNegative
    closing: _Closing
    bridge: list[_Balance] = Field(min_length=1)
    trades: list[_Trade]
    opening_nav_sek: NonNegative | None = None
    twr: Decimal | None = None
    holdings: dict[str, str] | None = None
    marks: list[_Mark] | None = None


@dataclass(frozen=True)
class Allocation:
    bucket: str
    value_sek: Decimal
    weight_pct: Decimal


@dataclass(frozen=True)
class PositionValue:
    instrument: str
    bucket: str
    quantity: Decimal
    price_sek: Decimal
    value_sek: Decimal
    weight_pct: Decimal


@dataclass(frozen=True)
class PeriodAnalysis:
    movements: dict[str, Decimal] | None
    return_pct: Decimal | None
    price_date: date | None
    allocation: tuple[Allocation, ...] | None
    positions: tuple[PositionValue, ...] | None = None


@dataclass(frozen=True)
class ApprovedPeriod:
    month: _Month
    checksum: str
    decision_reference: str
    analysis: PeriodAnalysis
    opening: bool = False

    @property
    def cutoff(self) -> _Balance:
        return self.month.bridge[-1]

    @property
    def trades(self) -> list[_Trade]:
        return sorted((trade for trade in self.month.trades if not trade.opening),
                      key=lambda trade: trade.date, reverse=True)


def _rounded(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _movements(month: _Month) -> dict[str, Decimal] | None:
    parts = ("price_effect_sek", "execution_effect_sek", "rounding_sek", "direct_cost_sek")
    amounts = dict.fromkeys((*parts, *FLOW_TYPES), Decimal(0))
    for day in month.bridge:
        flows = day.external_flows_sek
        if flows is None or flows.keys() != set(FLOW_TYPES):
            return None
        for key in parts:
            value = getattr(day, key)
            if value is None:
                return None
            amounts[key] += value
        for key in FLOW_TYPES:
            amounts[key] += flows[key]
    if month.opening_nav_sek is None or month.opening_nav_sek + sum(amounts.values()) != month.closing_nav_sek:
        return None
    return amounts


def _allocation(month: _Month) -> tuple[date | None, tuple[Allocation, ...] | None, tuple[PositionValue, ...] | None]:
    positions, holdings = month.closing.positions, month.holdings
    if positions is None or holdings is None or not month.marks or not month.closing_nav_sek:
        return None, None, None
    mark = month.marks[-1]
    if mark.at.date() != month.bridge[-1].date or positions.keys() != holdings.keys():
        return None, None, None
    totals = {"cash": month.closing.cash_sek + month.closing.receivable_sek - month.closing.payable_sek}
    values = []
    for instrument, quantity in positions.items():
        price = mark.prices.get(instrument)
        if price is None or price.currency != "SEK":
            return None, None, None
        bucket = holdings[instrument]
        value = _rounded(quantity * price.price)
        totals[bucket] = totals.get(bucket, Decimal(0)) + value
        if quantity:
            values.append(PositionValue(instrument, bucket, quantity, price.price, value,
                                        _rounded(value / month.closing_nav_sek * 100)))
    if sum(totals.values()) != month.closing_nav_sek:
        return None, None, None
    allocation = tuple(Allocation(bucket, value, _rounded(value / month.closing_nav_sek * 100))
                       for bucket, value in sorted(totals.items()))
    return mark.price_date or mark.at.date(), allocation, tuple(sorted(values, key=lambda row: (-row.value_sek, row.instrument)))


def _analyze(month: _Month) -> PeriodAnalysis:
    with localcontext(prec=42):
        price_date, allocation, positions = _allocation(month)
        return PeriodAnalysis(_movements(month), _rounded(month.twr * 100) if month.twr is not None else None,
                              price_date, allocation, positions)


def from_opening(opening) -> ApprovedPeriod:
    snapshot = opening.model.snapshot
    day = snapshot.observed_at.date()
    positions = {row["instrument"]: row["quantity"] for row in opening.entries}
    month = _Month(
        period=day.replace(day=1), portfolio=opening.model.scenario, version=1, currency="SEK",
        closing_nav_sek=snapshot.nav_sek, opening_nav_sek=snapshot.nav_sek,
        closing=_Closing(cash_sek=snapshot.cash_sek, receivable_sek=0, payable_sek=0, positions=positions),
        bridge=[_Balance(date=day, nav_after_flow_sek=snapshot.nav_sek, free_cash_sek=snapshot.cash_sek)],
        trades=[], holdings={item.isin: item.bucket for item in opening.model.instruments},
        marks=[_Mark(at=snapshot.observed_at, price_date=day,
                     prices={row["instrument"]: _Price(price=row["price"], currency="SEK") for row in opening.entries})],
    )
    return ApprovedPeriod(month, opening.version, opening.decision, _analyze(month), opening=True)


def load_approved_period(path: Path, checksum: str, decision_reference: str) -> ApprovedPeriod:
    checksum = checksum.lower()
    if not re.fullmatch(r"[0-9a-f]{64}", checksum) or not decision_reference.strip() or len(decision_reference) > 160:
        raise ApprovedPeriodUnavailable
    try:
        if not path.is_file():
            raise ApprovedPeriodUnavailable
        with path.open("rb") as source:
            raw = source.read(MAX_REPORT_BYTES + 1)
        if len(raw) > MAX_REPORT_BYTES:
            raise ApprovedPeriodUnavailable
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ApprovedPeriodUnavailable
        record = data.get("month", data)
        if not isinstance(record, dict) or record.get("checksum") != checksum:
            raise ApprovedPeriodUnavailable
        month = _Month.model_validate(verify_month(record))
        close = month.bridge[-1]
        if month.period.day != 1 or close.date != month_end(month.period) or close.nav_after_flow_sek != month.closing_nav_sek:
            raise ApprovedPeriodUnavailable
        if any(trade.date > close.date or trade.opening != (trade.date < month.period) for trade in month.trades):
            raise ApprovedPeriodUnavailable
        analysis = _analyze(month)
    except (OSError, ValueError, ArithmeticError, RecursionError):
        raise ApprovedPeriodUnavailable from None
    return ApprovedPeriod(month, checksum, decision_reference.strip(), analysis)
