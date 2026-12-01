"""A8 steg a: garantin på en beslutad uttagsplan i värderingen (B-059 punkt 1, P6-A8-001 A8-2).

Motorn värderar en försäkring med plan per uttagsdel på delens återstående plan. Facit räknas här med
en egen explicit summa Σ w_n · belopp_k · g^n · (1 + r)^(−n/12) utan motorns svansformel, med golvet
på de första rättigheterna, pauser utan betalning och tidsbegränsade planer med förbrukade rättigheter.

Kedjan provas på paket B steg 9:s startläge: efter novembers stängning och pensionärernas planbeslut
värderas pensionärerna per del i journalutdraget per 2026-11-30. Garantin på planen stämmer mot planens
eget beslut, golvet är beslutat M för de första 60 rättigheterna, och K10 går ihop.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from models import InsuredPerson, PayoutPart, PayoutPlan, Policy, PolicyBenefit
from services import payout_valuation as pv
from services.ledger_extract import build_ledger_extract
from services.valuation import compute_valuation, part_input
from services.valuation_bases import checksum
from services.valuation_extract import ValuationExtract, build_extract, extract_checksum
from simulation import pension_population as pop
from skills.calculation import actuarial_annuity as aa
from skills.calculation import fta_valuation as fv
from skills.calculation import payout_plan as pp
from services import ledger_reopening as lr
from services.valuation_bases import START_BASES, normalize
from tests import test_premium_month_export as export_tests
from tests.test_pension_claims import NOVEMBER, adopt_avk, close_month, decide, open_ledger
from tests.test_premium_month_export import run

pytestmark = pytest.mark.filterwarnings("ignore:Dialect sqlite:sqlalchemy.exc.SAWarning")

chain = export_tests.chain
clock = export_tests.clock
SIM_G, _ = aa.basis_from_assumptions(normalize("guarantee", next(r for c, _, r, *_ in START_BASES if c == "SIM-G-2026-01")))
KARIN = next(m for m in pop.PENSIONERS if m.split_share is not None)

T = date(2026, 11, 30)
BORN = date(1960, 5, 2)  # 66 år och ett halvt vid värderingen
RATE = 0.02
NONE = fv.Expenses.none()


def model(expenses: fv.Expenses = NONE) -> fv.ValuationModel:
    return fv.ValuationModel(SIM_G, aa.DiscountCurve.flat(RATE), expenses)


def explicit(start: date, amount_of, payments: int | None = None, paused=(), growth: float = 1.0) -> float:
    """Oberoende summa över rättigheterna k = 0, 1, … efter dagen; pausmånader betalar inget men åldras."""
    month, weight, total, n, made = aa.first_month_after(T), 1.0, 0.0, 0, 0
    skip = set(paused)
    while weight > 1e-18 and (payments is None or made < payments):
        n += 1
        if month >= start and month not in skip:
            total += weight * amount_of(made) * growth ** n * (1 + RATE) ** (-n / 12)
            made += 1
        weight *= 1 - aa.monthly_q(SIM_G, BORN, month)
        month = aa.add_months(month, 1)
    return total


def value(parts, expenses: fv.Expenses = NONE, capital: Decimal = Decimal(0)) -> fv.PolicyValue:
    g = sum((x.guarantee for x in parts), Decimal(0))
    start = min((x.start for x in parts), default=aa.first_month_after(T))
    return fv.value_policies(model(expenses), T, [fv.PolicyInput("p", BORN, "paid_up", start, g, capital,
                                                                 parts=tuple(parts), by_parts=True)])[0]


def extract_part(schedule: pp.Schedule, guarantees, planned=True, floor=None, rights=0):
    """En del och dess försäkring i utdragets form, för `valuation.part_input`."""
    policy = SimpleNamespace(guarantee_parts=[SimpleNamespace(payout_part=1, guarantee=Decimal(g)) for g in guarantees])
    part = SimpleNamespace(part_number=1, planned=planned, schedule=schedule.plain(), floor=floor, floor_rights=rights)
    return part_input(policy, part, T)


class TestMotornPerDel:
    def test_golvet_binder_de_forsta_rattigheterna(self):
        # Livsvarig från december; golvet 1 500 kr de 12 första rätterna, sedan ceil_öre(ΣG) = 1 000,00
        part = extract_part(pp.Schedule(date(2026, 12, 1), None), ["600.0000000001", "399.995"],
                            floor=Decimal("1500.00"), rights=12)
        assert part.amount == Decimal("1000.00") and part.payments is None
        got = value([part])
        facit = explicit(date(2026, 12, 1), lambda k: 1500.0 if k < 12 else 1000.0)
        assert float(got.guarantee_value) == pytest.approx(facit, rel=1e-9)

    def test_golv_under_beloppet_binder_inte(self):
        part = extract_part(pp.Schedule(date(2026, 12, 1), None), ["1000.00"], floor=Decimal("900.00"), rights=60)
        assert float(value([part]).guarantee_value) == pytest.approx(explicit(date(2026, 12, 1), lambda k: 1000.0),
                                                                     rel=1e-9)

    def test_tidsbegransad_med_forbrukade_rattigheter(self):
        # 120 rätter från februari 2026: tio är förbrukade (februari–november), 110 återstår
        part = extract_part(pp.Schedule(date(2026, 2, 1), 120), ["2500.001"])
        assert part.payments == 110 and part.amount == Decimal("2500.01") and part.floor is None
        facit = explicit(date(2026, 12, 1), lambda k: 2500.01, payments=110)
        assert float(value([part]).guarantee_value) == pytest.approx(facit, rel=1e-9)

    def test_paus_och_golvets_aterstaende_rattigheter(self):
        # Start juni 2026: sex rätter förbrukade, golvet binder 54 till; paus januari–mars 2027 betalar inget
        schedule = pp.Schedule(date(2026, 6, 1), None, ((date(2027, 1, 1), date(2027, 4, 1)),))
        assert pv.floor_rights(schedule, T) == 54
        part = extract_part(schedule, ["800.00"], floor=Decimal("950.00"), rights=54)
        paused = (date(2027, 1, 1), date(2027, 2, 1), date(2027, 3, 1))
        assert part.paused == paused
        facit = explicit(date(2026, 12, 1), lambda k: 950.0 if k < 54 else 800.0, paused=paused)
        assert float(value([part]).guarantee_value) == pytest.approx(facit, rel=1e-9)

    def test_referensplanen_utan_beslut_avrundas_inte(self):
        part = extract_part(pp.Schedule(date(2026, 12, 1), None), ["1000.004"], planned=False)
        assert part.amount == Decimal("1000.004")

    def test_driftkostnaden_en_gang_per_forsakring(self):
        expenses = fv.Expenses(180.0, 240.0, 0.02)
        growth = 1.02 ** (1 / 12)
        lifelong = fv.PartInput(date(2027, 3, 1), None, (), Decimal(100), Decimal(100))
        fixed = fv.PartInput(date(2027, 1, 1), 24, (), Decimal(50), Decimal(50), end=date(2028, 12, 1))
        got = value([lifelong, fixed], expenses)
        # Uppskov i december, utbetalning livsvarigt från den första delens start i januari
        facit = (180 / 12 * explicit(aa.first_month_after(T), lambda k: 1.0, payments=1, growth=growth)
                 + 240 / 12 * explicit(date(2027, 1, 1), lambda k: 1.0, growth=growth))
        assert float(got.expenses) == pytest.approx(facit, rel=1e-9)
        # Bara tidsbegränsade delar: utbetalningskostnad till den sista delens sista rätt
        longer = fv.PartInput(date(2027, 6, 1), 36, (), Decimal(50), Decimal(50), end=date(2030, 5, 1))
        got = value([fixed, longer], expenses)
        facit = (180 / 12 * explicit(aa.first_month_after(T), lambda k: 1.0, payments=1, growth=growth)
                 + 240 / 12 * explicit(date(2027, 1, 1), lambda k: 1.0, payments=41, growth=growth))
        assert float(got.expenses) == pytest.approx(facit, rel=1e-9)

    def test_utan_aterstaende_rattigheter_ar_vardet_noll(self):
        assert extract_part(pp.Schedule(date(2016, 12, 1), 120), ["1000"]) is None
        got = value([], capital=Decimal("5000.00"))
        assert got.fta == 0 and got.surplus == Decimal("5000.00") and got.deficit == 0


def test_kontrollsumman_ar_oforandrad_utan_delfalt(chain):
    """Utdrag utan uttagsdelar har samma summa som före A8, så sparade S-04 och journalens öppning består."""
    with chain.factory() as s:
        extract = build_extract(s, date(2026, 10, 31))
    assert all(p.payout_parts is None for p in extract.policies)
    content = extract.model_dump(mode="json")  # så som utdraget sparas
    assert not any("payout_parts" in p or any("payout_part" in g for g in p["guarantee_parts"])
                   for p in content["policies"])
    assert extract.checksum == extract_checksum(extract) == checksum({k: v for k, v in content.items()
                                                                      if k != "checksum"})


def policy_number(db, member) -> str:
    with db.factory() as s:
        return s.scalar(select(Policy.policy_number).join(InsuredPerson)
                        .where(InsuredPerson.personal_id_number == member.personal_id_number))


@pytest.fixture
def decided(chain, clock):
    """Steg 9:s startläge efter novembers stängning och pensionärernas planbeslut (start i december)."""
    opened = chain
    open_ledger(opened)
    with opened.factory() as s:
        review = pop.plan_population(s).summary()
    with opened.factory() as s, s.begin():
        pop.add_population(s, review["review_checksum"])
    with opened.factory() as s:
        review = lr.plan_reopening(s).summary()
    with opened.factory() as s, s.begin():
        lr.apply_reopening(s, "karl", review["review_checksum"])
    split = run(opened, "register_payout_request", pop.split_request(KARIN, policy_number(opened, KARIN))).payload
    review = run(opened, "preview_payout_plan", {"request_id": split["request_id"]}).payload
    run(opened, "split_payout_part", {"request_id": split["request_id"], "reviewed_checksum": review["review_checksum"],
                                      "reason": "Kundens begäran om delning"})
    adopt_avk(opened, "AVK-SIM-2026-02", {"2026-11-01": "0.002"}, "2026-11-01")
    close_month(opened, clock, NOVEMBER)
    for member in pop.PENSIONERS:
        for data in pop.start_requests(member, policy_number(opened, member)):
            made = run(opened, "register_payout_request", data).payload
            assert made["outcome"] == "in_time", made
            decide(opened, made["request_id"])
    return opened


def test_pensionarerna_vardras_per_del_pa_planen(decided):
    with decided.factory() as s:
        extract = build_ledger_extract(s, T)
        assert extract.approved, [c for c in extract.checks if not c.passed]
        plans = list(s.scalars(select(PayoutPlan)))
        owner = {pid: (str(policy), n) for pid, policy, n in s.execute(
            select(PayoutPart.id, PolicyBenefit.policy_id, PayoutPart.part_number)
            .join(PolicyBenefit, PolicyBenefit.id == PayoutPart.benefit_id))}
        computed = compute_valuation(s, T, "scenario", source="ledger",
                                     basis_code="SIM-V-2026-01", curve_code="FI-SIM-2026-10")
    by_parts = [p for p in extract.policies if p.payout_parts is not None]
    assert len(by_parts) == 4 and sum(len(p.payout_parts) for p in by_parts) == 5  # Karin med två delar
    # Sparat och återläst utdrag har samma kontrollsumma, även med fälten per del
    saved = ValuationExtract.model_validate(extract.model_dump(mode="json"))
    assert saved == extract and extract_checksum(saved) == extract.checksum
    assert not {n.policy_id for n in extract.not_calculated} & {p.policy_id for p in by_parts}
    assert len(plans) == 5 and all(p.valuation_date == T for p in plans)

    # Facit ur planbesluten: ΣG_j på planen, livsvarig del med beslutat M som golv för 60 rättigheter
    plan_of = {owner[p.payout_part_id]: p for p in plans}
    for policy in by_parts:
        for part in policy.payout_parts:
            plan = plan_of[policy.policy_id, part.part_number]
            g = sum((x.guarantee for x in policy.guarantee_parts if x.payout_part == part.part_number), Decimal(0))
            assert abs(g - plan.guarantee_sek_per_month) < Decimal("1e-8")
            assert part.planned and part.schedule["first_right"] == "2026-12-01"
            if plan.form == "lifelong":
                assert part.floor == plan.m_sek and part.floor_rights == 60
            else:
                assert part.floor is None and part.floor_rights == 0
    assert computed.checks_passed, [c.as_dict() for c in computed.checks if not c.passed]
    assert {v.policy_id for v in computed.values} >= {p.policy_id for p in by_parts}
