"""Paket D steg 6, designstoppets verifieringsfall 15–18."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, time
from decimal import ROUND_DOWN, Decimal

import pytest
from sqlalchemy import select

from capital.month import Funding, Mark, MonthError, StandaloneFunding, Statement, reconcile_month, replay_month, verify_month
from capital.month_sources import Transfer, avk_proposal, opening_funding, payout_flows, premium_flows
from capital.order_risk import OrderMarket, risk_report
from models import BankEvent, InsuredPerson, PayoutPlan, PayoutReceipt, ValuationBasis
from services import capital_ledger as ledger
from services import month_close
from services.errors import InvalidInputError
from services.ledger_premiums import premium_intake
from services.paper_portfolio import ClosingPrice, OrderIntent, execute_rebalance, propose_orders, value_portfolio
from simulation.paper_portfolio_month import INSTRUMENTS, opening_portfolio
from tests.test_payout_orders import approve, create, receipts
from tests.test_pension_claims import close_month, decide, open_ledger, request
from tests.test_premium_month_export import PERSONS, chain, clock, run  # noqa: F401
from utils.checksums import canonical_hash

D = Decimal
MONTH = date(2026, 11, 1)
OPEN = date(2026, 10, 31)
END = date(2026, 11, 30)
OCTOBER = date(2026, 10, 1)
ACTOR = "prov-operatör"
PRICE = D("100.00")

pytestmark = pytest.mark.filterwarnings("ignore:Dialect sqlite:sqlalchemy.exc.SAWarning")


def trading_time(day, hour=16):
    return datetime.combine(day, time(hour), tzinfo=UTC)


def quotes(day, price=PRICE):
    return {key: ClosingPrice(key, trading_time(day), price, f"D6-SIM-KURS/{day}", price_kind="unadjusted_nav")
            for key in INSTRUMENTS}


@pytest.fixture
def november(chain, clock, monkeypatch):
    # Bygg även oktober i det isolerade provet så att november börjar med en verklig
    # pensionsskuld ur den ordinarie stängningen och ingen novembersats är antagen.
    monkeypatch.setattr(ledger, "OPENING_DATE", date(2026, 9, 30))
    with chain.factory() as session, session.begin():
        person = session.scalar(select(InsuredPerson).where(InsuredPerson.personal_id_number == PERSONS["B"]))
        person.personal_id_number = "196010031234"
        for basis in session.scalars(select(ValuationBasis).where(ValuationBasis.family.in_(("SIM-B", "SIM-R")))):
            basis.valid_from = OCTOBER
    open_ledger(chain)
    clock.today = date(2026, 9, 24)
    created = request(chain, "B", "start", {"first_right": "2026-10-01", "form": "lifelong"}, received="2026-09-20")
    decide(chain, created["request_id"])
    clock.today = date(2026, 10, 22)
    run(chain, "register_company_capital", {
        "amount_sek": "50000.00", "decided_on": "2026-10-20", "document_ref": "D6-SIM/ägarbeslut",
    })
    with chain.factory() as session, session.begin():
        plan = session.scalar(select(PayoutPlan))
        plan.m_sek = D("1000.00")
        plan.content = {**plan.content, "amount": {**plan.content["amount"], "m_sek": "1000.00"}}
    close_month(chain, clock, OCTOBER)
    pnr = "196010031234"
    run(chain, "register_tax_status", {"personal_id_number": pnr, "tax_year": 2026, "kind": "side_income",
                                      "received_date": "2026-11-02", "channel": "customer_portal"})
    run(chain, "register_payout_account", {
        "personal_id_number": pnr, "clearing_number": "8327", "account_number": "12345678",
        "bank_name": "Provbanken", "verified": True, "received_date": "2026-11-02", "channel": "customer_portal",
        "verification_method": "kontouppslag", "verification_ref": "D6-SIM/kontokontroll",
    })
    file = approve(chain, create(chain, day="2026-11-02"))
    clock.today = date(2026, 11, 5)
    receipts(chain, file, bank_date="2026-11-05")
    return chain


def market_month(amount, *, close_price=D("101.00"), trade=True):
    portfolio = opening_portfolio()
    portfolio.scenario_code = "D6-SIM-2026-11"
    portfolio.opening_cash_sek = amount
    positions = {}
    for holding in portfolio.holdings:
        [opening_trade] = holding.trades
        quantity = (opening_trade.quantity * amount / D(100000)).quantize(D("0.0001"), rounding=ROUND_DOWN)
        opening_trade.quantity = quantity
        opening_trade.gross_sek = quantity * PRICE
        positions[holding.instrument_key] = quantity
    cash = amount - sum(positions.values()) * PRICE
    opening = Statement("D6-SIM/depå-IB", cash, D(0), D(0), positions)
    fee = D(0)
    closing_positions = positions.copy()
    if trade:
        decision_at = trading_time(date(2026, 11, 2))
        execution_at = trading_time(date(2026, 11, 3))
        intent = (OrderIntent("TEST-GLOBAL", "sell", D("1.0000")),)
        decision_prices, execution_prices = quotes(decision_at.date()), quotes(execution_at.date())
        proposal = propose_orders(portfolio, decision_prices, decision_at, intent)
        [fill] = execute_rebalance(
            portfolio, decision_prices, execution_prices, decision_at=decision_at,
            approved_at=trading_time(execution_at.date(), 12), execution_at=execution_at,
            approved_checksum=proposal.checksum, operator=ACTOR, intents=intent,
        )
        assert fill.cost_sek == D("0.10")
        closing_positions["TEST-GLOBAL"] -= 1
        fee = D("0.10")
        assert date.fromisoformat(fill.execution_basis["settlement_date"]) == date(2026, 11, 5)
    cash_after_trading = cash + (D("100.00") - fee if trade else D(0))
    dates = [OPEN, date(2026, 11, 3), date(2026, 11, 5), date(2026, 11, 10), date(2026, 11, 16),
             date(2026, 11, 20), date(2026, 11, 24), END]
    marks = tuple(Mark(trading_time(day), trading_time(day), quotes(day, close_price if day == END else PRICE))
                  for day in dates)
    return portfolio, marks, opening, Statement("D6-SIM/depå-UB", cash_after_trading, D(0), D(0), closing_positions)


def test_fall_15_16_17_avstamd_november_med_befintligt_avk_beslut(november, clock, tmp_path):
    with november.factory() as session:
        batch = ledger.effective_batch(session, OPEN)
        amount = sum(t.balance for t in ledger.tracks(session, OPEN))
        funding = opening_funding(session, MONTH, Transfer(batch.checksum, "D6-SIM/IB-överföring", OPEN, amount),
                                  D("0.00"), "D6-SIM/IB-avstämningskonto")
        intake = premium_intake(session, MONTH, withhold=set())
        transfers = tuple(Transfer(str(row.payment_allocation_id), f"D6-SIM/överföring/{row.payment_allocation_id}",
                                   session.get(BankEvent, row.bank_event_id).received_date, row.premium_sek)
                          for row in intake.additions)
        premiums, premium_summary = premium_flows(session, MONTH, (*transfers, transfers[0]))
        [receipt] = session.scalars(select(PayoutReceipt)).all()
        tax_liquid = Transfer(f"{receipt.source_system}:{receipt.receipt_id}", "D6-SIM/skatt-bankkvitto",
                              date(2026, 11, 24), D("300.00"))
        pension, pension_summary = payout_flows(session, MONTH, (tax_liquid,))
        previous_avk = session.scalar(select(ValuationBasis).where(ValuationBasis.code == "AVK-SIM-2026-01")).assumptions

    assert premium_summary["eligible_sek"] == "6275.00"
    assert premium_summary["withheld_sek"] == "4708.13"
    assert premium_summary["suspense_sek"] == "175.00"
    assert premium_summary["after_month_end_sek"] == "250.00"
    assert pension_summary["withholding_sek"] == D("300.00")
    assert pension_summary["outstanding_withholding_sek"] == 0
    assert {row.kind: row.invested_sek for row in funding} == {
        "insurance": amount, "company": D(0), "inheritance_pool": D(0), "suspense": D(0), "liability": D(0),
    }
    assert {row.kind: row.available_sek for row in funding}["liability"] == D("1000.00")
    portfolio, marks, opening, close_base = market_month(amount)
    closing = replace(close_base, cash_sek=close_base.cash_sek + D("5275.00"))
    source_refs = {
        "premium": canonical_hash(premium_summary), "pension": pension_summary["receipt_snapshot"],
        "tax": tax_liquid.reference, "prices": canonical_hash([m.prices for m in marks]),
        "cutoff": "D6-SIM/2026-11-30/fryst-källbild",
    }
    inputs = dict(funding=funding, flows=(*premiums, *pension), marks=marks, opening=opening,
                  closing=closing, source_refs=source_refs)
    first = reconcile_month(portfolio, MONTH, **inputs)
    replay = reconcile_month(portfolio, MONTH, **{**inputs, "flows": (*reversed(pension), *reversed(premiums))})
    assert first == replay
    assert first == replay_month(json.loads(json.dumps(first, default=str)))
    body = verify_month(first)
    assert len(body["flows"]) == len(transfers) + 2
    assert sum(day["direct_cost_sek"] for day in body["bridge"]) == D("-0.10")
    assert body["bridge"][0]["receivable_sek"] == D("99.90")
    assert body["bridge"][1]["receivable_sek"] == 0
    assert body["closing_nav_sek"] - body["opening_nav_sek"] == D("5697.70")
    assert sum(day["rounding_sek"] for day in body["bridge"]) == D("-0.0052")
    assert body["twr"] > 0
    risk = risk_report(value_portfolio(portfolio, marks[1].prices, marks[1].at), OrderMarket())
    assert risk["duration"] > 0 and not risk["violations"]
    with pytest.raises(MonthError, match="annan version"):
        avk_proposal(first, "fel", prior_assumptions=previous_avk, prior_code="AVK-SIM-2026-01", code="AVK-SIM-2026-96")
    proposal = avk_proposal(first, first["checksum"], prior_assumptions=previous_avk, prior_code="AVK-SIM-2026-01",
                            code="AVK-SIM-2026-96")
    clock.today = date(2026, 12, 4)
    assert run(november, "propose_valuation_basis", proposal).status == "proposed"
    adopted = run(november, "adopt_valuation_basis", {
        "code": proposal["code"], "valid_from": MONTH.isoformat(), "decision_ref": "D6-SIM/testat mänskligt beslut",
    })
    assert adopted.status == "adopted"
    review = close_month(november, clock, MONTH)
    assert D(review["totals"]["opening_sek"]) == amount
    assert D(review["totals"]["premiums_sek"]) == D("6275.00")
    assert review["return_basis"]["code"] == adopted.code
    assert review["return_basis"]["checksum"] == adopted.checksum
    assert D(review["totals"]["returns_sek"]) == (amount * body["twr"]).quantize(D(".01"))
    with november.factory() as session:
        batch = ledger.effective_batch(session, END)
        month_close.verify_month(session, batch)
    report = {"month": first, "premium_sources": premium_summary, "pension_sources": pension_summary,
              "duration": risk["duration"], "avk_proposal": proposal, "adopted_code": adopted.code,
              "pension_month_close": review["totals"], "pension_month_close_hash": review["review_checksum"]}
    (tmp_path / "paket-d-steg-6.json").write_text(json.dumps(report, default=str, ensure_ascii=False, indent=2),
                                                encoding="utf-8")


def test_fall_18_noll_saknad_kalla_differens_och_rattelse():
    amount = D("100000.00")
    portfolio, marks, opening, closing = market_month(amount, close_price=PRICE, trade=False)
    funding = (Funding("insurance", "IB", amount, amount, "IB-överföring"), Funding("company", "C", D(5)),
               Funding("inheritance_pool", "A", D(6)), Funding("liability", "Skuld", D(7)),
               Funding("suspense", "Avstämningskonto", D(8)))
    refs = {key: "syntetisk fullständig källbild" for key in ("premium", "pension", "tax", "prices", "cutoff")}
    inputs = dict(funding=funding, flows=(), marks=marks, opening=opening, closing=closing, source_refs=refs)
    first = reconcile_month(portfolio, MONTH, **inputs)
    assert first["body"]["twr"] == 0
    with pytest.raises(MonthError, match="källtäckning"):
        reconcile_month(portfolio, MONTH, **{**inputs, "source_refs": {**refs, "prices": ""}})
    with pytest.raises(InvalidInputError, match="stängningskurs saknas"):
        reconcile_month(portfolio, MONTH, **{**inputs, "marks": (*marks[:-1], replace(marks[-1], prices={}))})
    with pytest.raises(MonthError, match="Oförklarad differens"):
        reconcile_month(portfolio, MONTH, **{**inputs, "closing": replace(closing, cash_sek=closing.cash_sek + D(".01"))})
    changed = (*marks[:-1], replace(marks[-1], prices=quotes(END, D("101.00"))))
    corrected = {**inputs, "marks": changed, "source_refs": {**refs, "prices": "rättad källversion"}}
    second = reconcile_month(portfolio, MONTH, **corrected, previous=first, correction="Rättad stängningskurs")
    assert second == reconcile_month(portfolio, MONTH, **corrected, previous=first, correction="Rättad stängningskurs")
    assert second["body"]["version"] == 2 and second["body"]["replaces"] == first["checksum"]
    assert second["body"]["twr"] == D(".009")
    assert verify_month(first)["twr"] == 0
    serialized = json.loads(json.dumps(second, default=str))
    assert verify_month(serialized)["replaces"] == first["checksum"]
    assert replay_month(serialized, previous=first) == second
    serialized["body"]["twr"] = "0"
    with pytest.raises(MonthError, match="kontrollsumma"):
        verify_month(serialized)


def test_fristående_testfinansiering_låses_spelas_upp_och_kan_inte_bli_avk():
    amount = D("100000.00")
    portfolio, marks, opening, closing = market_month(amount, trade=False)
    receipt = {"source": "synthetic_fixture", "scenario": portfolio.scenario_code, "currency": "SEK",
               "amount_sek": str(amount), "simulated_date": OPEN.isoformat(), "decision_reference": "D7-SIM/operatör"}
    receipt["checksum"] = canonical_hash(receipt)
    portfolio.funding_basis = receipt
    funding = StandaloneFunding(receipt)
    refs = {key: "fristående prov" for key in ("premium", "pension", "tax", "prices", "cutoff")}
    inputs = dict(funding=funding, flows=(), marks=marks, opening=opening, closing=closing, source_refs=refs)

    record = reconcile_month(portfolio, MONTH, **inputs)
    assert record["body"]["funding"] == {"kind": "standalone", "receipt": receipt}
    assert record["body"]["closing_nav_sek"] == D("100900.00")
    assert replay_month(json.loads(json.dumps(record, default=str))) == record
    with pytest.raises(MonthError, match="AVK-förslag"):
        avk_proposal(record, record["checksum"], prior_assumptions={}, prior_code="AVK-SIM", code="AVK-SIM-next")
    with pytest.raises(MonthError, match="sitt eget kvitto"):
        reconcile_month(portfolio, MONTH, **(inputs | {"funding": ()}))
    with pytest.raises(MonthError, match="kontrollsumman"):
        reconcile_month(portfolio, MONTH, **(inputs | {"funding": StandaloneFunding(receipt | {"amount_sek": "1"})}))

    future = {key: value for key, value in receipt.items() if key != "checksum"} | {"simulated_date": MONTH.isoformat()}
    future["checksum"] = canonical_hash(future)
    portfolio.funding_basis = future
    with pytest.raises(MonthError, match="senast på öppningsdagen"):
        reconcile_month(portfolio, MONTH, **(inputs | {"funding": StandaloneFunding(future)}))

    amended = {key: value for key, value in receipt.items() if key != "checksum"} | {"decision_reference": "ändrat beslut"}
    amended["checksum"] = canonical_hash(amended)
    portfolio.funding_basis = amended
    with pytest.raises(MonthError, match="får inte byta"):
        reconcile_month(portfolio, MONTH, **(inputs | {"funding": StandaloneFunding(amended)}),
                        previous=record, correction="ny källversion")
