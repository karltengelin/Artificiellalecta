"""Standardflödet: paket A:s kedja och en förberedd månadsstängning i betrodd kod (B-064).

Ett *varv* kör stegen i policyns ordning genom tjänstelagret, som systemaktören `standard_flow:<steg>`:

1. `salary_intake` – löneunderlagsfiler ur inkorgen till `import_salary_file`;
2. `salary_approval` – `approve_salary_file` när filen klarar gränserna (`file_problems`), annars ett ärende;
3. `invoicing` – `create_invoice` för godkända filers premieperiod med öppet premieunderlag;
4. `bank_intake` – bankfiler ur inkorgen till `import_bank_file`;
5. `overdue` – `check_overdue_invoices`;
6. `close_paid_reminders` – stänger `payment_overdue` när fakturan är betald;
7. `month_close_preparation` – `prepare_month_close` för första öppna månaden och ett ärende till operatören.
   Stängningen (`close_policy_month`) är mänsklig och nekar systemaktören.

Bankfilen läses före bevakningen, så att en faktura som betalas samma dag inte får en påminnelse.

**Stopp.** Ett affärsstopp (`BlockedError`, `ConflictError`, `NotFoundError`, `InvalidInputError`) gäller bara
objektet och blir ett ärende genom `record_flow_case`. Alla andra fel stoppar varvet. Ett objekt med öppet
stoppärende prövas inte igen; har ett stängt ärende haft samma underlag skapas inget nytt.

**Torrkörning och skarp körning.** Varje varv börjar med en torrkörning: samma steg i en yttre transaktion som
rullas tillbaka, med varje tjänsteanrop som savepoint, och utan att flytta filer. Har torrkörningen en effekt i
databasen tas backup innan den skarpa körningen. Hela varvet håller ett lås (`LOCK`) så att två varv, eller ett
varv och ett manuellt körskript som tar samma lås, aldrig skriver samtidigt.

Inga agentbefogenheter ändras. Ingen modell anropas.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, ClassVar

import yaml
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from models import (
    Case,
    Employer,
    InsuredPerson,
    Invoice,
    Policy,
    PolicyState,
    SalaryFile,
    SalaryReport,
)
from services import capital_ledger as cl
from services.contract import Actor, OperationContext
from services.db import session_factory_for
from services.errors import (
    BlockedError,
    ConflictError,
    InvalidInputError,
    NotFoundError,
    ServiceError,
)
from services.operations import common
from services.operations.invoices import _chains, _open_amount
from services.operations.premium_basis import FIRST_OPERATIVE_PERIOD
from services.rules import ProductRuleCatalog
from services.service import ServiceLayer
from services.valuation_extract import month_end
from skills.calculation.actuarial_annuity import first_month_after

DEFAULT_POLICY = Path(__file__).with_name("standard_flow_policy.yaml")
DECISION = "B-064"
ACTOR_PREFIX = "standard_flow"
#: Aktören på ett automatiskt filgodkännande (beslutsförslaget §4.5)
APPROVER = f"{ACTOR_PREFIX}:salary_file"
#: Postgres-låset för hela varvet (pg_try_advisory_lock); manuella körskript kan ta samma lås
LOCK = (6064, 1)
#: Affärsstopp: gäller objektet och blir ett ärende. Allt annat stoppar varvet.
BUSINESS_ERRORS = (BlockedError, ConflictError, NotFoundError, InvalidInputError)
STEPS = ("salary_intake", "salary_approval", "invoicing", "bank_intake", "overdue", "close_paid_reminders",
         "month_close_preparation")


# --- policy ------------------------------------------------------------------------------------------


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Steps(_Strict):
    salary_intake: bool
    salary_approval: bool
    invoicing: bool
    bank_intake: bool
    overdue: bool
    close_paid_reminders: bool
    month_close_preparation: bool


class ApprovalLimits(_Strict):
    row_max_change: Decimal = Field(ge=0, le=1)
    file_max_change: Decimal = Field(ge=0, le=1)
    sample_every: int = Field(ge=1, le=100)


class StandardFlowPolicy(_Strict):
    schema_version: int = Field(ge=1, le=1)
    policy_id: str = Field(min_length=1)
    steps: Steps
    salary_approval: ApprovalLimits

    @classmethod
    def load(cls, path: Path = DEFAULT_POLICY) -> tuple[StandardFlowPolicy, str]:
        """Policyn och SHA-256 över filens bytes. Dubbla nycklar stoppar, som i ärendepolicyn."""
        raw = path.read_bytes()

        class Loader(yaml.SafeLoader):
            pass

        def mapping(loader, node):
            result = {}
            for key, value in node.value:
                name = loader.construct_object(key)
                if name in result:
                    raise ValueError("Dubbla nycklar i standardflödets policy")
                result[name] = loader.construct_object(value, deep=True)
            return result

        Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
        return cls.model_validate(yaml.load(raw, Loader=Loader)), hashlib.sha256(raw).hexdigest()


# --- inkorgen ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Inbox:
    """Inkorgen i huvudkatalogen (SF3): `lonefiler/` och `bankfiler/`, var och en med `behandlade/` och `avvisade/`.

    En fil flyttas till `behandlade/` först efter kvitto, så att ett avbrutet varv läser in den igen och får
    `already_received`. Facit (`*.facit.json`) läses aldrig.
    """

    root: Path

    KINDS: ClassVar[dict[str, str]] = {"salary": "lonefiler", "bank": "bankfiler"}

    def directory(self, kind: str) -> Path:
        return self.root / self.KINDS[kind]

    def pending(self, kind: str) -> list[Path]:
        folder = self.directory(kind)
        if not folder.is_dir():
            return []
        return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix == ".json"
                      and not p.name.endswith(".facit.json"))

    def move(self, path: Path, outcome: str) -> Path:
        target_dir = path.parent / outcome
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / path.name
        if target.exists():
            if target.read_bytes() == path.read_bytes():
                path.unlink()
                return target
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
            target = target_dir / f"{path.stem}.{stamp}{path.suffix}"
        path.replace(target)
        return target

    def ensure(self) -> None:
        for kind in self.KINDS:
            for sub in ("", "behandlade", "avvisade"):
                (self.directory(kind) / sub).mkdir(parents=True, exist_ok=True)


def read_payload(path: Path) -> dict[str, Any]:
    """Filens innehåll som operationens indata. Simulatorns märkning (nycklar som börjar med `_`) tas bort."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise InvalidInputError("Filen är inte ett JSON-objekt")
    return {k: v for k, v in data.items() if not k.startswith("_")}


# --- rapporten ---------------------------------------------------------------------------------------


@dataclass
class RunReport:
    run_id: str
    day: date
    dry_run: bool
    policy: str
    salary_received: int = 0
    salary_already: int = 0
    files_rejected: int = 0
    approved: int = 0
    samples: int = 0
    waiting_review: int = 0
    conflicts: int = 0
    invoices: int = 0
    bank_events: int = 0
    overdue_created: int = 0
    overdue_escalated: int = 0
    reminders_closed: int = 0
    reviews_closed: int = 0
    month_close: str = "ej aktuell"
    cases: Counter = field(default_factory=Counter)
    moves: list[tuple[str, str]] = field(default_factory=list)
    backup: str | None = None
    stopped: str | None = None

    @property
    def db_effect(self) -> bool:
        """Har varvet ändrat något i databasen? Avgör om backup tas före den skarpa körningen."""
        return any((self.salary_received, self.files_rejected, self.approved, self.invoices, self.bank_events,
                    self.overdue_created, self.overdue_escalated, self.reminders_closed, self.reviews_closed,
                    sum(self.cases.values())))

    @property
    def anything(self) -> bool:
        return self.db_effect or bool(self.moves)

    def line(self) -> str:
        """Statusraden: antal och läge, aldrig personuppgifter."""
        cases = ", ".join(f"{k} {v}" for k, v in sorted(self.cases.items())) or "inga"
        mode = "torrkörning" if self.dry_run else "skarpt"
        text = (f"Standardflöde {self.run_id} ({mode}, {self.policy}, affärsdag {self.day}): "
                f"lönefiler mottagna {self.salary_received} (redan mottagna {self.salary_already}), "
                f"avvisade filer {self.files_rejected}, automatiskt godkända {self.approved} "
                f"(stickprov {self.samples}), väntar på handläggare {self.waiting_review}, "
                f"konflikter {self.conflicts}, fakturor {self.invoices}, bankhändelser {self.bank_events}, "
                f"påminnelser nya {self.overdue_created}, eskalerade {self.overdue_escalated}, "
                f"stängda {self.reminders_closed}, månadsstängning {self.month_close}, ärenden {cases}")
        if self.backup:
            text += f", backup {self.backup}"
        return text + "."


# --- databas, lås och torrkörning ------------------------------------------------------------------


@contextmanager
def run_lock(engine: Engine) -> Iterator[None]:
    """Postgres-låset för hela varvet på en egen anslutning. Upptaget lås stoppar varvet. SQLite: inget lås."""
    if engine.dialect.name != "postgresql":
        yield
        return
    with engine.connect() as conn:
        got = conn.exec_driver_sql(f"SELECT pg_try_advisory_lock({LOCK[0]}, {LOCK[1]})").scalar_one()
        conn.commit()
        if not got:
            raise FlowLocked("Ett annat standardflöde eller körskript håller låset – varvet körs inte")
        try:
            yield
        finally:
            conn.exec_driver_sql(f"SELECT pg_advisory_unlock({LOCK[0]}, {LOCK[1]})")
            conn.commit()


class FlowLocked(RuntimeError):
    """Låset är upptaget."""


@contextmanager
def rolled_back(engine: Engine) -> Iterator[Callable]:
    """En sessionsfabrik vars ändringar rullas tillbaka: varje tjänsteanrop blir en savepoint i en yttre
    transaktion som aldrig görs commit på. I SQLite styrs transaktionen uttryckligen (pysqlite börjar annars
    ingen transaktion förrän första skrivningen, och savepoints rullas då inte tillbaka med den yttre)."""
    conn = engine.connect()
    raw = conn.connection.driver_connection if engine.dialect.name == "sqlite" else None
    previous = raw.isolation_level if raw is not None else None
    if raw is not None:
        raw.isolation_level = None
    outer = conn.begin()
    if raw is not None and not raw.in_transaction:  # demodatabasen börjar själv med BEGIN IMMEDIATE
        conn.exec_driver_sql("BEGIN")
    maker = sessionmaker(bind=conn, expire_on_commit=False, autoflush=False, join_transaction_mode="create_savepoint")

    @contextmanager
    def scope():
        session = maker()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    try:
        yield scope
    finally:
        outer.rollback()
        if raw is not None:
            raw.isolation_level = previous
        conn.close()


def fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _percent(value: Decimal) -> str:
    return format((value * 100).quantize(Decimal("0.1")), "f").replace(".", ",") + " %"


def exceptions_present(engine: Engine) -> bool:
    """Är ärendetypen `flow_exception` införd? Postgres: villkoren i databasen; SQLite: modellens schema."""
    if engine.dialect.name != "postgresql":
        return True
    from utils.migration_flow_exception import applied_state

    with engine.connect() as conn:
        return all(applied_state(conn).values())


# --- filgranskningen (SF2) ---------------------------------------------------------------------------


def premium_paying(session, employer: Employer, period: date) -> set[str]:
    """Personnummer som betalar premie hos arbetsgivaren någon gång under perioden – samma urval som filens
    saknade rader (`salary_files._missing_reports`)."""
    end = month_end(period)
    rows = session.scalars(
        select(InsuredPerson.personal_id_number)
        .join(Policy, Policy.insured_person_id == InsuredPerson.id)
        .join(PolicyState, PolicyState.policy_id == Policy.id)
        .where(InsuredPerson.employer_id == employer.id, InsuredPerson.status != "deceased",
               PolicyState.state == "premium_paying", PolicyState.valid_from <= end,
               (PolicyState.valid_to.is_(None)) | (PolicyState.valid_to >= period))
    )
    return set(rows)


def file_problems(session, view, limits: ApprovalLimits) -> list[str]:
    """Varför filen inte får godkännas av standardflödet (B-064 punkt 2). Tom lista: filen klarar gränserna.

    Texterna anger radnummer, aldrig personnummer.
    """
    s = view.summary
    problems: list[str] = []
    if s.deviations:
        problems.append(f"{s.deviations} avvikande rader")
    if s.missing:
        problems.append(f"{s.missing} saknade rader")
    if s.corrections or any(r.kind != "new" for r in view.rows):
        problems.append("filen har rättelser")
    no_premium = [r.row for r in view.rows if r.outcome == "valid" and r.premium_issue]
    if no_premium:
        problems.append(f"rader utan premie: {', '.join(map(str, no_premium))}")
    employer = session.scalar(select(Employer).where(Employer.org_number == view.employer_org_number))
    paying = premium_paying(session, employer, view.period_month)
    in_file = {r.personal_id_number for r in view.rows}
    if in_file != paying:
        problems.append(f"filen har {len(in_file)} personer men arbetsgivaren {len(paying)} premiebetalande")

    for r in view.rows:
        if r.outcome != "valid" or r.kind != "new":
            continue
        person = session.scalar(select(InsuredPerson).where(InsuredPerson.personal_id_number == r.personal_id_number))
        previous = None if person is None else session.scalar(
            select(SalaryReport).where(SalaryReport.insured_person_id == person.id,
                                       SalaryReport.employer_id == employer.id,
                                       SalaryReport.period_month < r.period_month)
            .order_by(SalaryReport.period_month.desc(), SalaryReport.version.desc()).limit(1))
        if previous is None:
            problems.append(f"rad {r.row}: ingen tidigare registrerad månad")
            continue
        before, now = Decimal(previous.pensionable_salary_sek), Decimal(r.pensionable_salary_sek)
        if before == 0:
            if now != 0:
                problems.append(f"rad {r.row}: förra registrerade månaden var 0 kr")
            continue
        change = abs(now - before) / before
        if change > limits.row_max_change:
            problems.append(f"rad {r.row}: lönen ändras {_percent(change)} mot {previous.period_month:%Y-%m}")

    previous_file = session.scalar(
        select(SalaryFile).where(SalaryFile.employer_id == employer.id, SalaryFile.status == "approved",
                                 SalaryFile.period_month < view.period_month)
        .order_by(SalaryFile.period_month.desc(), SalaryFile.decided_at.desc()).limit(1))
    if previous_file is None:
        problems.append("ingen tidigare godkänd fil från arbetsgivaren")
    else:
        before = Decimal(previous_file.validation["summary"]["salary_total_sek"])
        now = Decimal(s.salary_total_sek)
        if before == 0:
            if now != 0:
                problems.append("förra godkända filens lönesumma var 0 kr")
        elif (change := abs(now - before) / before) > limits.file_max_change:
            problems.append(f"lönesumman ändras {_percent(change)} mot filen för {previous_file.period_month:%Y-%m}")

    waiting = session.scalars(select(SalaryFile.file_reference).where(
        SalaryFile.employer_id == employer.id, SalaryFile.period_month == view.period_month,
        SalaryFile.status == "received", SalaryFile.file_reference != view.file_reference)).all()
    if waiting:
        problems.append(f"{len(waiting)} andra filer väntar för samma period")
    open_cases = session.scalars(select(Case.case_number).where(
        Case.employer_id == employer.id, Case.period_month == view.period_month, Case.status != "closed")).all()
    if open_cases:
        problems.append(f"{len(open_cases)} öppna ärenden för arbetsgivaren och perioden")
    return problems


# --- varvet ------------------------------------------------------------------------------------------


class StandardFlow:
    """Ett varv av standardflödet mot en databas och en inkorg."""

    def __init__(self, engine: Engine, inbox: Inbox, *, policy: StandardFlowPolicy | None = None,
                 policy_hash: str | None = None, run_id: str | None = None):
        if policy is None:
            policy, policy_hash = StandardFlowPolicy.load()
        self.engine, self.inbox, self.policy = engine, inbox, policy
        self.policy_hash = policy_hash or fingerprint(policy.model_dump(mode="json"))
        self.run_id = run_id or f"SF-{datetime.now(UTC):%Y%m%d-%H%M%S}"
        self.exceptions_present = True

    @property
    def policy_label(self) -> str:
        return f"{self.policy.policy_id}@{self.policy_hash[:12]}"

    def run(self, *, dry_run: bool = False, backup: Callable[[], Path] | None = None) -> RunReport:
        """Torrkörning, och om något ska göras: backup (vid effekt i databasen) och skarp körning."""
        with run_lock(self.engine):
            self.exceptions_present = exceptions_present(self.engine)
            if not dry_run and not self.exceptions_present:
                raise RuntimeError("Ärendetypen flow_exception är inte införd – migrate_flow_exception.py först")
            with rolled_back(self.engine) as scope:
                plan = _Pass(self, scope, dry=True).run()
            if dry_run or not plan.anything:
                return plan
            taken = backup() if (backup is not None and plan.db_effect) else None
            report = _Pass(self, session_factory_for(self.engine), dry=False).run()
            report.backup = str(taken) if taken else None
            return report


class _Pass:
    def __init__(self, flow: StandardFlow, session_factory, *, dry: bool):
        self.flow, self.sf, self.dry = flow, session_factory, dry
        self.day = common.today()
        self.service = ServiceLayer(session_factory=session_factory, rules=ProductRuleCatalog(today=self.day))
        self.report = RunReport(run_id=flow.run_id, day=self.day, dry_run=dry, policy=flow.policy_label)

    def run(self) -> RunReport:
        steps = self.flow.policy.steps
        for name in STEPS:
            if getattr(steps, name):
                getattr(self, name)()
        return self.report

    # --- hjälpare --------------------------------------------------------------------------------

    def ctx(self, step: str) -> OperationContext:
        return OperationContext(actor=Actor.system(f"{ACTOR_PREFIX}:{step}"), run_id=self.flow.run_id,
                                reason=f"Standardflöde enligt {DECISION}, policy {self.flow.policy_label}")

    def call(self, step: str, operation: str, data: dict) -> Any:
        return self.service.execute(operation, self.ctx(step), data).output

    def case(self, step: str, **data) -> None:
        key = f"{data['case_type']}/{data['reason']}"
        if data["case_type"] == "flow_exception" and not self.flow.exceptions_present:
            self.report.cases[key] += 1  # torrkörning före migrationen: räknas men kan inte skrivas
            return
        result = self.call(step, "record_flow_case", data)
        if result.action != "unchanged":
            self.report.cases[key] += 1

    def close(self, step: str, case_number: str, note: str) -> bool:
        """Stänger ärendet som ingen åtgärd. Stoppas stängningen (t.ex. ett väntande förslag) står ärendet kvar."""
        try:
            self.call(step, "close_case", {"case_number": case_number, "outcome": "no_action", "closing_note": note})
        except BUSINESS_ERRORS:
            self.report.conflicts += 1
            return False
        return True

    def move(self, path: Path, outcome: str) -> None:
        self.report.moves.append((path.name, outcome))
        if not self.dry:
            self.flow.inbox.move(path, outcome)

    def intake_error(self, step: str, kind: str, path: Path, error: Exception) -> None:
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        employer = None
        try:
            employer = read_payload(path).get("employer_org_number")
        except (ValueError, ServiceError):
            pass
        with self.sf() as s:
            known = employer if isinstance(employer, str) and s.scalar(
                select(Employer.id).where(Employer.org_number == employer)) is not None else None
        self.case(step, case_type="flow_exception", reason="intake_error",
                  source_reference=f"inkorg:{self.flow.inbox.KINDS[kind]}:{digest[:16]}:{path.name}"[:100],
                  fingerprint=digest, message=f"Filen {path.name} i inkorgen gick inte att läsa in: {error}"[:2000],
                  employer_org_number=known, details={"file_name": path.name, "kind": kind})
        self.report.files_rejected += 1
        self.move(path, "avvisade")

    # --- stegen ----------------------------------------------------------------------------------

    def salary_intake(self) -> None:
        for path in self.flow.inbox.pending("salary"):
            try:
                view = self.call("salary_intake", "import_salary_file", read_payload(path))
            except (*BUSINESS_ERRORS, ValueError) as error:
                self.intake_error("salary_intake", "salary", path, error)
                continue
            if view.already_received:
                self.report.salary_already += 1
            else:
                self.report.salary_received += 1
            self.move(path, "behandlade")

    def salary_approval(self) -> None:
        limits = self.flow.policy.salary_approval
        with self.sf() as s:
            files = s.execute(
                select(SalaryFile.file_reference, SalaryFile.status, Employer.org_number)
                .join(Employer, Employer.id == SalaryFile.employer_id)
                .order_by(SalaryFile.received_date, SalaryFile.created_at, SalaryFile.file_reference)).all()
            reviews = {c.source_reference: c for c in s.scalars(select(Case).where(
                Case.case_type == "salary_file_deviation", Case.status != "closed",
                Case.source_reference.like("granskning:%")))}
        for reference, status, org in files:
            review_ref = f"granskning:{org}:{reference}"
            if status != "received":
                # Handläggaren har avgjort filen: granskningsärendet har spelat ut
                if review_ref in reviews and self.close(
                        "salary_approval", reviews[review_ref].case_number,
                        "Filen är avgjord på Premier och betalningar (standardflödet, B-064)"):
                    self.report.reviews_closed += 1
                continue
            if review_ref in reviews:
                self.report.waiting_review += 1
                continue
            lookup = {"employer_org_number": org, "file_reference": reference}
            view = self.call("salary_approval", "get_salary_file", lookup)
            with self.sf() as s:
                problems = file_problems(s, view, limits)
            if problems:
                self.case("salary_approval", case_type="salary_file_deviation", reason="file_review",
                          source_reference=review_ref, fingerprint=fingerprint([view.review_digest, problems]),
                          message="Filen godkändes inte av standardflödet: " + "; ".join(problems) +
                                  ". Granska och avgör den på Premier och betalningar.",
                          employer_org_number=org, period_month=view.period_month.isoformat(),
                          details={"file_reference": reference, "criteria": problems,
                                   "review_digest": view.review_digest})
                self.report.waiting_review += 1
                continue
            with self.sf() as s:  # det första och därefter var n:te blir stickprov, som B-063 H9
                earlier = s.scalar(select(func.count()).select_from(SalaryFile)
                                   .where(SalaryFile.decided_by == APPROVER))
            try:
                self.call("salary_file", "approve_salary_file", {
                    **lookup, "expected_digest": view.review_digest,
                    "decision_note": f"Godkänd av standardflödet enligt {DECISION}, policy {self.flow.policy_label}: "
                                     "inga avvikelser och lönerna inom gränserna."})
            except ConflictError:
                self.report.conflicts += 1  # underlaget ändrades mellan läsning och godkännande; nästa varv
                continue
            self.report.approved += 1
            if earlier % limits.sample_every == 0:
                self.report.samples += 1
                self.case("salary_approval", case_type="salary_file_deviation", reason="sample",
                          source_reference=f"stickprov:{org}:{reference}", fingerprint=view.review_digest,
                          message="Stickprov: filen godkändes av standardflödet. Granska beslutet i efterhand och "
                                  "stäng ärendet som ingen åtgärd när det är granskat.",
                          employer_org_number=org, period_month=view.period_month.isoformat(),
                          details={"file_reference": reference, "review_digest": view.review_digest})

    def invoicing(self) -> None:
        with self.sf() as s:
            periods = s.execute(
                select(Employer.org_number, SalaryFile.period_month).distinct()
                .join(Employer, Employer.id == SalaryFile.employer_id)
                .where(SalaryFile.status == "approved", SalaryFile.period_month >= FIRST_OPERATIVE_PERIOD)
                .order_by(Employer.org_number, SalaryFile.period_month)).all()
            due = []
            for org, period in periods:
                employer = s.scalar(select(Employer).where(Employer.org_number == org))
                if any(any(r.status == "pending" and r.amount_sek != 0 for r in chain)
                       for _, chain in _chains(s, employer, period)):
                    due.append((org, period))
        for org, period in due:
            data = {"employer_org_number": org, "period_month": period.isoformat()}
            try:
                run = self.call("invoicing", "create_invoice", data)
            except BUSINESS_ERRORS as error:
                self.case("invoicing", case_type="salary_file_deviation", reason="invoice_skipped",
                          source_reference=f"fakturering:{org}:{period:%Y-%m}",
                          fingerprint=fingerprint(str(error)), message=f"Faktureringen stoppades: {error}"[:2000],
                          employer_org_number=org, period_month=period.isoformat())
                continue
            self.report.invoices += len(run.invoices)
            for skipped in run.skipped:
                self.case("invoicing", case_type="salary_file_deviation", reason="invoice_skipped",
                          source_reference=f"fakturering:{skipped.transaction_id}",
                          fingerprint=fingerprint(skipped.reason),
                          message=f"Premieraden fakturerades inte: {skipped.reason}"[:2000],
                          employer_org_number=org, period_month=period.isoformat(),
                          details={"premium_transaction_id": skipped.transaction_id})

    def bank_intake(self) -> None:
        for path in self.flow.inbox.pending("bank"):
            try:
                result = self.call("bank_intake", "import_bank_file", read_payload(path))
            except (*BUSINESS_ERRORS, ValueError) as error:
                self.intake_error("bank_intake", "bank", path, error)
                continue
            self.report.bank_events += result.new_events
            self.move(path, "behandlade")

    def overdue(self) -> None:
        result = self.call("overdue", "check_overdue_invoices", {})
        for action in result.actions:
            if action.action == "created":
                self.report.overdue_created += 1
            else:
                self.report.overdue_escalated += 1

    def close_paid_reminders(self) -> None:
        with self.sf() as s:
            paid = []
            for case in s.scalars(select(Case).where(Case.case_type == "payment_overdue", Case.status != "closed")
                                  .order_by(Case.case_number)):
                invoice = s.scalar(select(Invoice).where(Invoice.invoice_number == case.source_reference))
                if invoice is not None and _open_amount(s, invoice) <= 0:
                    paid.append((case.case_number, invoice.invoice_number))
        for case_number, invoice_number in paid:
            if self.close("close_paid_reminders", case_number,
                          f"Fakturan {invoice_number} är betald (standardflödet, {DECISION})"):
                self.report.reminders_closed += 1

    def month_close_preparation(self) -> None:
        with self.sf() as s:
            if not cl.month_close_present(s) or (opening := cl.opening_batch(s)) is None:
                return
            closed = cl.closed_month_ends(s)
            month = first_month_after(max([opening.period_end, *closed]))
            stale = [(c.case_number, c.source_reference) for c in s.scalars(select(Case).where(
                Case.case_type == "flow_exception", Case.status != "closed",
                Case.source_reference.like("manadsstangning:%")))]
        for case_number, reference in stale:
            done = date.fromisoformat(reference.split(":", 1)[1] + "-01")
            if month_end(done) in closed and self.close(
                    "month_close_preparation", case_number, f"Månaden {done:%Y-%m} är stängd (standardflödet, {DECISION})"):
                self.report.reviews_closed += 1
        if self.day <= month_end(month):
            self.report.month_close = f"{month:%Y-%m} pågår"
            return
        common_data = {"case_type": "flow_exception", "source_reference": f"manadsstangning:{month:%Y-%m}",
                       "period_month": month.isoformat(), "assign_to_operator": True}
        try:
            payload = self.call("month_close_preparation", "prepare_month_close",
                                {"month": month.isoformat()}).payload
        except BUSINESS_ERRORS as error:
            self.report.month_close = f"{month:%Y-%m} blockerad"
            self.case("month_close_preparation", reason="month_close_blocked", fingerprint=fingerprint(str(error)),
                      message=f"Månadsstängningen för {month:%Y-%m} är blockerad: {error}"[:2000],
                      details={"month": month.isoformat(), "problems": [str(error)]}, **common_data)
            return
        problems = list(payload.get("problems") or [])
        checksum = payload.get("review_checksum")
        details = {"month": month.isoformat(), "review_checksum": checksum, "status": payload.get("status"),
                   "problems": problems}
        if payload.get("passed") and payload.get("status") == "open":
            self.report.month_close = f"{month:%Y-%m} redo"
            self.case("month_close_preparation", reason="month_close_ready", fingerprint=fingerprint(details),
                      message=(f"Månaden {month:%Y-%m} är redo att stängas. Granska stängningen och stäng den med "
                               f"granskningssumman {checksum} (close_policy_month). Standardflödet stänger inte "
                               "månaden."), details=details, **common_data)
        else:
            self.report.month_close = f"{month:%Y-%m} blockerad"
            self.case("month_close_preparation", reason="month_close_blocked", fingerprint=fingerprint(details),
                      message=(f"Månadsstängningen för {month:%Y-%m} går inte ihop: " + "; ".join(problems))[:2000],
                      details=details, **common_data)
