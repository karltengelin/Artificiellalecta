"""Kapitalteamets första prov från låst pris till avvecklad ordergrupp."""

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest

from models import Trade
from services.errors import InvalidInputError
from services.paper_portfolio import (
    execute_rebalance,
    propose_rebalance,
    value_portfolio,
)
from simulation.paper_portfolio_month import (
    DECISION_DAY,
    demo_prices,
    opening_portfolio,
    run_paper_month,
)


def trade_inputs(portfolio, decision_prices=None):
    decision_at = datetime.combine(DECISION_DAY, time(17), UTC)
    decision_prices = demo_prices(DECISION_DAY) if decision_prices is None else decision_prices
    proposal = propose_rebalance(portfolio, decision_prices, decision_at)
    day = proposal.execution_date
    return {
        "decision_prices": decision_prices,
        "execution_prices": demo_prices(day),
        "decision_at": decision_at,
        "approved_at": datetime.combine(day, time(12), UTC),
        "execution_at": datetime.combine(day, time(16, 30), UTC),
        "approved_checksum": proposal.checksum,
        "operator": "kontrolloperator",
    }


def test_month_can_be_reviewed_and_replayed_from_a_new_database():
    preview = run_paper_month()
    assert preview["status"] == "waiting_approval"
    assert "trade_receipts" not in preview
    checksum = preview["proposal"]["checksum"]
    result = run_paper_month(checksum, "kontrolloperator")
    assert run_paper_month(checksum, "kontrolloperator") == result
    assert result["closing_nav_sek"] == Decimal("97112.40")
    assert result["net_month_return"] == Decimal("-0.028876")
    assert result["reference_month_return"] == Decimal("-0.02875")
    assert len(result["daily"]) == 22
    receipts = result["trade_receipts"]
    assert [receipt["side"] for receipt in receipts] == ["sell", "buy", "sell"]
    assert {r["approval_actor"] for r in receipts} == {"kontrolloperator"}
    assert {r["trade_date"] for r in receipts} == {date(2026, 10, 27)}
    assert {r["settlement_date"] for r in receipts} == {"2026-10-29"}
    rows = {row["as_of"].date(): row for row in result["daily"]}
    execution = rows[date(2026, 10, 27)]
    settled = rows[date(2026, 10, 29)]
    assert execution["receivable_sek"] == Decimal("4661.58")
    assert execution["payable_sek"] == Decimal("4968.71")
    assert execution["free_cash_sek"] == Decimal("5031.29")
    assert settled["free_cash_sek"] == Decimal("9692.87")
    assert execution["nav_sek"] == settled["nav_sek"] == Decimal("97015.37")


def test_another_checksum_cannot_approve_the_trade():
    portfolio = opening_portfolio()
    args = trade_inputs(portfolio)
    args["approved_checksum"] = "0" * 64
    with pytest.raises(InvalidInputError, match="exakta förslaget"):
        execute_rebalance(portfolio, **args)
    assert sum(len(row.trades) for row in portfolio.holdings) == 3


def test_missing_or_stale_execution_price_stops_whole_order_group():
    portfolio = opening_portfolio()
    args = trade_inputs(portfolio)
    quotes = args["execution_prices"]
    price = quotes.pop("TEST-SVERIGE")
    with pytest.raises(InvalidInputError, match="Giltig stängningskurs saknas för TEST-SVERIGE"):
        execute_rebalance(portfolio, **args)
    quotes["TEST-SVERIGE"] = replace(price, observed_at=price.observed_at - timedelta(days=1))
    with pytest.raises(InvalidInputError, match="Giltig stängningskurs saknas för TEST-SVERIGE"):
        execute_rebalance(portfolio, **args)
    assert sum(len(row.trades) for row in portfolio.holdings) == 3


def test_execution_cannot_use_an_observation_before_approval():
    portfolio = opening_portfolio()
    args = trade_inputs(portfolio)
    quotes = args["execution_prices"]
    quotes["TEST-GLOBAL"] = replace(
        quotes["TEST-GLOBAL"], observed_at=args["approved_at"] - timedelta(minutes=1)
    )
    with pytest.raises(InvalidInputError, match="observerad efter godkännandet"):
        execute_rebalance(portfolio, **args)


def test_existing_cash_reservation_blocks_buy_despite_sales_in_the_group():
    portfolio = opening_portfolio()
    args = trade_inputs(portfolio)
    portfolio.holdings[0].trades.append(Trade(
        side="buy", approved_at=args["approved_at"], valid_until=args["execution_at"],
        max_cash_sek=Decimal("5000.00"), status="approved",
    ))
    before = value_portfolio(portfolio, args["execution_prices"], args["execution_at"])
    assert before.free_cash_sek == Decimal("5000.00")
    with pytest.raises(InvalidInputError, match="Fri kassa täcker inte köpen"):
        execute_rebalance(portfolio, **args)
    assert sum(trade.executed_at is not None for row in portfolio.holdings for trade in row.trades) == 3


def test_post_trade_allocation_limit_stops_whole_group():
    portfolio = opening_portfolio()
    quotes = demo_prices(DECISION_DAY)
    # Detta pris gör den svenska korgen exakt 10 % inom handelsstorlekens precision.
    quotes["TEST-RANTA"] = replace(quotes["TEST-RANTA"], price_sek=Decimal("87.00"))
    quotes["TEST-SVERIGE"] = replace(quotes["TEST-SVERIGE"], price_sek=Decimal("96.0833333"))
    args = trade_inputs(portfolio, quotes)
    execution_prices = args["execution_prices"]
    execution_prices["TEST-SVERIGE"] = replace(execution_prices["TEST-SVERIGE"], price_sek=Decimal(200))
    with pytest.raises(InvalidInputError, match="allokeringslimiten för swedish_equity"):
        execute_rebalance(portfolio, **args)
    assert sum(len(row.trades) for row in portfolio.holdings) == 3


def test_repeat_execution_returns_same_receipts_without_double_booking():
    portfolio = opening_portfolio()
    args = trade_inputs(portfolio)
    first = execute_rebalance(portfolio, **args)
    assert execute_rebalance(portfolio, **args) == first
    assert sum(len(row.trades) for row in portfolio.holdings) == 6
    with pytest.raises(InvalidInputError, match="redan bokats"):
        execute_rebalance(portfolio, **(args | {"operator": "annan"}))
