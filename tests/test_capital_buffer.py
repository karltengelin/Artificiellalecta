"""A8 steg b: aktuariens kontroll av kapitalbufferten E_min (PR-ITP1-028, B-059 punkt 2–3, P6-A8-001 A8-3–A8-6).

Facit räknas här, utanför koden: stressens annuitetsfaktor som en egen explicit summa Σ w_n över delens
återstående plan med dödsrisken × 0,80 och noll ränta, och V_stress per del ur planbeslutets egna garantidelar
(`PayoutPlan.content`). Kedjan provas på paket B steg 9:s startläge efter novembers stängning och pensionärernas
planbeslut, som Lakebase ser ut från 2026-12-01:

- acceptansfall 1–5: stressgrunden och svansens ankare, öresgolv och beloppsgolv, C som täcker och
  likviditetsdelen 12 × ΣM;
- acceptansfall 6–7: ett bolagskonto under E_min ger ett ärende `capital_buffer`, och samma underlag ger ingen
  ny rad;
- grinden G1: bara en människa granskar, granskningen binder kontrollsumman och ett ändrat underlag kräver en ny
  körning. Därefter hänvisar bolagskontot och stängningen till den granskade E_min.

Samma kontroll körs mot en isolerad Postgres (`svc_test`) när den finns.
"""

from __future__ import annotations

import json
import math
from datetime import date
from decimal import ROUND_CEILING, Decimal

import pytest
from sqlalchemy import func, select

from models import ActuarialCheck, Case, InsuredPerson, PayoutPlan, Policy
from services import Actor, OperationContext
from services import capital_buffer as buffer
from services import ledger_reopening as lr
from services import pension_claims as pc
from services.errors import AccessDeniedError, ConflictError
from services.valuation_bases import START_BASES, normalize
from simulation import pension_population as pop
from skills.calculation import actuarial_annuity as aa
from skills.calculation import capital_buffer as cb
from skills.calculation import payout_plan as pp
from tests import test_premium_month_export as export_tests
from tests.test_pension_claims import (
    NOVEMBER,
    adopt_avk,
    close_month,
    decide,
    open_ledger,
)
from tests.test_premium_month_export import run
from tests.test_services_postgres import TEST_URL, isolated_schema

pytestmark = pytest.mark.filterwarnings("ignore:Dialect sqlite:sqlalchemy.exc.SAWarning")

chain = export_tests.chain
clock = export_tests.clock
T = date(2026, 11, 30)
DECEMBER = date(2026, 12, 1)
GUARANTEE = {code: aa.basis_from_assumptions(normalize("guarantee", raw))
             for code, _, raw, *_ in START_BASES if code.startswith(("SIM-HIST-", "SIM-G-"))}
KARIN = next(m for m in pop.PENSIONERS if m.split_share is not None)
SYSTEM = OperationContext(actor=Actor.system("system:prov"), reason="E_min efter stängningen (prov)")
AGENT = OperationContext(actor=Actor.agent("aktuarie", team="aktuarie"), reason="prov")
HUMAN = OperationContext(actor=Actor.human("karl"), reason="Aktuariens granskning (prov)")


def explicit_stress(code: str, birth: date, start: date, payments: int | None) -> float:
    """Oberoende Σ w_n över planens rätter efter T med dödsrisken × 0,80 och noll ränta, tills vikten saknar betydelse."""
    mortality = GUARANTEE[code][0].scaled(0.80)
    month, weight, total, made = aa.first_month_after(T), 1.0, 0.0, 0
    while weight > 1e-18 and (payments is None or made < payments):
        if month >= start:
            total += weight
            made += 1
        weight *= 1 - aa.monthly_q(mortality, birth, month)
        month = aa.add_months(month, 1)
    return total


class TestStressen:
    def test_risken_och_svansens_ankare(self):
        """Acceptansfall 1: risken × 0,80 på grundens egen risk, noll ränta och ankaret ur den lägre q100."""
        for code, model in GUARANTEE.items():
            stressed, rate = cb.stress_model(model)
            assert rate == 0.0 and stressed.risk_factor == pytest.approx(model[0].risk_factor * 0.80), code
            born = 1960
            q100 = aa.annual_q(model[0], 100, born + 100, born)
            q100_stress = aa.annual_q(stressed, 100, born + 100, born)
            assert q100_stress == pytest.approx(0.80 * q100, rel=1e-12)
            # Svansen efter 100 räknas från den lägre q100 med grundens intensitetsökning och tak
            mu = -math.log(1 - q100_stress) * (1 + stressed.tail_intensity_growth) ** 5
            q105 = min(stressed.tail_q_cap, 1 - math.exp(-mu))
            if stressed.intensity_factor != 1:
                q105 = 1 - (1 - q105) ** stressed.intensity_factor
            assert aa.annual_q(stressed, 105, born + 105, born) == pytest.approx(q105, rel=1e-12)

    def test_faktorn_mot_explicit_summa(self):
        born = date(1960, 5, 2)
        for code, model in GUARANTEE.items():
            got = buffer.pl.factor(cb.stress_model(model), born, T, pp.Schedule(DECEMBER, None))
            assert float(got) == pytest.approx(explicit_stress(code, born, DECEMBER, None), rel=1e-8)
            fixed = buffer.pl.factor(cb.stress_model(model), born, T, pp.Schedule(date(2026, 2, 1), 120))
            assert float(fixed) == pytest.approx(explicit_stress(code, born, DECEMBER, 110), rel=1e-9)

    def test_oresgolvet_och_beloppsgolvet(self):
        """Acceptansfall 2: ΣG = 1 234,561 ger 0,009 × max A; ett golv på 1 300 kr ger minst 1 300 × max A."""
        a1, a2 = Decimal("250.1234567891"), Decimal("260.5")
        rows = [(Decimal("1000.000"), a1), (Decimal("234.561"), a2)]
        got = cb.part_stress(rows)
        assert got.guarantees == (Decimal(1000) * a1 + Decimal("234.561") * a2).quantize(Decimal("0.000001"))
        assert got.rounding == (Decimal("0.009") * a2).quantize(Decimal("0.000001"))
        assert got.value == got.guarantees + got.rounding and got.floor is None
        floored = cb.part_stress(rows, Decimal("1300.00"))
        assert floored.floor == Decimal("1300.00") * a2 and floored.value == floored.floor
        assert cb.part_stress(rows, Decimal("1234.57")).floor is None  # golvet = ceil_öre(ΣG) binder inte
        assert cb.part_stress([]).value == 0

    def test_kapitalet_tacker_och_e_min(self):
        """Acceptansfall 4 och E_min avrundat uppåt till öre."""
        assert cb.stress_gap(Decimal("100.5"), Decimal(200)) == 0
        assert cb.stress_gap(Decimal("300.25"), Decimal(200)) == Decimal("100.25")
        assert cb.liquidity([Decimal("1000.10"), Decimal("2000.20")]) == Decimal("36003.60")
        assert cb.e_min(Decimal("0.001"), Decimal("12.00")) == Decimal("12.01")


def policy_number(db, member) -> str:
    with db.factory() as s:
        return s.scalar(select(Policy.policy_number).join(InsuredPerson)
                        .where(InsuredPerson.personal_id_number == member.personal_id_number))


@pytest.fixture
def decided(chain, clock):
    """Steg 9:s startläge efter novembers stängning och pensionärernas planbeslut (start i december)."""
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
    return db


def facit_stress(plan: PayoutPlan, birth: date) -> Decimal:
    """V_stress ur planbeslutets garantidelar, med golvet M för livsvarig del (PR-ITP1-028)."""
    schedule = pp.Schedule.from_plain(plan.content["schedule"])
    args = schedule.factor_arguments(T)
    rows = [(Decimal(g["g_new"]), explicit_stress(g["basis_code"], birth, args["start"], args["payments"]))
            for g in plan.content["guarantees"]]
    total = sum((g for g, _ in rows), Decimal(0))
    biggest = max(a for _, a in rows)
    value = sum(float(g) * a for g, a in rows) + float(pp.ceil_cents(total) - total) * biggest
    if plan.form == "lifelong" and plan.m_sek > pp.ceil_cents(total):
        value = max(value, float(plan.m_sek) * biggest)
    return Decimal(repr(value))


def check_chain(db) -> None:
    with db.factory() as s:
        plans = list(s.scalars(select(PayoutPlan)))
        m_total = sum((p.m_sek for p in plans), Decimal(0))
    first = run(db, "run_capital_buffer_check", {"period_end": T.isoformat()}, SYSTEM).payload
    totals = first["totals"]
    assert first["created"] and first["status"] == "draft" and first["checks_passed"], first["checks"]
    # Acceptansfall 5: 12 × ΣM för de fem delarna som har en rätt i december
    assert totals["liquidity_parts"] == 5 and Decimal(totals["liquidity_sek"]) == 12 * m_total
    e_min = Decimal(totals["e_min_sek"])

    with db.factory() as s:
        results = buffer.stress_by_part(s, T)
        births = {p.payout_part_id: buffer._owners(s, [p.payout_part_id])[p.payout_part_id][1] for p in plans}
        # Pensionärernas delar mot planbeslutets egna garantidelar, golv och kapital
        for plan in plans:
            got = results[plan.payout_part_id]
            assert float(got.stress.value) == pytest.approx(float(facit_stress(plan, births[plan.payout_part_id])),
                                                            rel=1e-8)
            assert got.part.capital == Decimal(plan.content["capital_sek"])
            assert got.gap == max(Decimal(0), got.stress.value - got.part.capital)
        gap = sum((r.gap for r in results.values()), Decimal(0))
        assert Decimal(totals["stress_gap_sek"]) == gap.quantize(Decimal("0.01"))
        assert e_min == (gap + 12 * m_total).quantize(Decimal("0.01"), ROUND_CEILING)
        assert totals["parts"] == len(results)
        # Acceptansfall 4: delar där kapitalet täcker bidrar inte
        assert totals["parts_with_gap"] == sum(r.gap > 0 for r in results.values())

    # Acceptansfall 6: utan insättning är bolagskontot 0 kr och ett ärende öppnas; inga operationer stoppas
    assert first["outcome"] == "shortfall" and Decimal(totals["shortfall_sek"]) == e_min
    # Acceptansfall 7: samma underlag ger samma kontrollsumma och ingen ny rad
    again = run(db, "run_capital_buffer_check", {"period_end": T.isoformat()}, SYSTEM).payload
    assert not again["created"] and again["check_id"] == first["check_id"]
    with db.factory() as s:
        assert s.scalar(select(func.count()).select_from(ActuarialCheck)) == 1
        [case] = s.scalars(select(Case).where(Case.case_type == "capital_buffer")).all()
        assert case.insured_person_id is None and case.details["shortfall_sek"] == str(e_min)
        assert buffer.stress_gap_text(s, DECEMBER) == pc.STRESS_GAP  # ingen granskad E_min ännu

    # Agenten läser aggregaten men kan inte räkna eller granska
    seen = run(db, "get_capital_buffer_check", {"period_end": T.isoformat()}, AGENT).payload
    assert seen["review_checksum"] == first["review_checksum"]
    assert "AL-" not in json.dumps(seen) and all(c["parts"] is None or c["parts"] == 0 or c["parts"] >= 10
                                                 for c in seen["cells"])
    for name, data in (("run_capital_buffer_check", {"period_end": T.isoformat()}),
                       ("review_capital_buffer_check", {"check_id": first["check_id"], "note": "prov",
                                                        "reviewed_checksum": first["review_checksum"]})):
        with pytest.raises(AccessDeniedError):
            run(db, name, data, AGENT)
    with pytest.raises(AccessDeniedError):
        run(db, "review_capital_buffer_check", {"check_id": first["check_id"], "note": "prov",
                                                 "reviewed_checksum": first["review_checksum"]}, SYSTEM)
    with pytest.raises(ConflictError):
        run(db, "review_capital_buffer_check", {"check_id": first["check_id"], "note": "fel summa",
                                                 "reviewed_checksum": "0" * 64}, HUMAN)

    # Insättningen ändrar underlaget: utkastet kan inte längre granskas, en ny körning täcker E_min
    deposit = (e_min / 10_000).quantize(Decimal(1), ROUND_CEILING) * 10_000
    run(db, "register_company_capital", {"amount_sek": str(deposit), "decided_on": "2026-12-01",
                                         "document_ref": "Ägarbeslut (prov)", "emin_reference": first["check_id"]})
    with pytest.raises(ConflictError, match="ändrats"):
        run(db, "review_capital_buffer_check", {"check_id": first["check_id"], "note": "Granskad",
                                                 "reviewed_checksum": first["review_checksum"]}, HUMAN)
    second = run(db, "run_capital_buffer_check", {"period_end": T.isoformat()}, SYSTEM).payload
    assert second["created"] and second["version"] == 2 and second["outcome"] == "covered"
    assert second["totals"]["e_min_sek"] == totals["e_min_sek"]  # bolagskontot påverkar inte E_min
    assert Decimal(second["totals"]["company_balance_sek"]) == deposit and second["case_id"] is None

    reviewed = run(db, "review_capital_buffer_check", {"check_id": second["check_id"], "note": "Granskad mot facit",
                                                        "reviewed_checksum": second["review_checksum"]}, HUMAN).payload
    assert reviewed["status"] == "reviewed" and reviewed["reviewed_by"] == "karl"
    with db.factory() as s:
        text = buffer.stress_gap_text(s, DECEMBER)
        assert text.startswith(f"E_min per {T}: {e_min} kr") and second["check_id"] in text
        view = pc.company_view(s, DECEMBER)
        assert view["stress_gap"] == text and view["capital_buffer"]["status"] == "reviewed"
        assert buffer.stress_gap_text(s, NOVEMBER) == pc.STRESS_GAP  # bara kontroller före månaden


def test_kedjan_efter_novembers_stangning(decided):
    check_chain(decided)


def test_kontrollen_kraver_ett_stangt_manadsslut(decided):
    with decided.factory() as s:
        with pytest.raises(buffer.BufferError, match="månadsslut"):
            buffer.compute(s, date(2026, 11, 15))
        with pytest.raises(buffer.BufferError, match="stängt läge"):
            buffer.compute(s, date(2026, 12, 31))


@pytest.fixture
def chain_on_postgres(monkeypatch):
    """Paket A:s testbestånd i ett isolerat Postgres-schema i stället för SQLite."""
    if not TEST_URL:
        pytest.skip("SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")
    with isolated_schema() as schema:
        monkeypatch.setattr(export_tests, "create_engine", lambda *args, **kwargs: schema.engine)
        yield schema


def test_kedjan_mot_postgres(chain_on_postgres, decided):
    assert decided.engine is chain_on_postgres.engine
    check_chain(decided)
