"""Budgetuppföljning över normaliserade observationer. Ingen körspärr införs här."""

from collections.abc import Iterable, Mapping
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from ai.costs import D10_START, CostRecord, d10_summary, unique_costs

D10_LIMIT_USD = Decimal(50)


def _limit(value: Decimal) -> Decimal:
    if not value.is_finite() or value < 0:
        raise ValueError("Budget ska vara ändlig och icke-negativ")
    return value


def month_bounds(at: datetime, timezone: str) -> tuple[datetime, datetime]:
    if at.tzinfo is None:
        raise ValueError("Tidszon krävs")
    local = at.astimezone(ZoneInfo(timezone))
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
    return start, end


def company_d10(records: Iterable[CostRecord], *, until: datetime,
                reservations: Decimal | None = None) -> dict:
    result = d10_summary(records, until=until, open_reservations_usd=reservations)
    direct = result["direct_usd"]
    return {**result, "limit_usd": D10_LIMIT_USD, "start": D10_START, "until": until,
            "remaining_upper_bound_usd": D10_LIMIT_USD - direct if direct is not None else None,
            "enforced": False}


def team_period(records: Iterable[CostRecord], *, start: datetime, end: datetime,
                limits_usd: Mapping[str, Decimal],
                reservations_usd: Mapping[str, Decimal] | None = None) -> dict[str, dict]:
    """Visar endast uttryckligen angivna teamtak. Inga tak härleds från agenttak."""
    if start.tzinfo is None or end.tzinfo is None or start >= end:
        raise ValueError("Ange ett giltigt tidszonsbundet intervall")
    unique, conflicts = unique_costs(records)
    result = {}
    for team, limit in limits_usd.items():
        selected = [r for r in unique if r.team == team and start <= r.timestamp < end]
        direct = [r.amount for r in selected if r.basis == "direct_billed" and r.currency == "USD"]
        resolved = {r.attempt_id for r in selected if r.attempt_id and r.basis in ("direct_billed", "verified_zero")}
        unknown = [r.record_id for r in selected if r.basis in ("unknown", "price_estimate", "subscription_value")
                   and (not r.attempt_id or r.attempt_id not in resolved)]
        reserved = (reservations_usd or {}).get(team)
        if reserved is not None:
            _limit(reserved)
        known = sum(direct, Decimal(0)) if direct else None
        result[team] = {"limit_usd": _limit(limit), "direct_usd": known,
                        "open_reservations_usd": reserved,
                        "remaining_upper_bound_usd": limit - known if known is not None else None,
                        "unknown": unknown, "conflicts": sorted(conflicts), "verified_remaining_usd": None,
                        "enforced": False}
    return result
