"""Standardflödet på schema (B-064): varvet, stoppen, torrkörningen och motpartskalendern i SQLite.

Paket C:s premiemånad är facit: oktoberfilen för 45 000 och 60 000 kr ger fakturan 6 733,13 kr, en delbetalning
på 4 000 kr lämnar 2 733,13 kr och en påminnelse efter förfallodagen, och restbetalningen stänger den.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import pytest
from sqlalchemy import select

from models import (
    BankEvent,
    BaseAmount,
    Case,
    Employer,
    InsuredPerson,
    Invoice,
    PaymentAllocation,
    Policy,
    PolicyState,
    SalaryFile,
    SalaryReport,
)
from services import (
    AccessDeniedError,
    Actor,
    OperationContext,
    ProductRuleCatalog,
    ServiceLayer,
)
from services import standard_flow as sf
from services.operations import common
from services.operations.payments import bank_file_checksum
from services.operations.salary_files import file_checksum
from simulation.counterparties import load_payload
from simulation.counterparty_calendar import CounterpartyCalendar, deliver
from tests.conftest import add_retirement_benefit

pytestmark = pytest.mark.filterwarnings("ignore:Dialect sqlite:sqlalchemy.exc.SAWarning")

HUMAN = OperationContext(actor=Actor.human("karl"), reason="Handläggarens beslut i provet")
EMPLOYER, ACTIVE, SECOND = "5560000001", "198505151234", "197803031234"  # som i tests/test_invoices.py


def _person(s, employer, pnr, policy_number):
    person = InsuredPerson(
        personal_id_number=pnr, first_name="Test", last_name=pnr[-4:], employer_id=employer.id,
        employment_start_date=date(2020, 1, 1), monthly_salary_sek=Decimal(45000), employment_rate=Decimal(100),
        itp1_start_date=date(2020, 1, 1), status="active",
    )
    s.add(person)
    s.flush()
    policy = Policy(policy_number=policy_number, insured_person_id=person.id,
                    signed_date=date(2020, 1, 1), start_date=date(2020, 1, 1))
    s.add(policy)
    s.flush()
    add_retirement_benefit(s, policy.id, date(2020, 1, 1))
    s.add(PolicyState(policy_id=policy.id, state="premium_paying", valid_from=date(2020, 1, 1)))
    s.flush()


@pytest.fixture
def clock(monkeypatch):
    state = SimpleNamespace(today=date(2026, 11, 5))
    monkeypatch.setattr(common, "today", lambda: state.today)
    return state


@pytest.fixture
def db(insurance_db, clock):
    with insurance_db.session_factory() as s:
        employer = s.scalar(select(Employer).where(Employer.org_number == EMPLOYER))
        _person(s, employer, ACTIVE, "AL-000010")
        _person(s, employer, SECOND, "AL-000011")
        s.commit()
    return insurance_db


@pytest.fixture
def inbox(tmp_path):
    box = sf.Inbox(tmp_path / "inkorg")
    box.ensure()
    return box


def flow(db, inbox, **kw):
    return sf.StandardFlow(db.engine, inbox, run_id="SF-test", **kw)


def human(db, operation, data):
    service = ServiceLayer(session_factory=db.session_factory, rules=ProductRuleCatalog(today=common.today()))
    return service.execute(operation, HUMAN, data).output


def salary_payload(period: date, received: date, salaries: dict[str, str], ref: str | None = None) -> dict:
    ref = ref or f"LON-{period:%Y-%m}"
    rows = [{"personal_id_number": pnr, "period_month": period.isoformat(), "pensionable_salary_sek": amount,
             "kind": "new", "corrects_version": None} for pnr, amount in sorted(salaries.items())]
    return {"employer_org_number": EMPLOYER, "period_month": period.isoformat(), "file_reference": ref,
            "received_date": received.isoformat(), "rows": rows,
            "checksum": file_checksum(EMPLOYER, period, ref, received, rows)}


def drop(inbox, kind: str, name: str, payload: dict) -> Path:
    path = inbox.directory(kind) / name
    path.write_text(json.dumps({**payload, "_label": {"simulator": "test"}}), encoding="utf-8")
    return path


def bank_payload(ref: str, events: list[dict]) -> dict:
    return {"source_system": "bank-sim", "file_reference": ref, "events": events,
            "checksum": bank_file_checksum("bank-sim", ref, events)}


def cases(db, case_type=None):
    with db.session_factory() as s:
        query = select(Case).order_by(Case.case_number)
        if case_type:
            query = query.where(Case.case_type == case_type)
        return s.scalars(query).all()


def approve_by_hand(db, ref):
    view = human(db, "get_salary_file", {"employer_org_number": EMPLOYER, "file_reference": ref})
    human(db, "approve_salary_file", {"employer_org_number": EMPLOYER, "file_reference": ref,
                                      "expected_digest": view.review_digest})


OCTOBER, NOVEMBER, DECEMBER = date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1)
SALARIES = {ACTIVE: "45000", SECOND: "60000"}


class TestPolicy:
    def test_policyn_laddas_och_binds_med_hash(self):
        policy, digest = sf.StandardFlowPolicy.load()
        assert policy.policy_id == "standard-flow-v1" and len(digest) == 64
        assert policy.salary_approval.row_max_change == Decimal("0.20") and policy.salary_approval.sample_every == 10

    def test_dubbla_nycklar_stoppar(self, tmp_path):
        path = tmp_path / "p.yaml"
        path.write_text(sf.DEFAULT_POLICY.read_text(encoding="utf-8") + "policy_id: annan\n", encoding="utf-8")
        with pytest.raises(ValueError, match="Dubbla nycklar"):
            sf.StandardFlowPolicy.load(path)


class TestPaketC:
    def test_forsta_filen_gar_till_handlaggaren(self, db, inbox):
        path = drop(inbox, "salary", "lon.json", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
        report = flow(db, inbox).run()
        assert (report.salary_received, report.approved, report.waiting_review, report.invoices) == (1, 0, 1, 0)
        assert not path.exists() and (inbox.directory("salary") / "behandlade" / "lon.json").exists()
        [case] = cases(db, "salary_file_deviation")
        assert case.details["reason"] == "file_review" and case.created_by == "standard_flow:salary_approval"
        assert "ingen tidigare godkänd fil" in case.details["message"]
        assert ACTIVE not in case.details["message"]  # radnummer, aldrig personnummer
        again = flow(db, inbox).run()
        assert not again.anything and again.waiting_review == 1 and len(cases(db)) == 1

    def test_facit_faktura_delbetalning_paminnelse_och_rest(self, db, inbox, clock):
        drop(inbox, "salary", "lon.json", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
        flow(db, inbox).run()
        approve_by_hand(db, "LON-2026-10")

        clock.today = date(2026, 11, 25)
        report = flow(db, inbox).run()
        assert (report.invoices, report.reviews_closed) == (1, 1)
        assert cases(db, "salary_file_deviation")[0].status == "closed"  # granskningen har spelat ut
        with db.session_factory() as s:
            invoice = s.scalar(select(Invoice))
        assert invoice.total_sek == Decimal("6733.13")
        assert not flow(db, inbox).run().anything  # ingen ny faktura för samma underlag

        clock.today = date(2026, 11, 30)
        event = {"event_id": "BANK-1", "received_date": "2026-11-30", "amount_sek": "4000.00",
                 "payer_org_number": EMPLOYER, "reference": invoice.ocr_reference}
        drop(inbox, "bank", "bank1.json", bank_payload("BANK-20261130", [event]))
        assert flow(db, inbox).run().bank_events == 1

        clock.today = invoice.due_date
        assert flow(db, inbox).run().overdue_created == 0  # förfallodagen själv är inte för sent
        clock.today = date(2026, 12, 29)
        assert flow(db, inbox).run().overdue_created == 1
        [reminder] = cases(db, "payment_overdue")
        assert reminder.source_reference == invoice.invoice_number and reminder.status == "open"

        rest = {**event, "event_id": "BANK-2", "received_date": "2026-12-29", "amount_sek": "2733.13"}
        drop(inbox, "bank", "bank2.json", bank_payload("BANK-20261229", [rest]))
        report = flow(db, inbox).run()
        assert (report.bank_events, report.reminders_closed) == (1, 1)
        assert cases(db, "payment_overdue")[0].status == "closed"

    def test_godkand_historik_ger_automatiskt_godkannande_och_stickprov(self, db, inbox, clock):
        human(db, "import_salary_file", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
        approve_by_hand(db, "LON-2026-10")
        clock.today = date(2026, 12, 5)
        drop(inbox, "salary", "nov.json", salary_payload(NOVEMBER, date(2026, 12, 5), SALARIES))
        report = flow(db, inbox).run()
        assert (report.approved, report.samples, report.invoices) == (1, 1, 2)  # oktober och november
        with db.session_factory() as s:
            file = s.scalar(select(SalaryFile).where(SalaryFile.file_reference == "LON-2026-11"))
        assert file.status == "approved" and file.decided_by == sf.APPROVER
        assert "B-064" in file.decision_note and "standard-flow-v1@" in file.decision_note
        [sample] = [c for c in cases(db) if c.details.get("reason") == "sample"]
        assert sample.source_reference == f"stickprov:{EMPLOYER}:LON-2026-11"

        clock.today = date(2027, 1, 5)
        raised = {ACTIVE: "45000", SECOND: "75000"}  # +25 % på rad 1 (filen sorteras på personnummer)
        drop(inbox, "salary", "dec.json", salary_payload(DECEMBER, date(2027, 1, 5), raised))
        report = flow(db, inbox).run()
        assert (report.approved, report.waiting_review) == (0, 1)
        [review] = [c for c in cases(db) if c.details.get("reason") == "file_review"]
        assert "rad 1: lönen ändras 25,0 % mot 2026-11" in review.details["message"]

    def test_saknad_rad_stoppar_filen(self, db, inbox, clock):
        human(db, "import_salary_file", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
        approve_by_hand(db, "LON-2026-10")
        clock.today = date(2026, 12, 5)
        drop(inbox, "salary", "nov.json", salary_payload(NOVEMBER, date(2026, 12, 5), {ACTIVE: "45000"}))
        report = flow(db, inbox).run()
        assert report.approved == 0
        assert any("1 saknade rader" in c.details["message"] for c in cases(db, "salary_file_deviation"))


class TestStopp:
    def test_torrkorning_andrar_ingenting(self, db, inbox):
        path = drop(inbox, "salary", "lon.json", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
        report = flow(db, inbox).run(dry_run=True)
        assert report.dry_run and report.salary_received == 1 and report.cases["salary_file_deviation/file_review"] == 1
        assert path.exists()
        with db.session_factory() as s:
            assert s.scalars(select(SalaryFile)).all() == [] and s.scalars(select(Case)).all() == []

    def test_backup_bara_vid_effekt_i_databasen(self, db, inbox):
        taken = []
        flow(db, inbox).run(backup=lambda: taken.append(1) or Path("b"))
        assert taken == []
        drop(inbox, "salary", "lon.json", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
        report = flow(db, inbox).run(backup=lambda: taken.append(1) or Path("b"))
        assert taken == [1] and report.backup == "b"

    def test_trasig_fil_avvisas_med_arende(self, db, inbox):
        payload = {**salary_payload(OCTOBER, date(2026, 11, 5), SALARIES), "checksum": "0" * 64}
        drop(inbox, "salary", "trasig.json", payload)
        report = flow(db, inbox).run()
        assert report.files_rejected == 1
        assert (inbox.directory("salary") / "avvisade" / "trasig.json").exists()
        [case] = cases(db, "flow_exception")
        assert case.details["reason"] == "intake_error" and case.channel == "system"
        assert case.employer_id is not None

    def test_okand_avsandare_ger_arende_utan_arbetsgivare(self, db, inbox):
        (inbox.directory("bank") / "skrap.json").write_text("[1, 2]", encoding="utf-8")
        flow(db, inbox).run()
        [case] = cases(db, "flow_exception")
        assert case.employer_id is None and case.insured_person_id is None

    def test_tekniskt_fel_stoppar_varvet(self, db, inbox, monkeypatch):
        def boom(self):
            raise RuntimeError("anslutningen bröts")

        monkeypatch.setattr(sf._Pass, "overdue", boom)
        with pytest.raises(RuntimeError):
            flow(db, inbox).run()

    def test_avstangt_steg_kors_inte(self, db, inbox):
        policy, _ = sf.StandardFlowPolicy.load()
        off = policy.model_copy(update={"steps": policy.steps.model_copy(update={"salary_intake": False})})
        drop(inbox, "salary", "lon.json", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
        assert flow(db, inbox, policy=off).run().salary_received == 0

    def test_manadsstangningen_hoppas_over_utan_journal(self, db, inbox):
        assert flow(db, inbox).run().month_close == "ej aktuell"


class TestStoppArenden:
    DATA: ClassVar[dict] = {"case_type": "flow_exception", "reason": "intake_error", "source_reference": "inkorg:x",
            "fingerprint": "a" * 64, "message": "Fel i filen"}

    def ctx(self, actor):
        return OperationContext(actor=actor, reason="Standardflödets prov")

    def call(self, db, data, actor=None):
        service = ServiceLayer(session_factory=db.session_factory, rules=ProductRuleCatalog(today=common.today()))
        return service.execute("record_flow_case", self.ctx(actor or Actor.system("standard_flow:test")), data).output

    def test_ett_arende_per_objekt_och_underlag(self, db):
        first = self.call(db, self.DATA)
        assert first.action == "created"
        assert self.call(db, self.DATA).action == "unchanged"
        assert self.call(db, {**self.DATA, "fingerprint": "b" * 64}).action == "updated"
        human(db, "close_case", {"case_number": first.case_number, "outcome": "no_action",
                                 "closing_note": "Granskat"})
        assert self.call(db, {**self.DATA, "fingerprint": "b" * 64}).action == "unchanged"  # redan sett
        assert self.call(db, {**self.DATA, "fingerprint": "c" * 64}).action == "created"

    def test_agent_nekas(self, db):
        with pytest.raises(AccessDeniedError):
            self.call(db, self.DATA, actor=Actor.agent("case_worker"))

    def test_skal_maste_passa_typen(self, db):
        from services import InvalidInputError

        with pytest.raises(InvalidInputError):
            self.call(db, {**self.DATA, "reason": "sample"})


class TestMotpartskalendern:
    def test_levererar_lonefil_en_gang_och_facit_utanfor_inkorgen(self, db, inbox, tmp_path):
        calendar = CounterpartyCalendar.model_validate({
            "schema_version": 1, "seed": 7,
            "employers": {EMPLOYER: {"salary_day": 25, "first_period": "2026-10-01"}}})
        facit = tmp_path / "facit"
        with db.session_factory() as s:
            assert deliver(s, inbox, facit, date(2026, 11, 24), calendar) == []
            [salary] = deliver(s, inbox, facit, date(2026, 11, 25), calendar)
            assert deliver(s, inbox, facit, date(2026, 11, 26), calendar) == []  # redan i inkorgen
        assert salary.kind == "salary" and salary.path.parent == inbox.directory("salary")
        assert list(facit.rglob("*.facit.json")) and not list(inbox.root.rglob("*.facit.json"))
        assert inbox.pending("salary") == [salary.path]

    def test_standardkalendern_laddas(self):
        calendar = CounterpartyCalendar.load()
        assert calendar.schema_version == 1 and calendar.seed == 64
        assert set(calendar.employers) == {"5553972661", "5507466372"}
        for entry in calendar.employers.values():
            assert (entry.salary_day, entry.period_lag_months, entry.first_period) == (8, 1, DECEMBER)
            assert (entry.payment.kind, entry.payment.days_after_invoice) == ("on_time", 5)
            assert entry.salary.scenario().missing == entry.salary.scenario().zero == 0

    def test_version_1_s64_tva_arbetsgivare_och_nya_perioder(self, db, inbox, tmp_path):
        calendar = CounterpartyCalendar.load()
        facit = tmp_path / "facit"
        checksums = {
            "SIM1-5507466372-202612-S64": "5c68e571b6c8e3278c143757e8ac8b7f1c19d9a00e81ac94f3700258871a6092",
            "SIM1-5553972661-202612-S64": "4b265567176aa96534ef5d6a3e89f8112ae49a35677371ac8b081be44c2300d0",
            "SIM1-5507466372-202701-S64": "284c5f2242f70efd05b1a912417d1a4bcf8a095c347bc883f7796b7a1a38684c",
            "SIM1-5553972661-202701-S64": "aaa7c4a6b997fc96b6193f344ffa4194541654b0aa01b4c23b3b6758123bccec",
        }
        with db.session_factory() as s:
            for org, pnr, policy in (
                ("5553972661", "198403031234", "AL-000012"),
                ("5507466372", "197402021234", "AL-000013"),
            ):
                employer = Employer(org_number=org, name="Provarbetsgivare", affiliation_date=date(2020, 1, 1))
                s.add(employer)
                s.flush()
                _person(s, employer, pnr, policy)
            s.commit()
        with db.session_factory() as s:
            assert deliver(s, inbox, facit, date(2027, 1, 7), calendar) == []
            january = deliver(s, inbox, facit, date(2027, 1, 8), calendar)
            assert [d.reference for d in january] == ["SIM1-5507466372-202612-S64", "SIM1-5553972661-202612-S64"]
            for d in january:
                payload = load_payload(d.path)
                assert (payload["period_month"], payload["received_date"], len(payload["rows"])) == (
                    "2026-12-01", "2027-01-08", 1)
            assert deliver(s, inbox, facit, date(2027, 1, 9), calendar) == []
            february = deliver(s, inbox, facit, date(2027, 2, 8), calendar)
            assert [d.reference for d in february] == ["SIM1-5507466372-202701-S64", "SIM1-5553972661-202701-S64"]
            assert all(load_payload(d.path)["period_month"] == "2027-01-01" for d in february)
            assert {d.reference: load_payload(d.path)["checksum"] for d in january + february} == checksums
        assert len(list(facit.rglob("*.facit.json"))) == 4
        assert not list(inbox.root.rglob("*.facit.json"))

    def test_bankfiler_hamtar_inte_perioder_fore_for_forsta_period(self, db, inbox, clock, tmp_path):
        human(db, "import_salary_file", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
        approve_by_hand(db, "LON-2026-10")
        human(db, "create_invoice", {"employer_org_number": EMPLOYER, "period_month": OCTOBER})
        clock.today = date(2026, 12, 5)
        human(db, "import_salary_file", salary_payload(NOVEMBER, clock.today, SALARIES))
        approve_by_hand(db, "LON-2026-11")
        human(db, "create_invoice", {"employer_org_number": EMPLOYER, "period_month": NOVEMBER})
        calendar = CounterpartyCalendar.model_validate({
            "schema_version": 1, "seed": 64,
            "employers": {EMPLOYER: {"salary_day": 8, "first_period": "2026-11-01"}},
        })
        with db.session_factory() as s:
            [bank] = deliver(s, inbox, tmp_path / "facit", date(2026, 12, 10), calendar)
        assert bank.kind == "bank" and "P202611" in bank.reference
        assert len(load_payload(bank.path)["events"]) == 1

    def test_fakturor_och_inbetalningar_foljer_nya_kalendern(self, db, inbox, clock, tmp_path):
        calendar = CounterpartyCalendar.model_validate({
            "schema_version": 1, "seed": 64,
            "employers": {EMPLOYER: {"salary_day": 8, "first_period": "2026-12-01"}},
        })
        with db.session_factory() as s:
            s.add(BaseAmount(year=2027, income_base_amount_sek=Decimal("85000")))
            s.commit()
        for period, invoice_day, due, payment_day in (
            (DECEMBER, date(2027, 1, 8), date(2027, 2, 8), date(2027, 1, 13)),
            (date(2027, 1, 1), date(2027, 2, 8), date(2027, 3, 10), date(2027, 2, 15)),
        ):
            clock.today = invoice_day
            human(db, "import_salary_file", salary_payload(period, invoice_day, SALARIES))
            approve_by_hand(db, f"LON-{period:%Y-%m}")
            human(db, "create_invoice", {"employer_org_number": EMPLOYER, "period_month": period})
            with db.session_factory() as s:
                invoice = s.scalar(select(Invoice).where(Invoice.period_month == period))
                assert (invoice.invoice_date, invoice.due_date) == (invoice_day, due)
                assert deliver(s, inbox, tmp_path / "facit", payment_day.replace(day=payment_day.day - 1), calendar) == []
                [bank] = deliver(s, inbox, tmp_path / "facit", payment_day, calendar)
            payload = load_payload(bank.path)
            assert bank.kind == "bank" and [e["received_date"] for e in payload["events"]] == [payment_day.isoformat()]
            clock.today = payment_day
            human(db, "import_bank_file", payload)
        with db.session_factory() as s:
            assert sorted(s.scalars(select(BankEvent.received_date)).all()) == [date(2027, 1, 13), date(2027, 2, 15)]
            assert len(s.scalars(select(PaymentAllocation)).all()) == 4


def test_salary_report_finns_for_historiken(db):
    """Filgranskningen jämför mot personens förra registrerade månad i salary_reports."""
    human(db, "import_salary_file", salary_payload(OCTOBER, date(2026, 11, 5), SALARIES))
    approve_by_hand(db, "LON-2026-10")
    with db.session_factory() as s:
        assert len(s.scalars(select(SalaryReport)).all()) == 2

# Sekvensens subprocessgräns provas utan anslutning till Lakebase.
def test_sf10_sekvens_isolerad_och_saker(tmp_path):
    import json
    import sqlite3
    from scripts.operations.run_daily_sequence import run_sequence

    scripts = {
        "leverans": "scripts/simulation/deliver_counterparty_files.py",
        "torrkörning": "scripts/operations/run_standard_flow.py",
        "arbetare": "scripts/agents/run_case_worker.py",
    }
    stub = """import sqlite3, sys
from pathlib import Path
root = Path(__file__).resolve().parents[2]
stage = STAGE
mode = (root / "mode").read_text()
assert sys.argv[1:3] == ["--db", "demo"]
print("private_canary_password", file=sys.stderr)
print("private_canary_password")
with sqlite3.connect(root / "test.db") as db:
    db.execute("insert into calls values (?)", (stage,))
if stage == "leverans":
    if mode == "delivery_failure":
        sys.exit(2)
    if mode == "paused":
        print("Standardflödet är pausat")
    else:
        folder = root / "inkorg"
        folder.mkdir(exist_ok=True)
        path = folder / "file.json"
        if not path.exists():
            path.write_text("{}")
        print("Motpartskalendern 2026-12-30: levererat lönefiler 1, bankfiler 0.")
elif stage == "torrkörning":
    assert "--dry-run" in sys.argv and "--once" in sys.argv
    if mode == "flow_failure":
        sys.exit(3)
    if mode == "paused":
        print("Standardflödet är pausat")
    else:
        db = sqlite3.connect(root / "test.db")
        db.execute("insert into effects values (1)")
        db.rollback()
        db.close()
        print("Standardflöde SF-20261230-130656 (torrkörning, standard-flow-v1@667629ec8ac1, affärsdag 2026-12-30):")
else:
    assert "--once" in sys.argv
    if mode == "worker_tick_failure":
        print("Ärendearbetaren stoppades vid köbearbetning. Kontrollera schema och uppdragsstatus.")
        sys.exit(1)
    if mode == "worker_followup_failure":
        print("Ärendearbetaren stoppades vid uppföljning. Kontrollera schema och uppdragsstatus.")
        sys.exit(1)
    if mode == "worker_unknown_failure":
        sys.exit(1)
    print("Behandlade köposter: 0. Uppföljning: inga.")
"""
    for stage, name in scripts.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(stub.replace("STAGE", repr(stage)), encoding="utf-8")
    with sqlite3.connect(tmp_path / "test.db") as db:
        db.executescript("create table calls (stage text); create table effects (value integer);")

    for mode, expected_code, expected in (
        ("normal", 0, ["leverans", "torrkörning", "arbetare"]),
        ("normal", 0, ["leverans", "torrkörning", "arbetare"]),
        ("flow_failure", 1, ["leverans", "torrkörning", "arbetare"]),
        ("delivery_failure", 1, ["leverans", "arbetare"]),
        ("paused", 0, ["leverans", "torrkörning", "arbetare"]),
        ("worker_tick_failure", 1, ["leverans", "torrkörning", "arbetare"]),
        ("worker_followup_failure", 1, ["leverans", "torrkörning", "arbetare"]),
        ("worker_unknown_failure", 1, ["leverans", "torrkörning", "arbetare"]),
    ):
        (tmp_path / "mode").write_text(mode)
        with sqlite3.connect(tmp_path / "test.db") as db:
            db.execute("delete from calls")
        assert run_sequence(tmp_path, "demo") == expected_code
        with sqlite3.connect(tmp_path / "test.db") as db:
            assert [r[0] for r in db.execute("select stage from calls order by rowid")] == expected
            assert db.execute("select count(*) from effects").fetchone()[0] == 0
    assert len(list((tmp_path / "inkorg").iterdir())) == 1
    logs = list((tmp_path / "logs" / "sf10").glob("*/*.json"))
    assert len(logs) == 24
    worker_errors = [json.loads(p.read_text(encoding="utf-8")).get("error_step")
                     for p in logs if p.name == "arbetare.json"]
    assert sorted(x for x in worker_errors if x) == sorted(["köbearbetning", "uppföljning", "okänt steg"])
    for log in logs:
        content = log.read_text(encoding="utf-8")
        assert "private_canary" not in content
        json.loads(content)


def test_sf10_sekvens_spärrar_överlapp(tmp_path):
    from scripts.operations.run_daily_sequence import SequenceBusy, run_sequence, sequence_lock

    with sequence_lock(tmp_path / "drift" / "sf10-sequence.lock"):
        with pytest.raises(SequenceBusy):
            run_sequence(tmp_path, "demo", execute=lambda _: pytest.fail("Startade trots lås"))
