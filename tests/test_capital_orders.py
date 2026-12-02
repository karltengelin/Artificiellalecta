"""Paket D steg 3: order, risk, punkt-i-tid, avveckling och rättelse."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, time
from decimal import Decimal
from uuid import uuid4

import pytest

from capital.order_risk import FIRST_DAY, OrderMarket, at, known_at
from capital.orders import CapitalOrders, OrderCorrection, OrderDecision, OrderRequest
from capital.report_case import ATLAS_ASSUMPTIONS, ATLAS_QUESTION, ATLAS_REQUEST, atlas_access
from capital.workspace import Position, Review, Thesis
from services.errors import AccessDeniedError, BlockedError, ConflictError, InvalidInputError

D = Decimal
TRADE_DAY = date(2026, 10, 27)
SETTLEMENT = date(2026, 10, 29)
MANAGER = atlas_access("prov", "portfolio_manager")
OPERATOR = atlas_access("prov", "operator")


@pytest.fixture
def journal(tmp_path):
    return CapitalOrders(tmp_path / "order.db")


def request(day=FIRST_DAY, *, instrument=None, side=None, qty=None, **options):
    return OrderRequest(
        request_id=uuid4().hex, day=day, mode="manual" if instrument else "rebalance",
        reason="Granskad syntetisk orderberedning.", instrument=instrument, side=side, quantity=qty, **options,
    )


def approve(journal, group):
    return journal.decide(OrderDecision(proposal_id=group.checksum, outcome="approved", note="Kontrollerad risk."), OPERATOR)


def test_same_group_links_approval_trades_and_replays_after_restart(journal, tmp_path):
    proposal_request = request()
    group = journal.propose(proposal_request, MANAGER)
    assert journal.propose(proposal_request, MANAGER) == group
    assert group.contents["policy_version"] and group.contents["market_version"]
    assert group.contents["placement_mandate"] is False
    assert group.contents["projection"]["risk_after"]["violations"] == {}
    assert group.contents["projection"]["risk_after"]["stress_warning"]
    assert {row["instrument"] for row in group.contents["terms"]["orders"]} == {"TEST-RANTA", "TEST-GLOBAL", "TEST-SVERIGE"}

    decision = approve(journal, group)
    assert approve(journal, group) == decision and decision.contents["basis"] == group.checksum
    pending = journal.view(OPERATOR, group.checksum)["value"]
    assert (pending.reserved_cash_sek, pending.free_cash_sek) == (D("5068.08"), D("4931.92"))
    with pytest.raises(BlockedError, match="publicerad NAV"):
        journal.execute(group.checksum, at(TRADE_DAY, time(16, 59)), OPERATOR)
    assert journal.view(OPERATOR, group.checksum)["group"].status == "approved"

    result = journal.execute(group.checksum, known_at(TRADE_DAY), OPERATOR)
    assert result.contents["approval"] == decision.checksum
    assert len(result.contents["trades"]) == 3
    assert sum(D(row["cost_sek"]) for row in result.contents["trades"]) == D("9.63")
    assert all(row["settlement_date"] == "2026-10-29" for row in result.contents["trades"])
    assert all(row["executed_at"][:10] == "2026-10-27" for row in result.contents["trades"])
    assert all(row["price_basis"]["price_kind"] == "unadjusted_nav" for row in result.contents["trades"])
    replay = CapitalOrders(tmp_path / "order.db")
    assert replay.execute(group.checksum, known_at(TRADE_DAY), OPERATOR) == result
    after = replay.view(OPERATOR, group.checksum)["value"]
    assert (after.nav_sek, after.free_cash_sek, after.receivable_sek, after.payable_sek) == (
        D("97015.37"), D("5031.29"), D("4661.58"), D("4968.71"),
    )
    settled = replay.view(OPERATOR, group.checksum, cutoff=known_at(SETTLEMENT))["value"]
    assert settled.nav_sek == after.nav_sek and settled.free_cash_sek == D("9692.87")
    assert settled.receivable_sek == settled.payable_sek == settled.reserved_cash_sek == 0


def test_sale_proceeds_cannot_reserve_a_buy_before_settlement(journal):
    sale = journal.propose(request(instrument="TEST-GLOBAL", side="sell", qty="50"), MANAGER)
    approve(journal, sale)
    journal.execute(sale.checksum, known_at(TRADE_DAY), OPERATOR)
    position = journal.view(OPERATOR, sale.checksum)["value"]
    assert position.free_cash_sek == D("10000") and position.receivable_sek == D("5719.27")
    for day in (TRADE_DAY, date(2026, 10, 28)):
        with pytest.raises(BlockedError, match="försäljningslikviden är avvecklad"):
            journal.propose(request(day, instrument="TEST-RANTA", side="buy", qty="70"), MANAGER)
    buy = journal.propose(request(SETTLEMENT, instrument="TEST-RANTA", side="buy", qty="70"), MANAGER)
    assert buy.contents["terms"]["execution_date"] == "2026-10-30"
    assert journal.view(OPERATOR, buy.checksum)["value"].free_cash_sek == D("15719.27")


def test_correction_links_original_and_allows_later_rebooking(journal):
    group = journal.propose(request(), MANAGER)
    approve(journal, group)
    original = journal.execute(group.checksum, known_at(TRADE_DAY), OPERATOR)
    with pytest.raises(BlockedError, match="före likviddagen"):
        journal.correct(group.checksum, OrderCorrection(execution_id=original.checksum, day=SETTLEMENT,
                                                       reason="För sen."), OPERATOR)
    correction = OrderCorrection(execution_id=original.checksum, day=TRADE_DAY, reason="Reversera felaktig bokning.")
    reversal = journal.correct(group.checksum, correction, OPERATOR)
    assert reversal.contents["execution"] == original.checksum
    assert journal.correct(group.checksum, correction, OPERATOR) == reversal
    assert journal.execute(group.checksum, known_at(TRADE_DAY), OPERATOR) == original
    assert journal.view(OPERATOR, group.checksum, cutoff=known_at(TRADE_DAY))["value"].nav_sek == D("97015.37")
    assert journal.view(OPERATOR, group.checksum)["value"].nav_sek == D("97025.00")
    replacement_day = date(2026, 10, 28)
    replacement = journal.propose(request(replacement_day, replaces=group.checksum), MANAGER)
    assert replacement.contents["replacement_for"] == {"proposal": group.checksum, "correction": reversal.checksum}
    assert replacement.checksum != group.checksum
    approve(journal, replacement)
    assert journal.execute(replacement.checksum, known_at(SETTLEMENT), OPERATOR).kind == "executed"


def test_concurrent_execution_returns_one_receipt(journal):
    group = journal.propose(request(), MANAGER)
    approve(journal, group)

    def commit(_):
        return journal.execute(group.checksum, known_at(TRADE_DAY), OPERATOR)

    with ThreadPoolExecutor(max_workers=2) as workers:
        first, second = workers.map(commit, range(2))
    assert first == second
    assert [event.kind for event in journal.view(OPERATOR, group.checksum)["group"].events] == [
        "proposed", "decision", "executed",
    ]


def test_price_break_blocks_execution_before_any_effect(tmp_path):
    market = OrderMarket()
    quote = market._prices[TRADE_DAY]["TEST-GLOBAL"]
    market._prices[TRADE_DAY]["TEST-GLOBAL"] = replace(quote, price_sek=D("110"))
    journal = CapitalOrders(tmp_path / "price.db", market)
    group = journal.propose(request(), MANAGER)
    assert next(row for row in group.contents["terms"]["orders"] if row["instrument"] == "TEST-GLOBAL")[
        "decision_price"
    ]["price_sek"] == "114.50"
    approve(journal, group)
    with pytest.raises(InvalidInputError, match="Försäljning utanför pris"):
        journal.execute(group.checksum, known_at(TRADE_DAY), OPERATOR)
    assert journal.view(OPERATOR, group.checksum)["group"].status == "approved"
    assert journal.view(OPERATOR, cutoff=known_at(TRADE_DAY))["value"].receivable_sek == 0
    cancellation = journal.cancel(group.checksum, "Avslutets NAV utanför villkoret.", OPERATOR)
    assert cancellation.kind == "cancelled"
    assert journal.view(OPERATOR, group.checksum)["value"].reserved_cash_sek == 0


def test_changed_policy_or_missing_risk_blocks_order_before_booking(journal):
    group = journal.propose(request(), MANAGER)
    approve(journal, group)
    journal.market.risk_input.pop("TEST-RANTA")
    with pytest.raises(ConflictError, match="riskpolicy har ändrats"):
        journal.execute(group.checksum, known_at(TRADE_DAY), OPERATOR)
    assert journal.view(OPERATOR, group.checksum)["risk_error"].startswith("Obligatorisk risksammansättning")
    journal.cancel(group.checksum, "Källunderlag saknas", OPERATOR)
    with pytest.raises(BlockedError, match="Obligatorisk risksammansättning"):
        journal.propose(request(TRADE_DAY), MANAGER)


def test_new_breach_blocked_and_documented_risk_reduction_allowed(tmp_path, journal):
    with pytest.raises(InvalidInputError, match="allokeringslimiten"):
        journal.propose(request(instrument="TEST-RANTA", side="sell", qty="55"), MANAGER)

    market = OrderMarket()
    for day in (FIRST_DAY, TRADE_DAY):
        quote = market._prices[day]["TEST-GLOBAL"]
        market._prices[day]["TEST-GLOBAL"] = replace(quote, price_sek=D("155"))
    reduced = CapitalOrders(tmp_path / "risk.db", market)
    with pytest.raises(InvalidInputError, match="allokeringslimiten"):
        reduced.propose(request(instrument="TEST-GLOBAL", side="sell", qty="4"), MANAGER)
    group = reduced.propose(request(instrument="TEST-GLOBAL", side="sell", qty="4", risk_reducing=True), MANAGER)
    projection = group.contents["projection"]
    assert D(projection["risk_after"]["violations"]["global_equity"]) < D(
        projection["risk_before"]["violations"]["global_equity"]
    )
    approve(reduced, group)
    assert reduced.execute(group.checksum, known_at(TRADE_DAY), OPERATOR).kind == "executed"


def test_direct_roles_and_outdated_analysis_are_rejected(journal):
    with pytest.raises(AccessDeniedError):
        journal.propose(request(), OPERATOR)
    with pytest.raises(AccessDeniedError):
        journal.view(replace(OPERATOR, environment="lakebase"))
    with pytest.raises(AccessDeniedError):
        journal.view(replace(OPERATOR, team="aktuarie"))
    with pytest.raises(AccessDeniedError):
        journal.execute("0" * 64, known_at(TRADE_DAY), MANAGER)

    workspace = journal.workspace
    analyst = atlas_access("prov", "analyst")
    workspace.seed(atlas_access("prov", "source_owner"))
    item = workspace.start(ATLAS_QUESTION, analyst)
    thesis = Thesis(observation="Oförändrade utsikter", thesis="Högre orderingång",
                    counterargument="Utvecklingen var ojämn", trigger="Nästa rapport")
    analysis = workspace.save_analysis(item.id, "", ATLAS_REQUEST, ATLAS_ASSUMPTIONS, thesis, analyst)
    decision = workspace.propose(item.id, analysis.checksum, analysis.checksum,
                                 Position(action="hold", reason="Bevaka", follow_up="Kassa", follow_up_on=SETTLEMENT),
                                 MANAGER)
    review = workspace.review(item.id, decision.checksum, decision.checksum, Review(outcome="approved", note="Granskat"),
                              OPERATOR)
    group = journal.propose(request(work_id=item.id), MANAGER)
    assert group.contents["analysis_link"]["review"] == review.checksum
    workspace.save_analysis(item.id, review.checksum, ATLAS_REQUEST, ATLAS_ASSUMPTIONS,
                            thesis.model_copy(update={"thesis": "Ny hypotes"}), analyst)
    with pytest.raises(BlockedError, match="godkänd analys och granskning"):
        approve(journal, group)
