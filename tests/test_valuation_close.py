"""A8 steg c: kvartalsbokslutet på den första basen ur journalen (B-059 med tillägg 2026-12-01, P6-A8-001 A8-7–A8-8).

Facit räknas här, utanför koden, där det går:

- **driftkostnaderna +10 %** ändrar FTA med exakt en tiondel av basens kapitalvärde av kostnaderna (K är linjärt
  i kostnadsnivån);
- **ΔVÅ − ΔU = −ΔFTA** för varje känslighet, eftersom C är oförändrat och VÅ − U = C − FTA per försäkring;
- **riktningarna:** högre ränta ger lägre FTA, lägre dödsrisk ger högre FTA (fler och längre utbetalningar);
- **avkastningschocken på C** är ej beräknad (Karls val 2026-12-01).

Kedjan provas på paket B steg 9:s startläge med novembers och decembers stängning och pensionärernas planbeslut,
som Lakebase ser ut från 2027-01-01: basvärderingen per 2026-12-31 värderar alla delar (acceptansfall 8),
underlaget förbereds och godkänns först efter låsningen (G1, G2), ett ändrat underlag kräver ny förberedelse och
en rapport ur arbetsbänken binds bara om den bygger på just detta underlag (acceptansfall 9). Samma kedja körs mot
en isolerad Postgres (`svc_test`) när den finns.
"""

from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from models import (
    ActuarialAnalysis,
    ActuarialConversation,
    InsuredPerson,
    PayoutPlan,
    Policy,
    ValuationRun,
)
from services import Actor, OperationContext
from services import ledger_reopening as lr
from services import valuation_bases as vb
from services import valuation_close as close
from services.errors import AccessDeniedError, BlockedError, ConflictError
from simulation import pension_population as pop
from skills.calculation import actuarial_annuity as aa
from skills.calculation import fta_valuation as fv
from skills.calculation import valuation_sensitivity as vs
from tests import test_premium_month_export as export_tests
from tests.test_pension_claims import (
    DECEMBER,
    NOVEMBER,
    adopt_avk,
    close_month,
    decide,
    months_ahead,
    open_ledger,
)
from tests.test_premium_month_export import run
from tests.test_services_postgres import TEST_URL, isolated_schema

pytestmark = pytest.mark.filterwarnings("ignore:Dialect sqlite:sqlalchemy.exc.SAWarning")

chain = export_tests.chain
clock = export_tests.clock
Q4 = date(2026, 12, 31)
KARIN = next(m for m in pop.PENSIONERS if m.split_share is not None)
SYSTEM = OperationContext(actor=Actor.system("system:prov"), reason="Kvartalsbokslutet (prov)")
AGENT = OperationContext(actor=Actor.agent("aktuarie", team="aktuarie"), reason="prov")
HUMAN = OperationContext(actor=Actor.human("karl"), reason="Aktuariens granskning (prov)")
MODEL = fv.ValuationModel(
    aa.MortalityBasis.from_assumptions(vb.normalize("valuation", next(
        raw for code, _, raw, *_ in vb.START_BASES if code == "SIM-V-2026-01"))["mortality"]),
    aa.DiscountCurve(((1, 0.025), (20, 0.03), (40, 0.034)), 0.0035),
    fv.Expenses(180.0, 240.0, 0.02))


# --- ren beräkning -------------------------------------------------------------------------------


def test_kanslighetens_modell():
    up = vs.shocked_model(MODEL, vs.SHOCKS[2])  # +100 bp
    assert [r for _, r in up.curve.points] == pytest.approx([0.035, 0.04, 0.044])
    assert up.curve.tax_reduction == MODEL.curve.tax_reduction and up.mortality == MODEL.mortality
    lower = vs.shocked_model(MODEL, next(s for s in vs.SHOCKS if s.key == "mortality_minus_20"))
    assert lower.mortality.risk_factor == pytest.approx(MODEL.mortality.risk_factor * 0.80)
    assert lower.mortality.tail_q_cap == MODEL.mortality.tail_q_cap  # ankaret räknas om ur den lägre q100
    costly = vs.shocked_model(MODEL, next(s for s in vs.SHOCKS if s.key == "expenses_plus_10"))
    assert (costly.expenses.deferred_per_year, costly.expenses.payout_per_year) == pytest.approx((198.0, 264.0))
    assert costly.expenses.indexation == MODEL.expenses.indexation
    shock = vs.SHOCKS[-1]
    assert shock.key == "capital_equity_minus_20" and "Tillgångssidan saknas" in shock.not_calculated
    with pytest.raises(ValueError, match="räknas inte"):
        vs.shocked_model(MODEL, shock)


def _policies() -> list[fv.PolicyInput]:
    first = aa.first_month_after(Q4)
    return [
        fv.PolicyInput("A", date(1975, 3, 2), "premium_paying", date(2041, 4, 1), Decimal("812.40"),
                       Decimal(90000)),
        fv.PolicyInput("B", date(1962, 7, 1), "paid_up", date(2028, 8, 1), Decimal("2410.15"), Decimal(310000)),
        fv.PolicyInput("C", date(1958, 1, 2), "in_payout", first, Decimal("3120.00"), Decimal(0), parts=(
            fv.PartInput(start=first, payments=None, paused=(), guarantee=Decimal("3120.00"),
                         amount=Decimal("3120.00"), floor=Decimal("3300.00"), floor_rights=12),), by_parts=True),
    ]


def test_kanslighetsfacit_for_kostnader_och_identiteten():
    policies = _policies()
    base = fv.value_policies(MODEL, Q4, policies)
    results = {s.key: r for s, r in vs.sensitivities(MODEL, Q4, policies, base, lambda y: f"{y // 10}0-tal")}
    assert results["capital_equity_minus_20"] is None
    for key, (total, cells) in ((k, r) for k, r in results.items() if r is not None):
        assert total.surplus - total.deficit == -total.fta, key  # VÅ − U = C − FTA med oförändrat C
        assert sum((c.fta for c in cells.values()), Decimal(0)) == total.fta and total.policies == 3
    expenses = sum((v.expenses for v in base), Decimal(0))
    assert abs(results["expenses_plus_10"][0].fta - expenses / 10) <= Decimal("0.00001")
    assert results["curve_plus_100"][0].fta < results["curve_plus_50"][0].fta < 0
    assert results["curve_minus_100"][0].fta > results["curve_minus_50"][0].fta > 0
    assert results["mortality_minus_20"][0].fta > results["mortality_minus_10"][0].fta > 0


def test_deltas_kraver_samma_forsakringar():
    base = fv.value_policies(MODEL, Q4, _policies())
    with pytest.raises(ValueError, match="samma försäkringar"):
        vs.deltas(base, list(reversed(base)), str)


# --- kedjan efter decembers stängning --------------------------------------------------------------


def policy_number(db, member) -> str:
    with db.factory() as s:
        return s.scalar(select(Policy.policy_number).join(InsuredPerson)
                        .where(InsuredPerson.personal_id_number == member.personal_id_number))


@pytest.fixture
def closed(chain, clock):
    """Steg 9:s startläge med novembers och decembers stängning och pensionärernas planbeslut."""
    db = chain
    open_ledger(db)
    with db.factory() as s:
        review = pop.plan_population(s).summary()
    with db.factory() as s, s.begin():
        pop.add_population(s, review["review_checksum"])
    with db.factory() as s:
        review = lr.plan_reopening(s).summary()
    with db.factory() as s, s.begin():
        lr.apply_reopening(s, "karl", review["review_checksum"])
    split = run(db, "register_payout_request", pop.split_request(KARIN, policy_number(db, KARIN))).payload
    review = run(db, "preview_payout_plan", {"request_id": split["request_id"]}).payload
    run(db, "split_payout_part", {"request_id": split["request_id"], "reviewed_checksum": review["review_checksum"],
                                  "reason": "Kundens begäran om delning"})
    adopt_avk(db, "AVK-SIM-2026-02", {"2026-11-01": "0.002"}, "2026-11-01")
    close_month(db, clock, NOVEMBER)
    for member in pop.PENSIONERS:
        for data in pop.start_requests(member, policy_number(db, member)):
            made = run(db, "register_payout_request", data).payload
            assert made["outcome"] == "in_time", made
            decide(db, made["request_id"])
    with db.factory() as s:
        m_total = sum((p.m_sek for p in s.scalars(select(PayoutPlan))), Decimal(0))
    run(db, "register_company_capital", {"amount_sek": str(pop.capital_deposit(m_total)),
                                         "decided_on": pop.CAPITAL_DECIDED.isoformat(),
                                         "document_ref": pop.CAPITAL_REF})
    for member in pop.PENSIONERS:
        run(db, "register_tax_status", pop.tax_status(member))
        run(db, "register_payout_account", pop.payout_account(member))
    months_ahead(db, clock, DECEMBER)
    close_month(db, clock, DECEMBER)
    return db


def _report(db, view: dict, *, cite: bool = True) -> str:
    """En rapport ur arbetsbänken som bygger på en läsning av underlaget (eller av något annat)."""
    read = {"payload": view if cite else {**view, "closing_id": "annat"}}
    with db.factory() as s, s.begin():
        if s.get(ActuarialConversation, "samtal-prov") is None:
            s.add(ActuarialConversation(id="samtal-prov", title="Bokslutet", created_by="actuary_agent"))
            s.flush()
        data_id = "data-" + ("ja" if cite else "nej")
        s.add(ActuarialAnalysis(id=data_id, conversation_id="samtal-prov", run_id="prov", kind="data",
                                title="Kvartalsbokslutets underlag", content=read, checksum=vb.checksum(read)))
        report = {"markdown": "# Kommentar\n\nKänsligheterna är rimliga.",
                  "sources": [{"id": data_id, "checksum": vb.checksum(read)}], "charts": [],
                  "created_at": "2027-01-04T10:00:00+00:00", "review_status": "not_reviewed"}
        s.add(ActuarialAnalysis(id="rapport-" + data_id, conversation_id="samtal-prov", run_id="prov",
                                kind="report", title="Kommentar till bokslutet", content=report,
                                checksum=vb.checksum(report)))
    return "rapport-" + data_id


def close_chain(db, monkeypatch) -> None:
    base = run(db, "run_valuation", {"valuation_date": Q4.isoformat(), "source": "ledger"}, SYSTEM).model_dump(
        mode="json")
    assert base["checks_passed"] and base["balance_check"] == "stämmer på öret"
    assert not any(n["reason"] == "payout_plan" for n in base["not_calculated"])  # acceptansfall 8
    run_id = base["run_id"]

    with pytest.raises(AccessDeniedError):
        run(db, "prepare_valuation_close", {"run_id": run_id}, AGENT)
    made = run(db, "prepare_valuation_close", {"run_id": run_id}, SYSTEM).payload
    assert made["created"] and made["status"] == "draft" and made["checks_passed"]
    again = run(db, "prepare_valuation_close", {"run_id": run_id}, SYSTEM).payload
    assert not again["created"] and again["closing_id"] == made["closing_id"]  # samma underlag, ingen ny rad

    shocks = {s["key"]: s for s in made["sensitivities"]}
    assert list(shocks) == [s.key for s in vs.SHOCKS]
    assert shocks["capital_equity_minus_20"]["status"] == "not_calculated"
    for key, shock in shocks.items():
        if shock["status"] != "calculated":
            continue
        t = {k: Decimal(v) for k, v in shock["totals"].items()}
        assert abs(t["delta_surplus_sek"] - t["delta_deficit_sek"] + t["delta_fta_sek"]) <= Decimal("0.02"), key
        visible = [c for c in shock["cohorts"] if c["hidden_reason"] is None]
        assert all(c["policies"] >= 10 for c in visible)
    expenses = Decimal(base["expenses_sek"])
    assert abs(Decimal(shocks["expenses_plus_10"]["totals"]["delta_fta_sek"]) - expenses / 10) <= Decimal("0.02")

    provisions = made["provisions"]
    assert provisions["kind"] == "opening_balance" and provisions["opening_run"] is None  # den första basen
    amounts = {e["item"]: e["amount_sek"] for e in provisions["entries"]}
    assert amounts == {"fta": base["fta_sek"], "surplus": base["surplus_sek"], "deficit": base["deficit_sek"]}

    # Agenten läser aggregat, utan individrader
    seen = run(db, "get_valuation_close", {"run_id": run_id}, AGENT).payload
    assert seen["review_checksum"] == made["review_checksum"] and "AL-" not in json.dumps(seen)

    # G2 före G1 stoppas; G1 är lock_valuation
    approve = {"closing_id": made["closing_id"], "reviewed_checksum": made["review_checksum"],
               "note": "Granskat underlag"}
    with pytest.raises(BlockedError, match="inte låst"):
        run(db, "approve_valuation_close", approve, HUMAN)
    review = run(db, "get_valuation_run", {"run_id": run_id}, HUMAN).model_dump(mode="json")
    run(db, "lock_valuation", {"run_id": run_id, "reviewed_checksum": review["review_checksum"]}, HUMAN)

    for ctx in (AGENT, SYSTEM):
        with pytest.raises(AccessDeniedError):
            run(db, "approve_valuation_close", approve, ctx)
    with pytest.raises(ConflictError, match="annat underlag"):
        run(db, "approve_valuation_close", {**approve, "reviewed_checksum": "0" * 64}, HUMAN)
    with monkeypatch.context() as m:  # ett ändrat underlag (här metoden) kräver ny förberedelse
        m.setattr(close, "METHOD", "valuation_close.v0")
        with pytest.raises(ConflictError, match="ändrats"):
            run(db, "approve_valuation_close", approve, HUMAN)
    with pytest.raises(BlockedError, match="bygger inte på"):
        run(db, "approve_valuation_close", {**approve, "agent_report_id": _report(db, seen, cite=False)}, HUMAN)

    report = _report(db, seen)
    done = run(db, "approve_valuation_close", {**approve, "agent_report_id": report}, HUMAN).payload
    assert done["status"] == "approved" and done["approved_by"] == "karl" and done["agent_report_id"] == report

    # Ett nytt underlag för samma datum ersätter det godkända
    with monkeypatch.context() as m:
        m.setattr(close, "METHOD", "valuation_close.v2")
        newer = run(db, "prepare_valuation_close", {"run_id": run_id}, SYSTEM).payload
        assert newer["created"] and newer["version"] == 2
        run(db, "approve_valuation_close", {"closing_id": newer["closing_id"],
                                            "reviewed_checksum": newer["review_checksum"], "note": "Ny metod"}, HUMAN)
    old = run(db, "get_valuation_close", {"closing_id": made["closing_id"]}, HUMAN).payload
    current = run(db, "get_valuation_close", {"valuation_date": Q4.isoformat()}, HUMAN).payload
    assert old["status"] == "superseded" and current["supersedes_id"] == made["closing_id"]

    # Bara en basvärdering ur journalen; ett scenario stoppas
    scenario = run(db, "run_valuation", {"valuation_date": Q4.isoformat(), "purpose": "scenario",
                                         "source": "ledger"}, SYSTEM).model_dump(mode="json")
    with pytest.raises(BlockedError, match="basvärdering per kvartalsslut"):
        run(db, "prepare_valuation_close", {"run_id": scenario["run_id"]}, SYSTEM)
    with db.factory() as s:
        assert s.get(ValuationRun, uuid.UUID(scenario["run_id"])).status == "draft"


def test_bokslutet_efter_decembers_stangning(closed, monkeypatch):
    close_chain(closed, monkeypatch)


@pytest.fixture
def chain_on_postgres(monkeypatch):
    """Paket A:s testbestånd i ett isolerat Postgres-schema i stället för SQLite."""
    if not TEST_URL:
        pytest.skip("SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")
    with isolated_schema() as schema:
        monkeypatch.setattr(export_tests, "create_engine", lambda *args, **kwargs: schema.engine)
        yield schema


def test_kedjan_mot_postgres(chain_on_postgres, closed, monkeypatch):
    assert closed.engine is chain_on_postgres.engine
    close_chain(closed, monkeypatch)
