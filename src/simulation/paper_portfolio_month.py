"""Låst syntetisk kontrollmånad för kapitalteamets första handelsprov."""

from __future__ import annotations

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
    """Kör i ny SQLite-minnesdatabas. Samma underlag ger samma rapport."""
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine, tables=[Portfolio.__table__, PortfolioHolding.__table__, Trade.__table__])
        with Session(engine) as session, session.begin():
            portfolio = opening_portfolio()
            session.add(portfolio)
            session.flush()
            decision_at = _at(DECISION_DAY, time(17))
            proposal = propose_rebalance(portfolio, demo_prices(DECISION_DAY), decision_at)
            result = {
                "scenario": portfolio.scenario_code,
                "price_source": SOURCE,
                "opening_cash_sek": OPENING_CASH,
                "proposal": asdict(proposal),
                "status": "waiting_approval",
            }
            if approval is None:
                return result
            execute_rebalance(
                portfolio, demo_prices(DECISION_DAY), demo_prices(proposal.execution_date),
                decision_at=decision_at,
                approved_at=_at(proposal.execution_date, time(12)),
                execution_at=_at(proposal.execution_date),
                approved_checksum=approval, operator=operator or "",
            )
            session.flush()
            # Läs om från databasen så att rapporten använder sparade datum och kvittenser.
            session.expire_all()
            daily = []
            for offset in range((LAST_DAY - FIRST_DAY).days + 1):
                day = FIRST_DAY + timedelta(days=offset)
                if is_bank_day(day):
                    daily.append(asdict(value_portfolio(portfolio, demo_prices(day), _at(day))))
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
                    "execution_price": trade.execution_price_basis,
                    "gross_sek": trade.gross_sek, "cost_sek": trade.cost_sek,
                })
            last_nav = daily[-1]["nav_sek"]
            closing_prices = demo_prices(LAST_DAY)
            reference_factor = TARGETS["cash"] + sum(
                TARGETS[bucket] * closing_prices[key].price_sek / OPENING_PRICE
                for key, (bucket, _units) in INSTRUMENTS.items()
            )
            result.update({
                "status": "completed",
                "closing_nav_sek": last_nav,
                "net_month_return": last_nav / OPENING_CASH - 1,
                "reference_month_return": reference_factor - 1,
                "trade_receipts": receipts,
                "daily": daily,
            })
            return result
    finally:
        engine.dispose()
