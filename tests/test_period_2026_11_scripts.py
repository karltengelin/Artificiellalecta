"""Paket A period 2026-11: körskripten i `scripts/simulation/period_2026_11/` (B-046, Karls val P1–P5 2026-11-29).

Provet bygger ett läge som Lakebase efter oktober på ett litet bestånd: två arbetsgivare, där den ena (som
TeknikNorden) också har de 35 med fribrev från paket B steg 9. Oktober körs som i Lakebase: SvenskIndustries
saknade rad och sena faktura INV-000003, delbetalningen av INV-000001 och TeknikNordens dubbelbetalning på
avstämningskontot. Läget efter oktober (resterna, avstämningskontot, CASE-numret och novembers allokeringar)
läses ur provets databas och sätts i skriptens `common`, i stället för Lakebase-värdena.

Sedan körs skripten i Lakebase-ordningen med simulerad dag (`--as-of`): granskning, stopp före spärrdatumet,
stopp utan backup eller med fel summa, skarp körning, samma körning igen utan ny effekt och `verify.py` efter
varje punkt. Samma kedja körs mot en isolerad Postgres (`svc_test`) när den finns.
"""

from __future__ import annotations

import importlib.util
import json
import runpy
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url

from models import (
    Base,
    BaseAmount,
    Case,
    Employer,
    InsuredPerson,
    Invoice,
    OperationEventRecord,
    Policy,
    PolicyState,
)
from models.bank import BankEvent, PaymentAllocation
from services import (
    Actor,
    OperationContext,
    ProductRuleCatalog,
    ServiceLayer,
    parameters,
)
from services import valuation_bases as vb
from services.db import session_factory_for
from services.operations.common import business_day
from simulation import pension_population as pop
from simulation.counterparties import (
    PaymentBehaviour,
    SalaryScenario,
    bank_file,
    salary_file,
)
from tests.conftest import add_retirement_benefit
from tests.test_services_postgres import TEST_URL, isolated_schema

pytestmark = pytest.mark.filterwarnings("ignore:Dialect sqlite:sqlalchemy.exc.SAWarning")

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "simulation" / "period_2026_11"
TEKNIK, SVENSK = "5560000011", "5560000022"  # TeknikNorden först: de 35 läggs hos första ITP-arbetsgivaren
OCTOBER = date(2026, 10, 1)
CTX = OperationContext(actor=Actor.human("karl"), reason="Provets oktober")
PEOPLE = {
    SVENSK: [("198505151234", 45000), ("197803031234", 60000), ("198201011234", 45000), ("199002021234", 38000),
             ("196011151234", 41000)],  # fyller 66 i november: premie 0 (fall 18)
    TEKNIK: [("198812121234", 52000), ("197707071234", 47000), ("196012101234", 50000)],  # fyller 66 i december
}


def call(engine, day, operation, data):
    service = ServiceLayer(session_factory=session_factory_for(engine), rules=ProductRuleCatalog(today=day))
    with business_day(day):
        return service.execute(operation, CTX, data).output


def build(engine) -> SimpleNamespace:
    """Beståndet och oktober som i Lakebase. Svarar med läget efter oktober."""
    Base.metadata.create_all(engine)
    factory = session_factory_for(engine)
    with factory() as s:
        parameters.add_missing_defaults(s)
        vb.add_missing_defaults(s)
        s.add_all([BaseAmount(year=2023, income_base_amount_sek=Decimal(74300)),
                   BaseAmount(year=2026, income_base_amount_sek=Decimal(83400))])
        number = 0
        for org, people in PEOPLE.items():
            employer = Employer(org_number=org, name=f"Bolag {org}", affiliation_date=date(2010, 1, 1),
                                collective_agreement="ITP")
            s.add(employer)
            s.flush()
            for pnr, salary in people:
                number += 1
                person = InsuredPerson(
                    personal_id_number=pnr, first_name="Test", last_name=pnr[-4:], employer_id=employer.id,
                    employment_start_date=date(2015, 1, 1), monthly_salary_sek=Decimal(salary),
                    employment_rate=Decimal(100), itp1_start_date=date(2015, 1, 1), status="active")
                s.add(person)
                s.flush()
                policy = Policy(policy_number=f"AL-0002{number:02d}", insured_person_id=person.id,
                                signed_date=date(2015, 1, 1), start_date=date(2015, 1, 1))
                s.add(policy)
                s.flush()
                add_retirement_benefit(s, policy.id, date(2015, 1, 1))
                s.add(PolicyState(policy_id=policy.id, state="premium_paying", valid_from=date(2015, 1, 1)))
        s.commit()
    with factory() as s:
        review = pop.plan_population(s).summary()
        assert review["employer_org_number"] == TEKNIK
    with factory() as s, s.begin():
        assert pop.add_population(s, review["review_checksum"])[1]

    # Oktober: filer och fakturor 2026-11-08 (SvenskIndustries med en saknad rad), bank och sen fil 2026-11-14
    intake = date(2026, 11, 8)
    for org, scenario in ((SVENSK, SalaryScenario(missing=1)), (TEKNIK, SalaryScenario())):
        with factory() as s:
            sim = salary_file(s, org, OCTOBER, received_date=intake, seed=2026, scenario=scenario)
        view = call(engine, intake, "import_salary_file", sim.payload)
        call(engine, intake, "approve_salary_file", {"employer_org_number": org, "file_reference": sim.reference,
                                                     "expected_digest": view.review_digest})
    for org in (SVENSK, TEKNIK):
        call(engine, intake, "create_invoice", {"employer_org_number": org, "period_month": OCTOBER.isoformat()})
    bank_day = date(2026, 11, 14)
    with factory() as s:
        sim = bank_file(s, OCTOBER, {SVENSK: PaymentBehaviour(kind="partial", days_after_invoice=1),
                                     TEKNIK: PaymentBehaviour(kind="twice", days_after_invoice=1)},
                        as_of=bank_day, seed=2026)
    call(engine, bank_day, "import_bank_file", sim.payload)
    with factory() as s:
        late = salary_file(s, SVENSK, OCTOBER, received_date=bank_day, seed=2026, scenario=SalaryScenario(),
                           file_reference=f"SIM1-{SVENSK}-202610-S2026-K1")
    view = call(engine, bank_day, "import_salary_file", late.payload)
    call(engine, bank_day, "approve_salary_file", {"employer_org_number": SVENSK, "file_reference": late.reference,
                                                   "expected_digest": view.review_digest})
    call(engine, bank_day, "create_invoice", {"employer_org_number": SVENSK, "period_month": OCTOBER.isoformat()})

    with factory() as s:
        invoices = {i.invoice_number: i for i in s.scalars(select(Invoice))}
        assert set(invoices) == {"INV-000001", "INV-000002", "INV-000003"}
        paid = dict(s.execute(select(PaymentAllocation.invoice_id, func.sum(PaymentAllocation.amount_sek))
                              .where(PaymentAllocation.kind == "invoice_line")
                              .group_by(PaymentAllocation.invoice_id)).all())
        open_ = {n: (i.total_sek - Decimal(paid.get(i.id, 0))).quantize(Decimal("0.01"))
                 for n, i in invoices.items()}
        suspense = s.scalar(select(func.sum(PaymentAllocation.amount_sek)).where(PaymentAllocation.kind == "suspense"))
        [unmatched] = s.scalars(select(Case).where(Case.case_type == "payment_unmatched"))
        november = s.scalar(select(func.sum(PaymentAllocation.amount_sek)).where(PaymentAllocation.kind == "invoice_line"))
    assert open_["INV-000002"] == 0 and open_["INV-000001"] > 0
    assert invoices["INV-000001"].due_date == date(2026, 12, 8) and invoices["INV-000003"].due_date == date(2026, 12, 14)
    return SimpleNamespace(engine=engine, october_open={"INV-000001": open_["INV-000001"],
                                                        "INV-000003": open_["INV-000003"]},
                           suspense=Decimal(suspense).quantize(Decimal("0.01")), case=unmatched.case_number,
                           november=Decimal(november).quantize(Decimal("0.01")))


@pytest.fixture
def scripts(tmp_path, monkeypatch):
    """Kör skripten i processen mot provets databas, med loggarna i tmp_path och provets läge efter oktober."""
    spec = importlib.util.spec_from_file_location("common", SCRIPTS / "common.py")
    common = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "common", common)
    spec.loader.exec_module(common)
    backup = tmp_path / "backup"
    backup.mkdir()
    (backup / "manifest.json").write_text("{}", encoding="utf-8")

    def setup(db) -> None:
        monkeypatch.setattr(common, "OUT", tmp_path)
        monkeypatch.setattr(common, "engine", lambda: db.engine)
        monkeypatch.setattr(common, "EMPLOYERS", {SVENSK: "SvenskIndustries (prov)", TEKNIK: "TeknikNorden (prov)"})
        monkeypatch.setattr(common, "LATE_PAYER", SVENSK)
        monkeypatch.setattr(common, "OCTOBER_OPEN", db.october_open)
        monkeypatch.setattr(common, "SUSPENSE_CASE", db.case)
        monkeypatch.setattr(common, "SUSPENSE_SEK", db.suspense)
        monkeypatch.setattr(common, "NOVEMBER_ALLOCATED", db.november)

    def run(name: str, *argv: str) -> int:
        monkeypatch.setattr(sys, "argv", [name, *argv])
        try:
            runpy.run_path(str(SCRIPTS / name), run_name="__main__")
        except SystemExit as stop:
            return stop.code if isinstance(stop.code, int) or stop.code is None else str(stop.code)
        return 0

    def preview(stem: str) -> dict:
        return json.loads((tmp_path / f"{stem}_{common.engine().dialect.name}.json").read_text(encoding="utf-8"))

    def point(name: str, day: str, stem: str, *, executor: str | None = None) -> dict:
        """Granskning och skarp körning med granskningens summa."""
        assert run(name, "--as-of", day) in (0, None)
        review = preview(stem)
        attribution = ("--executor", executor) if executor else ()
        assert run(name, "--as-of", day, "--apply", "--backup", str(backup), "--reviewed-checksum",
                   review["review_checksum"], *attribution) in (0, None)
        return review

    return SimpleNamespace(common=common, setup=setup, run=run, preview=preview, point=point, backup=backup)


def chain(db, scripts) -> None:
    scripts.setup(db)
    run, point, preview = scripts.run, scripts.point, scripts.preview
    fribrev = {m.personal_id_number for m in pop.MEMBERS}

    # Punkt 1: spärrdatum, backup och summa stoppar; sedan intag och fakturering 2026-12-08
    assert "tidigast 2026-12-08" in str(run("intake_and_invoicing.py", "--as-of", "2026-12-07"))
    assert run("intake_and_invoicing.py", "--as-of", "2026-12-08") in (0, None)
    review = preview("intake_preview")
    assert not review["problems"], review["problems"]
    assert {o: e["fribrev_at_employer"] for o, e in review["employers"].items()} == {SVENSK: 0, TEKNIK: 35}
    assert all(not e["fribrev_in_file"] for e in review["employers"].values())
    assert review["employers"][SVENSK]["rows"] == len(PEOPLE[SVENSK])
    assert review["employers"][TEKNIK]["rows"] == len(PEOPLE[TEKNIK])
    assert review["employers"][SVENSK]["premium_zero_66"] == ["196011151234"]
    assert review["employers"][TEKNIK]["turns_66_in_december"] == ["196012101234"]
    assert review["employers"][SVENSK]["expected_due_date"] == "2027-01-07"
    assert "--backup" in str(run("intake_and_invoicing.py", "--as-of", "2026-12-08", "--apply"))
    assert "granska igen" in str(run("intake_and_invoicing.py", "--as-of", "2026-12-08", "--apply", "--backup",
                                     str(scripts.backup), "--reviewed-checksum", "fel"))
    point("intake_and_invoicing.py", "2026-12-08", "intake_preview")
    assert run("intake_and_invoicing.py", "--as-of", "2026-12-08") in (0, None)  # redan körd: ingen ny effekt
    assert preview("intake_preview")["already_done"] == [SVENSK, TEKNIK]
    assert run("verify.py", "--phase", "intake", "--as-of", "2026-12-08") in (0, None)
    with db.engine.connect() as conn:
        pnrs = set(conn.execute(select(InsuredPerson.personal_id_number).join(
            Policy, Policy.insured_person_id == InsuredPerson.id)).scalars())
    assert fribrev <= pnrs

    # Punkt 2 och 3: bevakningen 2026-12-09 och 2026-12-15
    assert "tidigast 2026-12-09" in str(run("check_overdue.py", "--as-of", "2026-12-08"))
    first = point("check_overdue.py", "2026-12-09", "check_overdue_preview_20261209")
    assert [(p["invoice"], p["action"]) for p in first["overdue"]] == [("INV-000001", "created")]
    assert run("check_overdue.py", "--as-of", "2026-12-09") in (0, None)  # samma dag igen: inget nytt
    assert [p["action"] for p in preview("check_overdue_preview_20261209")["overdue"]] == ["none"]
    assert run("verify.py", "--phase", "overdue", "--as-of", "2026-12-09") in (0, None)
    second = point("check_overdue.py", "2026-12-15", "check_overdue_preview_20261215", executor="codex")
    assert [(p["invoice"], p["action"]) for p in second["overdue"]] == [("INV-000001", "none"),
                                                                       ("INV-000003", "created")]
    with db.engine.connect() as conn:
        reasons = conn.scalars(select(OperationEventRecord.reason).where(
            OperationEventRecord.operation == "check_overdue_invoices")).all()
        assert len(reasons) == 2
        assert sum("Utförare är Codex." in reason for reason in reasons) == 1
        assert all("Claude" not in reason for reason in reasons)
    assert run("verify.py", "--phase", "overdue", "--as-of", "2026-12-15") in (0, None)

    # Punkt 4: bankdelen 2026-12-16
    assert "tidigast 2026-12-16" in str(run("bank_payments.py", "--as-of", "2026-12-15"))
    bank = point("bank_payments.py", "2026-12-16", "bank_preview")
    assert sorted((e["received_date"], e["amount_sek"]) for e in bank["events"]) == sorted(
        [("2026-12-09", e["invoice"]["total_sek"]) for e in scripts.preview("intake")["employers"].values()]
        + [("2026-12-10", str(db.october_open["INV-000001"])), ("2026-12-16", str(db.october_open["INV-000003"]))])
    assert run("bank_payments.py", "--as-of", "2026-12-16") in (0, None)
    assert preview("bank_preview")["already_done"]
    assert run("verify.py", "--phase", "bank", "--as-of", "2026-12-16") in (0, None)
    result = preview("verify_bank")
    assert result["passed"] == result["total"], [c for c in result["checks"] if not c["ok"]]
    with db.engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(BankEvent)) == 3 + 4  # oktober 3, december 4


def test_kedjan(tmp_path, scripts):
    engine = create_engine(f"sqlite:///{tmp_path / 'period.db'}", connect_args={"check_same_thread": False})
    try:
        chain(build(engine), scripts)
    finally:
        engine.dispose()


def test_verify_faller_nar_oktobers_lage_inte_stammer(tmp_path, scripts):
    """Ett annat läge än det väntade efter oktober stoppar granskningen (Lakebase-värdena i common)."""
    engine = create_engine(f"sqlite:///{tmp_path / 'period.db'}", connect_args={"check_same_thread": False})
    try:
        db = build(engine)
        scripts.setup(db)
        scripts.common.SUSPENSE_SEK = db.suspense + 1
        stop = scripts.run("intake_and_invoicing.py", "--as-of", "2026-12-08")
        assert "avstämningskontot" in str(stop)
        assert not scripts.preview("intake_preview")["employers"] or scripts.preview("intake_preview")["problems"]
    finally:
        engine.dispose()


def test_simulerad_dag_godtas_inte_i_lakebase(scripts, monkeypatch):
    url = "postgresql://app@lakebase.example/databricks_postgres"
    lakebase = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"), url=make_url(url))
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("SERVICES_TEST_POSTGRES_URL", raising=False)
    assert not scripts.common.simulated_day_allowed(lakebase)
    monkeypatch.setenv("SERVICES_TEST_POSTGRES_URL", url)  # samma som DATABASE_URL: aldrig tillåtet
    assert not scripts.common.simulated_day_allowed(lakebase)
    monkeypatch.setenv("DATABASE_URL", "postgresql://app@annan.example/databricks_postgres")
    assert scripts.common.simulated_day_allowed(lakebase)
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises(SystemExit, match="aldrig i Lakebase"):
        scripts.common.business_day(lakebase, date(2026, 12, 8), date(2026, 12, 8))
    with pytest.raises(SystemExit, match="tidigast 2026-12-08"):
        scripts.common.business_day(create_engine("sqlite://"), date(2026, 12, 7), date(2026, 12, 8))


def test_utförare_anges_uttryckligen_och_utan_felaktig_standard(scripts):
    reason = scripts.common.operation_reason
    assert "Codex" not in reason() and "Claude" not in reason()
    assert reason("codex").endswith("Utförare är Codex.")
    assert reason("claude").endswith("Utförare är Claude.")
    with pytest.raises(ValueError, match="Okänd utförare"):
        reason("annan")


def test_kedjan_mot_postgres(scripts):
    if not TEST_URL:
        pytest.skip("SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")
    with isolated_schema() as schema:
        chain(build(schema.engine), scripts)
