"""Läs en månadsrapport vars kontrollsumma har godkänts av operatören."""

import json
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from capital.month import verify_month
from services.valuation_extract import month_end

MAX_REPORT_BYTES = 8 * 1024 * 1024
NonNegative = Annotated[Decimal, Field(ge=0)]


class ApprovedPeriodUnavailable(ValueError):
    pass


class _Closing(BaseModel):
    cash_sek: NonNegative
    receivable_sek: NonNegative
    payable_sek: NonNegative


class _Balance(BaseModel):
    date: date
    nav_after_flow_sek: NonNegative
    free_cash_sek: NonNegative


class _Price(BaseModel):
    price: Decimal = Field(gt=0)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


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


@dataclass(frozen=True)
class ApprovedPeriod:
    month: _Month
    checksum: str
    decision_reference: str

    @property
    def cutoff(self) -> _Balance:
        return self.month.bridge[-1]

    @property
    def trades(self) -> list[_Trade]:
        return [trade for trade in self.month.trades if not trade.opening]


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
    except (OSError, ValueError, RecursionError):
        raise ApprovedPeriodUnavailable from None
    return ApprovedPeriod(month, checksum, decision_reference.strip())
