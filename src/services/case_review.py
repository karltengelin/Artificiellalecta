"""Betrodd kontroll av nya ärendeuppdrags förslag; modellen utfärdar inga undantag."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from sqlalchemy import inspect, select

from models import Case, CaseWork, InsuredPerson, Policy, PolicyState, SalaryReport
from services.contract import AgentAccess, OperationKind
from services.errors import ApprovalError
from services.operations.cases import _view
from services.operations.salary import SalaryReportInput


def case_digest(case) -> str:
    """Underlaget binds; status, tilldelning och senaste körning är inte sakunderlag."""
    fields = ("case_number", "case_type", "personal_id_number", "employer_org_number", "policy_number",
              "period_month", "received_date", "source_reference", "details")
    data = {name: getattr(case, name) for name in fields}
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def expected_salary(case) -> SalaryReportInput:
    return SalaryReportInput(
        personal_id_number=case.personal_id_number, employer_org_number=case.employer_org_number,
        period_month=case.period_month, received_date=case.received_date,
        source_reference=case.source_reference, **case.details,
    )


def guard_case_proposal(session, request, service, *, work_id=None, policy_path=None):
    """Körs i beslutets transaktion. Äldre förslag utan CaseWork behåller sin väg."""
    if session is None or not request.run_id:
        if work_id:
            raise ApprovalError("Automatisk ärendehantering kräver varaktigt uppdrag")
        return None
    if not inspect(session.connection()).has_table("case_work"):
        if work_id:
            raise ApprovalError("Ärendeuppdragens migration saknas")
        return None
    # Samma låsordning som arbetsytan: ärende, därefter uppdrag.
    case = session.scalar(select(Case).where(Case.case_number == request.case_id).with_for_update())
    work = session.scalar(select(CaseWork).where(CaseWork.run_id == request.run_id).with_for_update())
    if work is None:
        if work_id:
            raise ApprovalError("Förslaget hör inte till ett ärendeuppdrag")
        return None
    if case is None or case.status == "closed" or work.case_number != request.case_id:
        raise ApprovalError("Ärendet är stängt eller hör inte till förslaget")
    if work.cancel_requested or work.status not in {"running", "waiting_approval"}:
        raise ApprovalError("Uppdraget är pausat eller återtaget; avslå förslaget före ny handläggning")
    view = _view(session, case)
    if case_digest(view) != work.case_digest:
        raise ApprovalError("Ärendeunderlaget har ändrats; förslaget måste granskas om")
    if request.operation != "register_salary_report" or request.proposed_by != "case_handler":
        raise ApprovalError("Operationen ingår inte i detta ärendeuppdrag")
    if SalaryReportInput.model_validate(request.input) != expected_salary(view):
        raise ApprovalError("Förslaget motsvarar inte ärendets verifierade löneunderlag")
    if work_id:
        from agents.case_policy import DEFAULT_POLICY, CasePolicy

        policy, version = CasePolicy.load(policy_path or DEFAULT_POLICY)
        if (work.id != work_id or work.mode != "handle" or not work.allow_proposals
                or work.policy != policy.snapshot(case.case_type, version) or work.policy["review_required"]):
            raise ApprovalError("Uppdraget har inget aktuellt mandat för automatisk slutbehandling")
        op = service.registry.get(request.operation)
        if op.kind != OperationKind.WRITE or service.decision(op.name).effective != AgentAccess.APPROVAL:
            raise ApprovalError("Reglerna tillåter inte automatisk verkställighet")
        # B-063 H9: bara arbetsgivarens underlag inom policyns gränser; allt annat granskas av människa.
        automatic_check(session, case, view, work.policy.get("automation") or {})
    return work


def _registered(session, person_id, month, version=None):
    """Senaste (eller angiven) registrerade version av löneunderlaget för personen och månaden."""
    query = select(SalaryReport).where(SalaryReport.insured_person_id == person_id, SalaryReport.period_month == month)
    if version is not None:
        return session.scalar(query.where(SalaryReport.version == version))
    return session.scalar(query.order_by(SalaryReport.version.desc()).limit(1))


def _person_and_employer(session, case):
    person = session.get(InsuredPerson, case.insured_person_id) if case.insured_person_id else None
    if person is None or case.employer_id is None or person.employer_id != case.employer_id:
        raise ApprovalError("Personen är inte känd hos ärendets arbetsgivare – handläggaren avgör")
    return person


def exact_duplicate(session, case) -> bool:
    """Ett löneunderlag från arbetsgivarens fil som upprepar redan registrerad lön för månaden (B-063 H9a)."""
    details = case.details or {}
    if (case.case_type != "salary_report" or details.get("source") != "employer" or details.get("kind") != "new"
            or case.period_month is None or case.insured_person_id is None):
        return False
    try:
        _person_and_employer(session, case)
    except ApprovalError:
        return False
    current = _registered(session, case.insured_person_id, case.period_month)
    return current is not None and Decimal(str(details.get("pensionable_salary_sek"))) == current.pensionable_salary_sek


def automatic_check(session, case, view, automation: dict) -> None:
    """Betrodda rimlighetskontroller före avslut utan godkännande (B-063 H9). Nej ger ApprovalError med skäl."""
    details = view.details
    if details.get("source") != "employer":
        raise ApprovalError("Manuella underlag kräver mänsklig granskning")
    person = _person_and_employer(session, case)
    month = case.period_month
    if month is None:
        raise ApprovalError("Ärendet saknar månad – handläggaren avgör")
    # Försäkringen ska ha varit premiebetalande under ärendets månad, inte bara i dag.
    paying = session.scalar(select(PolicyState.id).join(Policy, Policy.id == PolicyState.policy_id).where(
        Policy.insured_person_id == person.id, PolicyState.state == "premium_paying",
        PolicyState.valid_from <= month, (PolicyState.valid_to.is_(None)) | (PolicyState.valid_to >= month)).limit(1))
    if paying is None:
        raise ApprovalError("Försäkringen var inte premiebetalande under månaden – handläggaren avgör")
    other = session.scalar(select(Case.case_number).where(
        Case.insured_person_id == person.id, Case.period_month == case.period_month, Case.status != "closed",
        Case.case_number != case.case_number).limit(1))
    if other is not None:
        raise ApprovalError(f"Ett annat öppet ärende ({other}) gäller samma månad – handläggaren avgör")
    salary = Decimal(str(details["pensionable_salary_sek"]))
    if details.get("kind") == "new":
        if _registered(session, person.id, case.period_month) is not None:
            raise ApprovalError("Månaden har redan ett registrerat löneunderlag – handläggaren avgör")
        previous = session.scalar(select(SalaryReport).where(
            SalaryReport.insured_person_id == person.id, SalaryReport.period_month < case.period_month)
            .order_by(SalaryReport.period_month.desc(), SalaryReport.version.desc()).limit(1))
        if previous is None or previous.pensionable_salary_sek <= 0:
            raise ApprovalError("Det finns ingen tidigare registrerad lön att jämföra med – handläggaren avgör")
        limit = Decimal(str(automation.get("new_max_change", 0)))
        if abs(salary - previous.pensionable_salary_sek) > previous.pensionable_salary_sek * limit:
            raise ApprovalError(f"Lönen avviker mer än {limit:.0%} från {previous.period_month:%Y-%m} – handläggaren avgör")
        return
    if details.get("kind") == "correction":
        corrected = _registered(session, person.id, case.period_month, details.get("corrects_version"))
        if corrected is None:
            raise ApprovalError("Den rättade versionen saknas – handläggaren avgör")
        if salary <= corrected.pensionable_salary_sek:
            raise ApprovalError("Rättelsen sänker eller behåller lönen – negativa ändringar avgörs av människa")
        limit = Decimal(str(automation.get("correction_max_increase", 0)))
        if salary > corrected.pensionable_salary_sek * (1 + limit):
            raise ApprovalError(f"Rättelsen höjer lönen mer än {limit:.0%} – handläggaren avgör")
        return
    raise ApprovalError("Okänt slag av löneunderlag – handläggaren avgör")
