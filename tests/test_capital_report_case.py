"""Paket D:s kontrollfall för källdata, källrätt, punkt-i-tid och rapportanalys."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import pytest

from capital.analysis import Assumptions, analyze, reopen
from capital.gateway import ENVIRONMENT, CapitalAccess, CapitalGateway, ReadRequest, Scope
from services.errors import AccessDeniedError, BlockedError, ConflictError, InvalidInputError, NotFoundError
from services.paper_portfolio import value_portfolio
from simulation.paper_portfolio_history import run_historical_month
from simulation.paper_portfolio_month import demo_prices, opening_portfolio, run_paper_month

EXAMPLES = Path(__file__).resolve().parents[1] / "data/examples"
RAW = (EXAMPLES / "capital_atlas_q3_2026.json").read_bytes()
STOCK = "SE0017486897"
FUND = "SE0000739195"
INDEX = "TEST-SIXPRX-SEK"
SCOPE = Scope(case_id="atlas-copco-q3-2026", scenario="report-case-sek-diagnostic", portfolio="paper-fund-basket")
ACCESS_SCOPE = frozenset({(SCOPE.case_id, SCOPE.scenario, SCOPE.portfolio)})
OWNER = CapitalAccess("karl", "human", "kapital", ENVIRONMENT, "source_owner", ACCESS_SCOPE,
                      frozenset({"human", "export"}))
ANALYST = replace(OWNER, actor_id="local-analyst", role="analyst")
POD = replace(OWNER, actor_id="capital-pod", role="analyst_pod", actor_type="agent", uses=frozenset({"model"}))
KNOWLEDGE = "2026-10-22T12:01:00+02:00"
CORRECTION = "2026-10-22T20:30:00+02:00"
ASSUMPTIONS = Assumptions(
    instrument=STOCK, comparison=INDEX, start_day=date(2026, 10, 16),
    base_eps_next_12m_sek=Decimal("6"), downside_eps_next_12m_sek=Decimal("5"),
    reason="Syntetiska scenarioantaganden.",
)


@pytest.fixture
def gateway(tmp_path):
    return CapitalGateway(tmp_path / "capital.sqlite")


def request(as_of=KNOWLEDGE, price_day="2026-10-21", version_id=None, scope=SCOPE):
    return ReadRequest(scope=scope, as_of=as_of, price_day=price_day, version_id=version_id)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def revision(initial, value="183.00"):
    data = json.loads(RAW)
    data.update(supersedes=initial.version_id, correction_reason="Syntetisk kursrättelse", effective_at=CORRECTION)
    for quote in data["quotes"]:
        if quote["instrument"] == STOCK and quote["observed_at"].startswith("2026-10-21"):
            quote.update(value=value, available_at=CORRECTION)
    return encode(data)


def test_durable_version_correction_and_reopen(gateway, tmp_path):
    first = gateway.publish(SCOPE, RAW, OWNER)
    assert first.version_id == sha256(RAW).hexdigest()
    gateway = CapitalGateway(tmp_path / "capital.sqlite")
    assert gateway.publish(SCOPE, RAW, replace(OWNER, actor_id="another-owner")) == first
    reference, result = analyze(gateway, request(), ASSUMPTIONS, ANALYST)
    second = gateway.publish(SCOPE, revision(first), OWNER)
    assert second.supersedes == first.version_id and second.version_id != first.version_id
    _, changed = analyze(gateway, request(CORRECTION), ASSUMPTIONS, ANALYST)
    assert changed["close_sek"] == Decimal("183")
    assert gateway.read(request(), ANALYST).version == first
    assert reopen(gateway, reference, ANALYST) == result
    assert result["close_sek"] == Decimal("182")
    with pytest.raises(NotFoundError):
        gateway.read(request(version_id=second.version_id), ANALYST)
    with pytest.raises(InvalidInputError, match="kontrollsumma"):
        reopen(gateway, reference.model_copy(update={"analysis_version": "0" * 64}), ANALYST)
    with pytest.raises(ConflictError):
        gateway.publish(SCOPE, revision(first, "181.99"), OWNER)


def test_concurrent_competing_revisions_stay_linear(gateway):
    first = gateway.publish(SCOPE, RAW, OWNER)

    def publish(value):
        try:
            return gateway.publish(SCOPE, revision(first, value), OWNER)
        except ConflictError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(publish, ("183.00", "183.01")))
    assert sum(item is not None for item in results) == 1
    assert gateway.read(request(CORRECTION), ANALYST).version in results


@pytest.mark.parametrize(("damage", "message"), [
    ("currency", "Fel valuta"),
    ("kind", "Fel kurstyp"),
    ("duplicate", "Dubbel kursrad"),
    ("conflict", "Motsägande kursrader"),
    ("json_duplicate", "Dubbel JSON-nyckel"),
])
def test_bad_import_never_creates_price_basis(gateway, damage, message):
    data = json.loads(RAW)
    first = data["quotes"][0]
    if damage == "currency":
        first["currency"] = "EUR"
    elif damage == "kind":
        first["price_kind"] = "total_return_index"
    elif damage == "duplicate":
        data["quotes"].append(first)
    elif damage == "conflict":
        data["quotes"].append(first | {"value": "121.00"})
    raw = encode(data)
    if damage == "json_duplicate":
        raw = raw.replace(b'"value": "180.00"', b'"value": "181.00", "value": "180.00"', 1)
    with pytest.raises(InvalidInputError, match=message):
        gateway.publish(SCOPE, raw, OWNER)
    with pytest.raises(NotFoundError):
        gateway.read(request(), ANALYST)


def test_quality_reports_missing_stale_and_unavailable_nav(gateway):
    data = json.loads(RAW)
    no_nav = "SE0000739187"
    late_nav = "SE0000862278"
    data["quotes"] = [row for row in data["quotes"] if row["instrument"] != no_nav]
    for row in data["quotes"]:
        if row["instrument"] == late_nav and row["observed_at"].startswith("2026-10-21"):
            row["available_at"] = "2026-10-22T14:00:00+02:00"
    gateway.publish(SCOPE, encode(data), OWNER)
    view = gateway.read(request(), ANALYST)
    assert [(issue.instrument, issue.status, issue.latest_known_day) for issue in view.price_issues] == [
        (no_nav, "missing", None), (late_nav, "stale", date(2026, 10, 20)),
    ]
    assert view.quote_coverage_status == "blocked" and view.order_data_status == "blocked"
    assert gateway.read(request("2026-10-22T14:00:00+02:00"), ANALYST).price_issues[0].instrument == no_nav


def test_point_in_time_hides_report_closes_and_holdings(gateway):
    gateway.publish(SCOPE, RAW, OWNER)
    before = gateway.read(request("2026-10-22T11:59:59+02:00"), ANALYST)
    assert [row.period_end.isoformat() for row in before.data.reports] == ["2026-06-30"]
    assert not before.data.exposures and "atlas-q3" not in before.data.sources
    released = gateway.read(request("2026-10-22T10:00:00Z", "2026-10-22"), ANALYST)
    assert released.data.reports[-1].period_end == date(2026, 9, 30)
    assert released.quote_coverage_status == "blocked"
    assert {issue.status for issue in released.price_issues} == {"stale"}
    closing = gateway.read(request("2026-10-22T20:00:00+02:00", "2026-10-22"), ANALYST)
    assert closing.quote_coverage_status == "complete" and closing.order_data_status == "blocked"
    assert not closing.data.exposures
    later = gateway.read(request("2026-11-30T12:00:00+01:00"), ANALYST)
    assert [(row.fund, row.instrument, row.weight) for row in later.data.exposures] == [
        (FUND, STOCK, Decimal("0.0881")),
    ]


def test_access_and_rights_enforced_on_direct_reads_and_analysis(gateway):
    first = gateway.publish(SCOPE, RAW, OWNER)
    with pytest.raises(AccessDeniedError, match="behörighet"):
        gateway.publish(SCOPE, RAW, ANALYST)
    for access in (
        replace(ANALYST, team="aktuarie"), replace(ANALYST, environment="lakebase"),
        replace(ANALYST, role="risk"), replace(ANALYST, scopes=frozenset()),
        replace(POD, uses=frozenset({"human", "model"})),
    ):
        with pytest.raises(AccessDeniedError, match="behörighet"):
            gateway.read(request(version_id=first.version_id), access)
    with pytest.raises(AccessDeniedError):
        gateway.read(request(scope=SCOPE.model_copy(update={"portfolio": "annan-portfolj"})), ANALYST)
    with pytest.raises(AccessDeniedError, match="Källvillkoren"):
        gateway.read(request(), POD, use="model")
    with pytest.raises(AccessDeniedError, match="Källvillkoren"):
        analyze(gateway, request(), ASSUMPTIONS, POD, use="model")
    with pytest.raises(AccessDeniedError, match="Källvillkoren"):
        gateway.source_bytes(request(), ANALYST)
    assert gateway.read(request(), replace(ANALYST, role="operator")).version == first


def test_permitted_synthetic_package_round_trips_byte_for_byte(gateway):
    data = json.loads(RAW)
    for source in data["sources"].values():
        source.update(origin="synthetic", permitted=["human", "model", "export"], rights_basis="Testlicens.")
    raw = encode(data)
    gateway.publish(SCOPE, raw, OWNER)
    with pytest.raises(BlockedError, match="ännu inte känt"):
        gateway.source_bytes(request(), OWNER)
    later = request("2026-11-30T12:00:00+01:00")
    assert gateway.source_bytes(later, OWNER) == raw
    assert gateway.read(later, POD, use="model").data.reports[-1].period_end == date(2026, 9, 30)


def test_user_owned_local_import_keeps_original_hash_and_restricts_redistribution(gateway):
    data = json.loads(RAW)
    source = data["sources"]["synthetic-market"]
    source.update(origin="user_owned", permitted=["human"], rights_basis="Lokala testvillkor")
    with pytest.raises(InvalidInputError, match="originalets SHA-256"):
        gateway.publish(SCOPE, encode(data), OWNER)
    source["artifact_sha256"] = sha256(b"user-owned test original").hexdigest()
    gateway.publish(SCOPE, encode(data), OWNER)
    assert gateway.read(request(), ANALYST).data.sources["synthetic-market"].artifact_sha256 == source["artifact_sha256"]
    with pytest.raises(AccessDeniedError, match="Källvillkoren"):
        gateway.source_bytes(request(), OWNER)


def test_persisted_bytes_are_checked(gateway, tmp_path):
    first = gateway.publish(SCOPE, RAW, OWNER)
    with sqlite3.connect(tmp_path / "capital.sqlite") as db:
        db.execute("UPDATE capital_source_versions SET raw = ? WHERE id = ?", (RAW + b"\n", first.version_id))
    with pytest.raises(InvalidInputError, match="kontrollsumma"):
        gateway.read(request(), ANALYST)


def test_primary_evidence_sample_math_and_changed_assumption(gateway):
    gateway.publish(SCOPE, RAW, OWNER)
    reference, result = analyze(gateway, request(), ASSUMPTIONS, ANALYST)
    assert result["report"]["locator"].startswith("S. 1")
    assert result["report"]["quarterly_eps_sek"] == "1.58"
    assert result["prior_report"]["quarterly_eps_sek"] == "1.45"
    assert result["operating_profit_change_msek"] == Decimal("1404")
    assert result["operating_cash_flow_change_msek"] == Decimal("1398")
    assert (result["forward_pe_base"], result["forward_pe_downside"]) == (Decimal("30.33"), Decimal("36.40"))
    assert result["gross_return"] == result["net_return"] == Decimal("0.02531211")
    assert result["comparison_return"] == Decimal("0.01000000")
    assert result["quote_source_origins"] == {"synthetic-market": "synthetic"}
    assert result["current_exposure_status"] == "unverified"
    new = ASSUMPTIONS.model_copy(update={"base_eps_next_12m_sek": Decimal("6.50"), "reason": "Ny hypotes."})
    changed_reference, changed = analyze(gateway, request(), new, ANALYST)
    assert changed_reference.analysis_version != reference.analysis_version
    assert changed["forward_pe_base"] == Decimal("28.00")
    assert reopen(gateway, changed_reference, ANALYST) == changed


def test_split_dividend_and_direct_cost_are_counted_once(gateway):
    data = json.loads(RAW)
    stock = [row for row in data["quotes"] if row["instrument"] == STOCK]
    for row, value in zip(stock, ("100", "49", "50", "51", "52"), strict=True):
        row["value"] = value
    dividend = data["events"][0]
    data["events"] = [dividend | {"amount": "2"}, dividend | {"kind": "split", "amount": "2"},
                      dividend | {"kind": "cost", "amount": "1"}]
    gateway.publish(SCOPE, encode(data), OWNER)
    _, result = analyze(gateway, request(), ASSUMPTIONS, ANALYST)
    # Första delperioden 100 -> 2*49+2, eller minus en krona kostnad. Därefter 49 -> 51.
    assert result["gross_return"] == Decimal("0.04081633")
    assert result["net_return"] == Decimal("0.03040816")
    assert result["comparison_return"] == Decimal("0.01000000")
    assert result["excess_net_return"] == Decimal("0.02040816")


def test_unknown_event_coverage_does_not_imply_zero_events(gateway):
    data = json.loads(RAW)
    data["event_coverage"] = []
    gateway.publish(SCOPE, encode(data), OWNER)
    with pytest.raises(BlockedError, match="händelsetäckning"):
        analyze(gateway, request(), ASSUMPTIONS, ANALYST)


def test_snapshot_matches_existing_engine_and_demos_keep_full_report_fingerprints(gateway):
    gateway.publish(SCOPE, RAW, OWNER)
    snapshot = gateway.read(request(), ANALYST).data.snapshot
    day = date(2026, 10, 21)
    quotes = demo_prices(day)
    valuation = value_portfolio(opening_portfolio(), quotes, quotes["TEST-SVERIGE"].observed_at)
    assert snapshot.nav_sek == valuation.nav_sek
    assert snapshot.cash_sek == valuation.free_cash_sek
    assert sorted(snapshot.fund_values_sek.values()) == sorted(valuation.market_values_sek.values())
    demos = (
        (run_paper_month, "7f5411383f5038324d271e66cae64d1cc70108687a87d98cb1baa3e0ab77dcec"),
        (lambda *args: run_historical_month(EXAMPLES / "paper_nav_2025_10.json", *args),
         "41dd95bf59a067044ace5e5fd93f19f162dd8ee13c35d91bca1c2803383ee0a2"),
    )
    for run, fingerprint in demos:
        approval = run()["proposal"]["checksum"]
        result = run(approval, "kontrolloperator")
        assert sha256(json.dumps(result, sort_keys=True, default=str).encode()).hexdigest() == fingerprint
