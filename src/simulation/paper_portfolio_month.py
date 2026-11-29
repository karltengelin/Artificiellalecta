"""Låst syntetisk kontrollmånad för kapitalteamets första handelsprov."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from models import Base, Portfolio, PortfolioHolding, Trade
from services.paper_portfolio import (
    TARGETS,
    ClosingPrice,
    execute_rebalance,
    propose_rebalance,
    value_portfolio,
)
from utils.bank_calendar import is_bank_day
from utils.checksums import canonical_hash

FIRST_DAY = date(2026, 10, 1)
LAST_DAY = date(2026, 10, 30)
DECISION_DAY = date(2026, 10, 26)
SOURCE = "syntetiska-dagskurser-v1"
INSTRUMENTS = {
    "TEST-RANTA": ("sek_fixed_income", 550),
    "TEST-GLOBAL": ("global_equity", 250),
    "TEST-SVERIGE": ("swedish_equity", 100),
}
OPENING_CASH = Decimal("100000.00")
OPENING_PRICE = Decimal("100.00")
CLOCK_CLOSE = time(16, 30)


def _at(day: date, clock: time = CLOCK_CLOSE) -> datetime:
    return datetime.combine(day, clock, tzinfo=UTC)


def demo_prices(day: date) -> dict[str, ClosingPrice]:
    amounts = dict.fromkeys(INSTRUMENTS, OPENING_PRICE)
    if DECISION_DAY <= day:
        amounts.update({"TEST-RANTA": Decimal("88.00"), "TEST-GLOBAL": Decimal("114.50")})
    if day == LAST_DAY:
        amounts["TEST-SVERIGE"] = Decimal("101.00")
    return {key: ClosingPrice(key, _at(day), price, SOURCE) for key, price in amounts.items()}


def opening_portfolio() -> Portfolio:
    """Öppningsaffärerna är deklarerade fakta i provet och har syntetiska kvittenser."""
    start = _at(FIRST_DAY, time(9))
    executed = _at(FIRST_DAY)
    settle = date(2026, 10, 5)
    guideline = {
        "reference": "demo-SD-KAP-001", "version": "0.1",
        "purpose": "synthetic_control", "targets": TARGETS,
    }
    portfolio = Portfolio(
        scenario_code="synthetic-paper-month-2026-10-v1",
        name="Syntetisk portföljmånad oktober 2026",
        scenario_description="Fristående portföljtest, inte åtagandetäckning",
        mode="paper", scenario_type="standalone", base_currency="SEK",
        settlement_model="bank_days_simulated", starts_at=start, opening_cash_sek=OPENING_CASH,
        funding_basis={"source": "synthetic_fixture", "amount_sek": str(OPENING_CASH)},
        guideline_reference=guideline["reference"], guideline_version=guideline["version"],
        guideline_hash=canonical_hash(guideline),
        scenario_basis={"settlement_days": 2, "price_source": SOURCE},
    )
    for key, (bucket, units) in INSTRUMENTS.items():
        instrument_basis = {"synthetic": True, "key": key, "bucket": bucket}
        holding = PortfolioHolding(
            instrument_key=key, name=key, allocation_bucket=bucket, price_currency="SEK",
            instrument_basis_reference=SOURCE, instrument_basis_hash=canonical_hash(instrument_basis),
            instrument_basis=instrument_basis,
        )
        trade_hash = canonical_hash({"opening": portfolio.scenario_code, "instrument": key, "units": units})
        price_basis = {
            "source": SOURCE, "price": str(OPENING_PRICE), "currency": "SEK",
            "fx_rate": "1", "observed_at": executed.isoformat(),
        }
        gross = OPENING_PRICE * units
        holding.trades.append(Trade(
            side="buy", status="executed", quantity=Decimal(units), limit_price=OPENING_PRICE,
            max_cost_sek=Decimal(0), max_cash_sek=gross, proposed_at=start,
            valid_until=executed, proposed_by="synthetic_fixture", proposer_type="human",
            reason="Deklarerad öppningsallokering i det syntetiska provet.", proposal_hash=trade_hash,
            proposal_price_basis={"source": "synthetic_fixture", "price": str(OPENING_PRICE)},
            proposal_basis={"synthetic": True}, approved_at=start, approved_by="synthetic_fixture",
            approval_role="simulated_operator", approved_proposal_hash=trade_hash,
            approval_basis={"synthetic": True}, executed_at=executed,
            execution_price=OPENING_PRICE, execution_fx_rate=Decimal(1), gross_sek=gross,
            cost_sek=Decimal(0), execution_price_basis=price_basis,
            execution_basis={"settlement_date": settle.isoformat(), "synthetic": True},
        ))
        portfolio.holdings.append(holding)
    return portfolio


def run_paper_month(approval: str | None = None, operator: str | None = None) -> dict[str, Any]:
    days = [FIRST_DAY + timedelta(days=offset) for offset in range((LAST_DAY - FIRST_DAY).days + 1)]
    return replay_paper_month(
        opening_portfolio(), demo_prices, [day for day in days if is_bank_day(day)],
        _at(DECISION_DAY, time(17)), approval, operator,
    )


def replay_paper_month(
    portfolio: Portfolio,
    prices_for: Callable[[date], dict[str, ClosingPrice]],
    valuation_days: Sequence[date],
    decision_at: datetime,
    approval: str | None,
    operator: str | None,
    *,
    decision_price_date: date | None = None,
    approval_clock: time = time(12),
) -> dict[str, Any]:
    """Kör i ny SQLite-minnesdatabas. Samma underlag ger samma rapport."""
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine, tables=[Portfolio.__table__, PortfolioHolding.__table__, Trade.__table__])
        with Session(engine) as session, session.begin():
            session.add(portfolio)
            session.flush()
            decision_prices = prices_for(decision_price_date or decision_at.date())
            proposal = propose_rebalance(portfolio, decision_prices, decision_at, price_date=decision_price_date)
            result = {
                "scenario": portfolio.scenario_code,
                "price_source": portfolio.scenario_basis["price_source"],
                "opening_cash_sek": portfolio.opening_cash_sek,
                "proposal": asdict(proposal),
                "decision_prices": {key: quote.basis() for key, quote in decision_prices.items()},
                "status": "waiting_approval",
            }
            if approval is None:
                return result
            execution_prices = prices_for(proposal.execution_date)
            execution_at = max(quote.observed_at for quote in execution_prices.values())
            priced_at = _known_at(execution_prices)
            execute_rebalance(
                portfolio, decision_prices, execution_prices,
                decision_at=decision_at,
                approved_at=_at(proposal.execution_date, approval_clock),
                execution_at=execution_at,
                approved_checksum=approval, operator=operator or "",
                decision_price_date=decision_price_date,
                execution_priced_at=priced_at if priced_at > execution_at else None,
            )
            session.flush()
            # Läs om från databasen så att rapporten använder sparade datum och kvittenser.
            session.expire_all()
            daily = []
            for day in valuation_days:
                quotes = prices_for(day)
                valued_at = max(quote.observed_at for quote in quotes.values())
                known_at = _known_at(quotes)
                daily.append(asdict(value_portfolio(portfolio, quotes, valued_at, known_at=known_at)) | {
                    "prices_known_at": known_at,
                })
            receipts = []
            for trade in session.scalars(
                select(Trade).join(Trade.holding)
                .where(Trade.order_group_reference == proposal.checksum)
                .order_by(PortfolioHolding.instrument_key)
            ):
                receipts.append({
                    "instrument": trade.holding.instrument_key, "side": trade.side,
                    "quantity": trade.quantity, "trade_date": trade.executed_at.date(),
                    "settlement_date": trade.execution_basis["settlement_date"],
                    "approval_actor": trade.approved_by, "approval_hash": trade.approved_proposal_hash,
                    "approved_at": trade.approved_at.replace(tzinfo=UTC),
                    "approval_basis": trade.approval_basis,
                    "decision_price": trade.proposal_price_basis,
                    "execution_price": trade.execution_price_basis,
                    "recorded_at": trade.execution_basis.get("recorded_at"),
                    "gross_sek": trade.gross_sek, "cost_sek": trade.cost_sek,
                })
            last_nav = daily[-1]["nav_sek"]
            opening_prices = prices_for(portfolio.starts_at.date())
            closing_prices = prices_for(valuation_days[-1])
            reference_factor = TARGETS["cash"] + sum(
                TARGETS[h.allocation_bucket] * closing_prices[h.instrument_key].price_sek
                / opening_prices[h.instrument_key].price_sek for h in portfolio.holdings
            )
            result.update({
                "status": "completed",
                "closing_nav_sek": last_nav,
                "net_month_return": last_nav / portfolio.opening_cash_sek - 1,
                "reference_month_return": reference_factor - 1,
                "trade_receipts": receipts,
                "daily": daily,
            })
            return result
    finally:
        engine.dispose()


def _known_at(quotes: dict[str, ClosingPrice]) -> datetime:
    return max(quote.available_at or quote.observed_at for quote in quotes.values())
