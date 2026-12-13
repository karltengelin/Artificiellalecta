"""Orderjournal för den aktiva modellportföljen i svc_test."""

from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, date, datetime, time
from decimal import Decimal
from functools import lru_cache
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from capital.model_portfolio import ACTIVE_SCENARIO, read_opening
from capital.order_risk import (
    CASH_FLOOR, CASH_NEED, MAX_FUND, MAX_FX, MAX_GROUP, MAX_ISSUER, MAX_STRESS, WARN_STRESS,
    Exposure, FundRisk, RISK_INPUT, check_transition, known_at, risk_report,
)
from models import Portfolio, PortfolioHolding, Trade
from services.errors import AccessDeniedError, BlockedError, ConflictError, InvalidInputError, NotFoundError
from services.paper_portfolio import (
    FEE_RATE, LIMITS, PRICE_TOLERANCE, ClosingPrice, OrderIntent, execute_rebalance, propose_orders, value_portfolio,
)
from utils.bank_calendar import is_bank_day
from utils.checksums import canonical_hash

SCHEMA = "certa_aktiv_v1"
DATABASE = "svc_test"
FUND_IDS = ("SE0000739187", "SE0000862278", "SE0000739195")
STOCK_IDS = ("SE0017486897", "SE0000115446", "SE0000148884", "SE0000872095")
START = date(2026, 12, 11)
END = date(2027, 1, 29)
MIN_CASH = Decimal("100000")
MAX_STOCK = Decimal(".03")
MAX_STOCKS = Decimal(".125")
QUOTE_SOURCE = "certa-aktiv-syntetisk-kurs-v1"
POLICY = "SD-KAP-SIM-001 v0.1"
APPROVE_ORDER = "approve_capital_order"
REVIEW_ROLES = frozenset({"operator", "kapitalforvaltare"})
STATUS = {"proposed": "Väntar på beslut", "approved": "Godkänd", "rejected": "Avslagen", "executed": "Bokad"}
EXPOSURES = {
    FUND_IDS[0]: RISK_INPUT["TEST-RANTA"],
    FUND_IDS[1]: RISK_INPUT["TEST-GLOBAL"],
    FUND_IDS[2]: FundRisk(
        tuple(Exposure(issuer, issuer, Decimal(".10"))
              for issuer in (*STOCK_IDS, *(f"syntetisk-svensk-{index}" for index in range(6)))),
        Decimal(0), True,
    ),
    **{isin: FundRisk((Exposure(isin, isin, Decimal(1)),), Decimal(0), True) for isin in STOCK_IDS},
}
POLICY_HASH = canonical_hash({
    "name": POLICY, "floor": MIN_CASH, "stock": MAX_STOCK, "stocks": MAX_STOCKS,
    "profiles": {key: asdict(profile) for key, profile in EXPOSURES.items()},
    "price_source": QUOTE_SOURCE, "start": START, "end": END, "allocation_limits": LIMITS,
    "base_limits": (MAX_FUND, MAX_ISSUER, MAX_GROUP, MAX_FX, MAX_STRESS, WARN_STRESS, CASH_FLOOR, CASH_NEED),
    "fee": FEE_RATE, "price_tolerance": PRICE_TOLERANCE, "settlement_days": 2,
})


@lru_cache(maxsize=4)
def _engine(url):
    try:
        target = make_url(url)
        if target.get_backend_name() != "postgresql" or target.database != DATABASE:
            raise ValueError
        return create_engine(target, hide_parameters=True, connect_args={"connect_timeout": 5})
    except (ValueError, SQLAlchemyError):
        raise BlockedError("Orderpiloten kräver en verifierad anslutning till svc_test.") from None


@contextmanager
def pilot_session(url, *, write=False):
    """Fast testmål och fast schema. Skrivtransaktionen öppnas endast på begäran."""
    try:
        with _engine(url).begin() as connection:
            if not write:
                connection.execute(text("SET TRANSACTION READ ONLY"))
            if connection.scalar(text("SELECT current_database()")) != DATABASE:
                raise BlockedError("Orderpiloten får bara använda svc_test.")
            connection.exec_driver_sql(f'SET LOCAL search_path = "{SCHEMA}", pg_catalog')
            connection.execute(text("SET LOCAL TIME ZONE 'UTC'"))
            connection.execute(text("SET LOCAL lock_timeout = '4s'"))
            connection.execute(text("SET LOCAL statement_timeout = '15s'"))
            with Session(bind=connection) as session:
                yield session
                if write:
                    session.flush()
    except SQLAlchemyError:
        raise BlockedError("Orderpilotens testjournal kunde inte läsas eller sparas.") from None


def _portfolio(session, *, lock=False):
    query = select(Portfolio).where(Portfolio.scenario_code == ACTIVE_SCENARIO).options(
        selectinload(Portfolio.holdings).selectinload(PortfolioHolding.trades))
    if lock:
        query = query.with_for_update()
    portfolio = session.scalar(query)
    if portfolio is None:
        raise NotFoundError("Den aktiva modellportföljen saknas i svc_test.")
    try:
        opening = read_opening(session, ACTIVE_SCENARIO)
    except (InvalidInputError, TypeError, ValueError, ArithmeticError, KeyError):
        raise BlockedError("Den aktiva portföljens öppningsunderlag kunde inte verifieras.") from None
    if (set(opening.model.snapshot.stock_values_sek) != set(STOCK_IDS)
            or set(opening.model.snapshot.fund_values_sek) != set(FUND_IDS)
            or portfolio.mode != "paper" or portfolio.scenario_type != "standalone"
            or portfolio.settlement_model != "bank_days_simulated" or portfolio.guideline_hash != POLICY_HASH
            or portfolio.guideline_reference != "SD-KAP-SIM-001"
            or portfolio.scenario_basis.get("settlement_days") != 2):
        raise BlockedError("Modellportföljens journal och pilotmandat stämmer inte överens.")
    return portfolio, opening


def _trades(portfolio):
    return [trade for holding in portfolio.holdings for trade in holding.trades
            if (trade.proposal_basis or {}).get("policy") == POLICY_HASH]


def _utc(moment):
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


def _clock(trades):
    return max((_utc(trade.executed_at or trade.proposed_at).date() for trade in trades), default=START)


def _simulation(portfolio):
    # Provet använder bokade affärer. En ännu obokad order räknas vid kontrollen som separat reservation.
    return SimpleNamespace(
        scenario_code=portfolio.scenario_code, guideline_hash=portfolio.guideline_hash,
        settlement_model=portfolio.settlement_model, scenario_basis=portfolio.scenario_basis,
        opening_cash_sek=portfolio.opening_cash_sek,
        holdings=[SimpleNamespace(
            instrument_key=holding.instrument_key, allocation_bucket=holding.allocation_bucket,
            instrument_basis_hash=holding.instrument_basis_hash, price_currency=holding.price_currency,
            trades=[trade for trade in holding.trades if trade.status == "executed"],
        ) for holding in portfolio.holdings],
    )


def _quotes(opening, moment):
    return {item.isin: ClosingPrice(item.isin, moment, item.price_sek, QUOTE_SOURCE,
                                    price_kind="unadjusted_close" if item.isin in STOCK_IDS else "unadjusted_nav")
            for item in opening.model.instruments}


def _risk(value):
    report = risk_report(value, SimpleNamespace(risk_input=EXPOSURES), funds=FUND_IDS, fixed_income=FUND_IDS[0])
    weights = [value.market_values_sek[key] / value.nav_sek for key in STOCK_IDS]
    report["stock_max"] = max(weights)
    report["stocks_total"] = sum(weights)
    for check, amount in {
        "enskild direktaktie": report["stock_max"] - MAX_STOCK,
        "direktaktier totalt": report["stocks_total"] - MAX_STOCKS,
        "pilotens kassagolv": (MIN_CASH - value.free_cash_sek) / value.nav_sek,
    }.items():
        if amount > 0:
            report["violations"][check] = amount
    return report


def _prepare(portfolio, opening, day, intent, operator):
    if not START <= day <= END or not is_bank_day(day):
        raise InvalidInputError("Välj en bankdag i den låsta provperioden 11 december 2026–29 januari 2027.")
    moment = known_at(day)
    copy = _simulation(portfolio)
    decision_prices = _quotes(opening, moment)
    terms = propose_orders(copy, decision_prices, moment, (intent,))
    close = datetime.combine(terms.execution_date, time(16, 30), tzinfo=UTC)
    marks = _quotes(opening, close)
    before = value_portfolio(copy, marks, close)
    order = terms.orders[0]
    if order.max_cash_sek and before.free_cash_sek - order.max_cash_sek < MIN_CASH:
        raise BlockedError("Fri kassa efter köpreservation måste täcka pilotens kassagolv.")
    (fill,) = execute_rebalance(
        copy, decision_prices, marks, decision_at=moment, approved_at=moment, execution_at=close,
        approved_checksum=terms.checksum, operator=operator, intents=(intent,),
    )
    if date.fromisoformat(fill.execution_basis["settlement_date"]) > END:
        raise BlockedError("Affärsdag och likviddag måste rymmas i provkalendern.")
    after = value_portfolio(copy, marks, close)
    old_risk, new_risk = _risk(before), _risk(after)
    check_transition(old_risk, new_risk, allow_reduction=False)
    projection = {
        "cash_before": str(before.free_cash_sek), "cash_after": str(after.free_cash_sek),
        "nav_after": str(after.nav_sek), "stocks_after": str(new_risk["stocks_total"]),
        "issuer_max": str(new_risk["issuer_max"]), "stress_loss": str(new_risk["stress_loss"]),
        "gross": str(fill.gross_sek), "cost": str(fill.cost_sek),
        "execution_day": close.date().isoformat(), "settlement_day": fill.execution_basis["settlement_date"],
    }
    return terms, fill, projection


def status(session):
    portfolio, opening = _portfolio(session)
    trades = _trades(portfolio)
    moment = known_at(_clock(trades))
    fields = ("id", "status", "side", "quantity", "limit_price", "reason", "proposed_by", "proposal_hash", "proposal_basis",
              "approved_by", "approval_role", "approval_basis", "executed_at", "execution_basis", "rejected_by", "rejection_reason")
    ordered = sorted(trades, key=lambda trade: (trade.proposed_at, trade.id), reverse=True)
    return {
        "opening": opening, "positions": value_portfolio(portfolio, _quotes(opening, moment), moment),
        "orders": tuple(SimpleNamespace(**{key: getattr(row, key) for key in fields}) for row in ordered),
        "instruments": {item.isin: item.name for item in opening.model.stocks},
        "day": moment.date(), "end_day": END,
    }


def _intent(instrument, side, quantity):
    if instrument not in STOCK_IDS or side not in {"buy", "sell"} or not 1 <= quantity <= 1_000_000:
        raise InvalidInputError("Välj en tillåten aktieserie, köp eller sälj och ett helt antal aktier.")
    return OrderIntent(instrument, side, Decimal(quantity))


def preview(session, *, instrument, side, quantity):
    """Beräkna villkoren vid aktuell simulerad beslutsdag utan att spara order."""
    portfolio, opening = _portfolio(session)
    day = _clock(_trades(portfolio))
    intent = _intent(instrument, side, quantity)
    terms, _, projection = _prepare(portfolio, opening, day, intent, "analys")
    row = terms.orders[0]
    return projection | {"instrument": instrument, "quantity": quantity, "side": side,
                         "limit_price": str(row.limit_price),
                         "cash_limit": str(row.max_cash_sek) if row.max_cash_sek is not None else None}


def propose(session, *, ident: UUID, day: date, instrument: str, side: str, quantity: int, reason: str, actor: str):
    reason = reason.strip()
    intent = _intent(instrument, side, quantity)
    if not 1 <= len(reason) <= 1500:
        raise InvalidInputError("Ange en motivering på högst 1 500 tecken.")
    portfolio, opening = _portfolio(session, lock=True)
    orders = _trades(portfolio)
    basis = {
        "id": str(ident), "day": day.isoformat(), "instrument": instrument, "side": side,
        "quantity": quantity, "reason": reason, "actor": actor, "policy": POLICY_HASH,
    }
    for trade in orders:
        if trade.id == ident:
            if any(trade.proposal_basis.get(key) != value for key, value in basis.items()):
                raise ConflictError("Orderreferensen har redan använts för ett annat förslag.")
            return trade
    if day < _clock(orders) or any(row.status in {"proposed", "approved"} for row in orders):
        raise ConflictError("Avsluta den öppna ordern och välj en affärsdag i provets kronologi.")
    terms, _, projection = _prepare(portfolio, opening, day, intent, actor)
    row = terms.orders[0]
    basis.update(group=terms.checksum, projection=projection)
    holding = next(holding for holding in portfolio.holdings if holding.instrument_key == instrument)
    trade = Trade(id=ident, holding=holding, side=side, status="proposed", quantity=row.quantity,
                  limit_price=row.limit_price, max_cost_sek=row.max_cost_sek, max_cash_sek=row.max_cash_sek,
                  min_proceeds_sek=row.min_proceeds_sek, proposed_at=terms.decision_at, valid_until=terms.valid_until,
                  proposed_by=actor, proposer_type="human", reason=reason, proposal_hash=canonical_hash(basis),
                  proposal_price_basis=row.decision_price.basis(), proposal_basis=basis)
    session.add(trade)
    return trade


def decide(session, *, ident: UUID, version: str, action: str, note: str, actor: str, actor_role="operator"):
    if actor_role not in REVIEW_ROLES or (action == "executed" and actor_role != "operator"):
        raise AccessDeniedError("Åtgärden kräver behörig mänsklig beslutsroll.",
                                operation=APPROVE_ORDER, actor_id=actor)
    note = note.strip()
    if not 1 <= len(note) <= 1500:
        raise InvalidInputError("Ange en beslutsmotivering på högst 1 500 tecken.")
    portfolio, opening = _portfolio(session, lock=True)
    trade = next((trade for trade in _trades(portfolio) if trade.id == ident), None)
    if trade is None:
        raise NotFoundError("Ordern finns inte i pilotportföljen.")
    basis = trade.proposal_basis
    if version != trade.proposal_hash or canonical_hash(basis) != version:
        raise ConflictError("Godkännandet måste avse den granskade versionen.")
    day = date.fromisoformat(basis["day"])
    moment = known_at(day)
    if action == "rejected" and trade.status in {"proposed", "approved"}:
        trade.status, trade.rejected_at, trade.rejected_by, trade.rejection_reason = "rejected", moment, actor, note
        return trade
    expected_status = {"approved": "proposed", "executed": "approved"}.get(action)
    if trade.status != expected_status:
        raise ConflictError("Ordern har redan hanterats eller har fel status för åtgärden.")
    intent = OrderIntent(basis["instrument"], basis["side"], Decimal(basis["quantity"]))
    terms, fill, projection = _prepare(portfolio, opening, day, intent, actor)
    row = terms.orders[0]
    if (terms.checksum != basis["group"] or projection != basis["projection"] or trade.holding.instrument_key != intent.instrument
            or trade.proposed_by != basis["actor"] or trade.reason != basis["reason"]
            or trade.proposal_price_basis != row.decision_price.basis()
            or (trade.side, trade.quantity, trade.limit_price, trade.max_cost_sek, trade.max_cash_sek, trade.min_proceeds_sek)
            != (row.side, row.quantity, row.limit_price, row.max_cost_sek, row.max_cash_sek, row.min_proceeds_sek)):
        raise ConflictError("Orderns verifierade underlag har ändrats. Bered ett nytt förslag.")
    recorded = datetime.now(UTC).isoformat()
    trade.status = action
    if action == "approved":
        trade.approved_at, trade.approved_by, trade.approval_role = moment, actor, actor_role
        trade.approved_proposal_hash = version
        trade.approval_basis = {"approved_version": version, "policy": POLICY_HASH, "note": note, "recorded_at": recorded}
    else:
        for field in ("executed_at", "execution_price", "execution_fx_rate", "gross_sek", "cost_sek", "execution_price_basis"):
            setattr(trade, field, getattr(fill, field))
        trade.execution_basis = fill.execution_basis | {"approval": version, "booked_by": actor,
                                                         "note": note, "recorded_in_test": recorded}
    return trade
