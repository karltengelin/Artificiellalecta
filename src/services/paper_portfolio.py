"""Portföljbok och regelstyrd rebalansering för ett fristående paper trading-prov."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Literal

from models import Portfolio, PortfolioHolding, Trade
from services.errors import InvalidInputError
from utils.bank_calendar import next_bank_day
from utils.checksums import canonical_hash

ZERO = Decimal(0)
CENT = Decimal("0.01")
UNIT = Decimal("0.0001")
FEE_RATE = Decimal("0.001")
PRICE_TOLERANCE = Decimal("0.02")
TARGETS = {
    "sek_fixed_income": Decimal("0.55"),
    "global_equity": Decimal("0.25"),
    "swedish_equity": Decimal("0.10"),
    "cash": Decimal("0.10"),
}
LIMITS = {
    "sek_fixed_income": (Decimal("0.45"), Decimal("0.70")),
    "global_equity": (Decimal("0.20"), Decimal("0.35")),
    "swedish_equity": (Decimal("0.05"), Decimal("0.15")),
    "cash": (Decimal("0.05"), Decimal("0.20")),
    "equity": (Decimal("0.25"), Decimal("0.45")),
}


@dataclass(frozen=True)
class ClosingPrice:
    instrument: str
    observed_at: datetime
    price_sek: Decimal
    source: str
    available_at: datetime | None = None
    price_kind: str | None = None

    def basis(self) -> dict[str, str]:
        basis = {
            "price": str(self.price_sek), "currency": "SEK", "source": self.source,
            "observed_at": self.observed_at.isoformat(), "fx_rate": "1",
        }
        if self.available_at is not None:
            basis["available_at"] = self.available_at.isoformat()
        if self.price_kind is not None:
            basis["price_kind"] = self.price_kind
        return basis


@dataclass(frozen=True)
class PortfolioValue:
    as_of: datetime
    settled_cash_sek: Decimal
    receivable_sek: Decimal
    payable_sek: Decimal
    reserved_cash_sek: Decimal
    free_cash_sek: Decimal
    quantities: dict[str, Decimal]
    market_values_sek: dict[str, Decimal]
    nav_sek: Decimal
    weights: dict[str, Decimal]


@dataclass(frozen=True)
class OrderIntent:
    instrument: str
    side: Literal["buy", "sell"]
    quantity: Decimal


@dataclass(frozen=True)
class OrderTerms:
    instrument: str
    side: str
    quantity: Decimal
    limit_price: Decimal
    max_cost_sek: Decimal
    max_cash_sek: Decimal | None
    min_proceeds_sek: Decimal | None
    decision_price: ClosingPrice


@dataclass(frozen=True)
class Rebalance:
    decision_at: datetime
    execution_date: date
    valid_until: datetime
    before: PortfolioValue
    orders: tuple[OrderTerms, ...]
    checksum: str


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _fee(gross: Decimal) -> Decimal:
    return _money(gross * FEE_RATE)


def _stored_time(value: datetime) -> datetime:
    # SQLite returnerar de sparade UTC-tiderna utan tidszon.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def _prices(
    holdings: list[PortfolioHolding], prices: Mapping[str, ClosingPrice], at: datetime,
    price_date: date, known_at: datetime,
) -> dict[str, ClosingPrice]:
    selected = {}
    for holding in holdings:
        key = holding.instrument_key
        price = prices.get(key)
        if holding.price_currency != "SEK":
            raise InvalidInputError(f"Scenariot kräver ett SEK-pris för {key}.")
        if (
            price is None or price.instrument != key or not price.source.strip()
            or price.observed_at.date() != price_date or price.observed_at > at
            or not price.observed_at <= (price.available_at or price.observed_at) <= known_at
            or not price.price_sek.is_finite() or price.price_sek < CENT
        ):
            raise InvalidInputError(f"Giltig stängningskurs saknas för {key} den {price_date}.")
        selected[key] = price
    return selected


def _weights(
    holdings: list[PortfolioHolding], values: Mapping[str, Decimal], cash: Decimal, nav: Decimal
) -> dict[str, Decimal]:
    if nav <= 0:
        raise InvalidInputError("Portföljens nettotillgångsvärde måste vara positivt.")
    totals = dict.fromkeys(TARGETS, ZERO)
    totals["cash"] = cash
    for holding in holdings:
        totals[holding.allocation_bucket] += values[holding.instrument_key]
    return {bucket: amount / nav for bucket, amount in totals.items()}


def value_portfolio(
    portfolio: Portfolio, prices: Mapping[str, ClosingPrice], at: datetime, *,
    price_date: date | None = None, known_at: datetime | None = None,
) -> PortfolioValue:
    """Andelar följer affärsdag. Pengar följer likviddag."""
    known_at = known_at or at
    quotes = _prices(portfolio.holdings, prices, at, price_date or at.date(), known_at)
    cash = portfolio.opening_cash_sek
    receivable = payable = reserved = ZERO
    quantities = dict.fromkeys(quotes, ZERO)
    for holding in portfolio.holdings:
        for trade in holding.trades:
            if trade.approved_at is None or _stored_time(trade.approved_at) > at:
                continue
            if trade.rejected_at is not None and _stored_time(trade.rejected_at) <= at:
                continue
            recorded_at = (trade.execution_basis or {}).get("recorded_at")
            pending_price = recorded_at is not None and datetime.fromisoformat(recorded_at) > known_at
            if trade.executed_at is None or _stored_time(trade.executed_at) > at or pending_price:
                if trade.side == "buy" and (_stored_time(trade.valid_until) >= at or pending_price):
                    reserved += trade.max_cash_sek
                continue
            buy = trade.side == "buy"
            quantities[holding.instrument_key] += trade.quantity if buy else -trade.quantity
            amount = (-trade.gross_sek if buy else trade.gross_sek) - trade.cost_sek
            if portfolio.settlement_model == "instant_simulated":
                cash += amount
                continue
            settlement = date.fromisoformat(trade.execution_basis["settlement_date"])
            if settlement <= at.date():
                cash += amount
            elif buy:
                payable -= amount
            else:
                receivable += amount
    values = {key: _money(qty * quotes[key].price_sek) for key, qty in quantities.items()}
    net_cash = cash + receivable - payable
    nav = sum(values.values(), net_cash)
    return PortfolioValue(
        at, cash, receivable, payable, reserved, cash - payable - reserved,
        quantities, values, nav, _weights(portfolio.holdings, values, net_cash, nav),
    )


def propose_rebalance(
    portfolio: Portfolio, prices: Mapping[str, ClosingPrice], at: datetime, *,
    price_date: date | None = None,
) -> Rebalance:
    """Ett instrument per målgrupp i det första scenariot."""
    holdings = sorted(portfolio.holdings, key=lambda row: row.instrument_key)
    if sorted(h.allocation_bucket for h in holdings) != sorted(TARGETS.keys() - {"cash"}):
        raise InvalidInputError("Rebalanseringen kräver ett instrument per tillgångsgrupp.")
    before = value_portfolio(portfolio, prices, at, price_date=price_date)
    orders = []
    if any(abs(before.weights[bucket] - target) >= Decimal("0.05") for bucket, target in TARGETS.items()):
        for holding in holdings:
            quote = prices[holding.instrument_key]
            current_value = before.market_values_sek[holding.instrument_key]
            target_value = before.nav_sek * TARGETS[holding.allocation_bucket]
            delta = (target_value - current_value) / quote.price_sek
            quantity = abs(delta).quantize(UNIT, rounding=ROUND_DOWN)
            if not quantity:
                continue
            orders.append(_terms(OrderIntent(holding.instrument_key, "buy" if delta > 0 else "sell", quantity), quote))
    return _proposal(portfolio, before, tuple(orders), at)


def propose_orders(
    portfolio: Portfolio, prices: Mapping[str, ClosingPrice], at: datetime, intents: tuple[OrderIntent, ...], *,
    price_date: date | None = None,
) -> Rebalance:
    before = value_portfolio(portfolio, prices, at, price_date=price_date)
    instruments = {holding.instrument_key for holding in portfolio.holdings}
    if not intents or len({order.instrument for order in intents}) != len(intents):
        raise InvalidInputError("Ange en order per valt instrument.")
    orders = []
    for intent in sorted(intents, key=lambda order: order.instrument):
        if (
            intent.instrument not in instruments or intent.side not in {"buy", "sell"}
            or not intent.quantity.is_finite() or not 0 < intent.quantity <= Decimal("1000000")
            or intent.quantity.quantize(UNIT) != intent.quantity
        ):
            raise InvalidInputError("Ordern kräver ett portföljinstrument och en giltig andelskvantitet.")
        orders.append(_terms(intent, prices[intent.instrument]))
    return _proposal(portfolio, before, tuple(orders), at)


def _terms(intent: OrderIntent, quote: ClosingPrice) -> OrderTerms:
    buy = intent.side == "buy"
    limit = _money(quote.price_sek * (1 + PRICE_TOLERANCE if buy else 1 - PRICE_TOLERANCE))
    gross = _money(intent.quantity * limit)
    cost = _fee(gross)
    return OrderTerms(
        intent.instrument, intent.side, intent.quantity, limit,
        cost if buy else _fee(_money(intent.quantity * quote.price_sek * (1 + PRICE_TOLERANCE))),
        gross + cost if buy else None, None if buy else gross - cost, quote,
    )


def _proposal(portfolio: Portfolio, before: PortfolioValue, order_group: tuple[OrderTerms, ...], at: datetime) -> Rebalance:
    holdings = sorted(portfolio.holdings, key=lambda row: row.instrument_key)
    execution_date = next_bank_day(at.date() + timedelta(days=1))
    valid_until = datetime.combine(execution_date, time(23, 59), tzinfo=at.tzinfo)
    checksum = canonical_hash({
        "scenario": portfolio.scenario_code,
        "guideline": portfolio.guideline_hash,
        "instrument_bases": {h.instrument_key: h.instrument_basis_hash for h in holdings},
        "settlement_model": portfolio.settlement_model,
        "settlement_days": portfolio.scenario_basis.get("settlement_days"),
        "fee_rate": FEE_RATE,
        "targets": TARGETS,
        "limits": LIMITS,
        "before": asdict(before),
        "orders": [_order_basis(order) for order in order_group],
        "valid_until": valid_until,
        **_market_data_basis(portfolio),
    })
    return Rebalance(at, execution_date, valid_until, before, order_group, checksum)


def _order_basis(order: OrderTerms) -> dict:
    basis = asdict(order)
    basis["decision_price"] = {
        key: value for key, value in basis["decision_price"].items() if value is not None
    }
    return basis


def _market_data_basis(portfolio: Portfolio) -> dict[str, str]:
    checksum = portfolio.scenario_basis.get("market_data_sha256")
    return {"market_data_sha256": checksum} if checksum is not None else {}


def allocation_violations(weights: Mapping[str, Decimal]) -> dict[str, Decimal]:
    checked = dict(weights) | {"equity": weights["global_equity"] + weights["swedish_equity"]}
    return {bucket: max(minimum - checked[bucket], checked[bucket] - maximum, ZERO)
            for bucket, (minimum, maximum) in LIMITS.items()}


def _check_limits(weights: dict[str, Decimal], previous: dict[str, Decimal] | None = None) -> None:
    violations = allocation_violations(weights)
    if previous is not None:
        before = allocation_violations(previous)
        if all(violations[key] <= before[key] for key in violations) and violations != before:
            return
    for bucket, excess in violations.items():
        if excess:
            raise InvalidInputError(f"Affären bryter mot allokeringslimiten för {bucket}.")


def settlement_date(portfolio: Portfolio, execution_date: date) -> date:
    if portfolio.settlement_model == "instant_simulated":
        return execution_date
    lag = portfolio.scenario_basis.get("settlement_days")
    if type(lag) is not int or not 1 <= lag <= 30:
        raise InvalidInputError("Scenariot behöver en likvidfördröjning på 1–30 bankdagar.")
    for _ in range(lag):
        execution_date = next_bank_day(execution_date + timedelta(days=1))
    return execution_date


def execute_rebalance(
    portfolio: Portfolio,
    decision_prices: Mapping[str, ClosingPrice],
    execution_prices: Mapping[str, ClosingPrice],
    *,
    decision_at: datetime,
    approved_at: datetime,
    execution_at: datetime,
    approved_checksum: str,
    operator: str,
    decision_price_date: date | None = None,
    execution_priced_at: datetime | None = None,
    intents: tuple[OrderIntent, ...] | None = None,
    allow_reducing_breach: bool = False,
) -> tuple[Trade, ...]:
    """Boka gruppen först efter att alla villkor, kassakrav och limiter prövats."""
    holdings = {h.instrument_key: h for h in sorted(portfolio.holdings, key=lambda row: row.instrument_key)}
    existing = tuple(
        trade for holding in holdings.values() for trade in holding.trades
        if trade.order_group_reference == approved_checksum and trade.executed_at is not None
    )
    recorded_at = execution_priced_at.isoformat() if execution_priced_at is not None else None
    if existing:
        if any(
            trade.approved_by != operator or _stored_time(trade.approved_at) != approved_at
            or _stored_time(trade.executed_at) != execution_at
            or trade.execution_basis.get("recorded_at") != recorded_at
            for trade in existing
        ):
            raise InvalidInputError("Ordergruppen har redan bokats med ett annat beslutsunderlag.")
        return existing
    proposal = (
        propose_rebalance(portfolio, decision_prices, decision_at, price_date=decision_price_date)
        if intents is None else propose_orders(portfolio, decision_prices, decision_at, intents, price_date=decision_price_date)
    )
    if proposal.checksum != approved_checksum or not operator.strip():
        raise InvalidInputError("Godkännandet måste avse det exakta förslaget och ha en operatör.")
    if not (
        decision_at <= approved_at < execution_at <= proposal.valid_until
        and execution_at.date() == proposal.execution_date
    ):
        raise InvalidInputError("Godkännandet och avslutet ligger utanför förslagets tidsvillkor.")
    if not proposal.orders:
        return ()

    settlement = settlement_date(portfolio, execution_at.date())
    if execution_priced_at is not None and (
        execution_priced_at < execution_at or execution_priced_at.date() > settlement
    ):
        raise InvalidInputError("Avslutets pris måste vara känt senast på likviddagen.")
    before = value_portfolio(portfolio, execution_prices, execution_at, known_at=execution_priced_at)
    max_cash = sum((order.max_cash_sek or ZERO for order in proposal.orders), ZERO)
    if max_cash > before.free_cash_sek:
        raise InvalidInputError("Fri kassa täcker inte köpen. Oavvecklad försäljning får inte användas.")
    values = before.market_values_sek.copy()
    net_cash = before.settled_cash_sek + before.receivable_sek - before.payable_sek
    data_basis = _market_data_basis(portfolio)
    trades = []
    for order in proposal.orders:
        quote = execution_prices[order.instrument]
        if quote.observed_at <= approved_at:
            raise InvalidInputError("Avslutskursen måste vara observerad efter godkännandet.")
        price = quote.price_sek
        gross = _money(order.quantity * price)
        cost = _fee(gross)
        buy = order.side == "buy"
        if gross <= 0 or cost > order.max_cost_sek:
            raise InvalidInputError(f"Avslutsbelopp eller kostnad utanför villkor för {order.instrument}.")
        if buy:
            if price > order.limit_price or gross + cost > order.max_cash_sek:
                raise InvalidInputError(f"Köp över godkänd pris- eller kassagräns för {order.instrument}.")
            quantity_after = before.quantities[order.instrument] + order.quantity
            net_cash -= gross + cost
        else:
            if (
                price < order.limit_price or gross - cost < order.min_proceeds_sek
                or order.quantity > before.quantities[order.instrument]
            ):
                raise InvalidInputError(f"Försäljning utanför pris- eller innehavsvillkor för {order.instrument}.")
            quantity_after = before.quantities[order.instrument] - order.quantity
            net_cash += gross - cost
        values[order.instrument] = _money(quantity_after * price)
        trade_hash = canonical_hash({"group": proposal.checksum, "order": _order_basis(order)})
        trades.append((holdings[order.instrument], Trade(
            side=order.side, status="executed", quantity=order.quantity,
            limit_price=order.limit_price, max_cost_sek=order.max_cost_sek,
            max_cash_sek=order.max_cash_sek, min_proceeds_sek=order.min_proceeds_sek,
            proposed_at=decision_at, valid_until=proposal.valid_until,
            proposed_by="paper_rebalance", proposer_type="human",
            reason="Regelstyrd rebalansering i det fristående portföljprovet.",
            order_group_reference=proposal.checksum, proposal_hash=trade_hash,
            proposal_price_basis=order.decision_price.basis(),
            proposal_basis={"guideline_hash": portfolio.guideline_hash, **data_basis},
            approved_at=approved_at, approved_by=operator, approval_role="operator",
            approved_proposal_hash=trade_hash, approval_basis={
                "group_hash": proposal.checksum, "guideline_hash": portfolio.guideline_hash, **data_basis,
            },
            executed_at=execution_at, execution_price=price, execution_fx_rate=Decimal(1),
            gross_sek=gross, cost_sek=cost, execution_price_basis=quote.basis(),
            execution_basis={
                "settlement_date": settlement.isoformat(), "scenario": portfolio.scenario_code,
                **({"recorded_at": recorded_at} if recorded_at is not None else {}), **data_basis,
            },
        )))
    nav = sum(values.values(), net_cash)
    _check_limits(_weights(portfolio.holdings, values, net_cash, nav),
                  before.weights if allow_reducing_breach else None)
    if before.free_cash_sek - max_cash < LIMITS["cash"][0] * nav:
        raise InvalidInputError("Fri kassa efter köpreservationerna understiger kassagolvet.")
    for holding, trade in trades:
        holding.trades.append(trade)
    return tuple(trade for _, trade in trades)
