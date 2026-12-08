"""Aktuariens månadskontroll av kapitalbufferten E_min (A8 steg b, B-059 punkt 2–3, P6-A8-001 A8-3–A8-6).

Kontrollen räknas på journalens stängda läge per ett månadsslut t, för månad t+1, efter stängningen och efter
månadens planbeslut (A8-4). Källan är bara journalen:

- **Uttagsdelarna** är journalens delar med garanti eller kundkapital vid t, utom avslutade delar. Varje del
  läses som i värderingen (`services.payout_valuation`): planen som gäller t+1, garantidelarna omräknade till
  den, golvet och kapitalet. En del utan beslutad plan har referensplanen livsvarigt från 66.
- **V_stress** per del räknas på varje garantidels historiska grund i stressen
  (`skills.calculation.capital_buffer`): dödsrisken × 0,80, noll ränta och full svans på delens återstående plan.
  Stressgapet är Σ max(0, V_stress − C) per del.
- **Likviditetsdelen** är 12 × ΣM för delar med en rätt i t+1: senast beslutade M (beloppsbeslutet eller planens M).
- **Bolagskontot** är saldot för t+1, med insättningar som bokats efter stängningen. Ett konto under E_min ger
  ärendet `capital_buffer` (A8-5). Inga operationer stoppas i v1.

Resultatet sparas i `actuarial_checks` med bara aggregat: totaler och celler per delens läge med småcellsskydd.
Aktuarien granskar (G1, människa) och binder resultatets kontrollsumma; underlaget räknas då om och måste vara
detsamma. Den senast granskade kontrollen före en månad ersätter texten om stressgapet i månadens stängning.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from analytics.portfolio_snapshot import birth_date, suppress_counts
from models import (
    ActuarialCheck,
    Case,
    InsuredPerson,
    PayoutPart,
    PayoutPartState,
    Policy,
    PolicyBenefit,
)
from services import capital_ledger as cl
from services import payout_plans as pl
from services import payout_valuation as pv
from services import valuation_bases as vb
from services.errors import ServiceError
from services.valuation_extract import (
    GUARANTEE_FAMILIES,
    _adopted,
    _Guarantee,
    month_end,
)
from skills.calculation import actuarial_annuity as aa
from skills.calculation import capital_buffer as cb
from skills.calculation import payout_plan as pp

KIND = "capital_buffer"
TABLE = ActuarialCheck.__tablename__
METHOD = "capital_buffer.v1"
DESIGN = "P6-A8-001 A8-3–A8-6, B-059"
CENT = Decimal("0.01")
ZERO = Decimal("0.00")
#: Delens läge i cellerna, i visningsordning
STATES = ("not_started", "in_payout", "paused")
STATE_LABELS = {"not_started": "ej startad", "in_payout": "i utbetalning", "paused": "pausad"}
QUANTITIES = {
    "e_min_sek": "E_min: stressgap plus likviditetsdel, avrundat uppåt till öre (PR-ITP1-028)",
    "stress_gap_sek": "Σ max(0, V_stress − C) per uttagsdel",
    "stress_value_sek": "Σ V_stress: garantin per del med dödsrisk × 0,80, noll ränta och full svans",
    "capital_sek": "Σ C: kundkapitalet på delarna",
    "liquidity_sek": "12 × ΣM för delar med en rätt nästa månad",
    "company_balance_sek": "Bolagskontot för nästa månad, med insättningar efter stängningen",
    "shortfall_sek": "max(0, E_min − bolagskontot)",
}
#: Texten i stängningen och bolagskontot tills en granskad E_min finns (Karls val W7)
NOT_REVIEWED = "ej beräknat – E_min räknas av aktuarien i projekt 6 (A8)"


class BufferError(ServiceError):
    """Kontrollen kan inte räknas eller granskas: journalen saknar läget, tabellen saknas, underlaget har ändrats."""


def checks_present(session: Session) -> bool:
    """Är migrationen för `actuarial_checks` körd?"""
    return inspect(session.connection()).has_table(TABLE)


def _require(session: Session) -> None:
    if not checks_present(session):
        raise BufferError("Aktuariens kontroller är inte införda i vald databas – migrate_actuarial_checks.py först")


@dataclass(frozen=True)
class Computation:
    period_end: date
    content: dict
    checksum: str
    source_checksum: str
    e_min: Decimal
    stress_gap: Decimal
    liquidity: Decimal
    company_balance: Decimal
    shortfall: Decimal
    checks_passed: bool


def _source_batch(session: Session, period_end: date):
    opening = cl.opening_batch(session)
    if opening is None:
        raise BufferError("Kapitaljournalen har inget ingående läge – övergången från S-04 är inte gjord")
    try:
        cl.verify_opening(session, opening)
    except cl.LedgerError as exc:
        raise BufferError(str(exc)) from exc
    if period_end == opening.period_end:
        return opening
    batch = cl.effective_batch(session, period_end)
    if batch is None:
        raise BufferError(f"Journalen har inget stängt läge per {period_end} – stäng månaden först")
    if vb.checksum(batch.content) != batch.checksum:
        raise BufferError(f"Stängningen per {period_end} har ändrat innehåll")
    return batch


def _owners(session: Session, part_ids) -> dict[uuid.UUID, tuple[str, date | None]]:
    """(försäkring, modellens födelsedag) per del: dag 1 eller 2 som i S-04."""
    out = {}
    part_ids = list(part_ids)
    for start in range(0, len(part_ids), 5000):
        for part, policy, pnr in session.execute(
                select(PayoutPart.id, PolicyBenefit.policy_id, InsuredPerson.personal_id_number)
                .join(PolicyBenefit, PolicyBenefit.id == PayoutPart.benefit_id)
                .join(Policy, Policy.id == PolicyBenefit.policy_id)
                .join(InsuredPerson, InsuredPerson.id == Policy.insured_person_id)
                .where(PayoutPart.id.in_(part_ids[start:start + 5000]))):
            born = birth_date(pnr)
            out[part] = (str(policy), None if born is None else born if born.day == 1 else born.replace(day=2))
    return out


def _states(session: Session, part_ids, day: date) -> dict[uuid.UUID, str]:
    """Delens läge vid dagen; `ended` går före de andra, sedan utbetalning, paus och ej startad."""
    found: dict[uuid.UUID, set[str]] = defaultdict(set)
    part_ids = list(part_ids)
    for start in range(0, len(part_ids), 5000):
        for part, state in session.execute(
                select(PayoutPartState.payout_part_id, PayoutPartState.state)
                .where(PayoutPartState.payout_part_id.in_(part_ids[start:start + 5000]),
                       PayoutPartState.valid_from <= day,
                       (PayoutPartState.valid_to.is_(None)) | (PayoutPartState.valid_to >= day))):
            found[part].add(state)
    order = ("ended", "in_payout", "paused", "not_started")
    return {part: next(s for s in order if s in states) for part, states in found.items()}


def _cells(rows: dict[str, dict]) -> list[dict]:
    hidden = suppress_counts({state: rows[state]["parts"] for state in STATES})
    out = []
    for state in STATES:
        row = rows[state]
        reason = hidden.get(state)
        out.append({"state": state, "state_label": STATE_LABELS[state],
                    **({"parts": None, "hidden_reason": reason} if reason else
                       {"parts": row["parts"], "parts_with_gap": row["parts_with_gap"],
                        **{k: str(row[k].quantize(CENT)) for k in ("guarantee_sek", "stress_value_sek", "capital_sek",
                                                                    "stress_gap_sek")},
                        "hidden_reason": None})})
    return out


@dataclass(frozen=True)
class PartResult:
    """En uttagsdels stress, bara i betrodd kod och prov – sparas aldrig."""

    state: str
    part: pv.PartPlan
    stress: cb.PartStress
    gap: Decimal


@dataclass(frozen=True)
class _Loaded:
    batch: object
    next_month: date
    states: dict
    birth_of: dict
    plans: dict
    parts: dict
    bases: list
    problems: dict


def _load(session: Session, period_end: date) -> _Loaded:
    if period_end != month_end(period_end):
        raise BufferError("Kontrollen görs per ett månadsslut")
    batch = _source_batch(session, period_end)
    rows = cl.guarantee_parts(session, period_end)
    tracks = cl.tracks(session, period_end)
    part_ids = {r.payout_part_id for r in rows} | {t.payout_part_id for t in tracks}
    owners = _owners(session, part_ids)
    states = _states(session, part_ids, period_end)
    problems: dict[str, int] = defaultdict(int)
    birth_of = {}
    for part in part_ids:
        state = states.get(part)
        if state == "ended":
            continue
        _, born = owners.get(part, (None, None))
        if born is None:
            problems["födelsedatum saknas"] += 1
            continue
        if state is None:
            problems["delens läge saknas"] += 1
            continue
        birth_of[part] = born
    rows_of = defaultdict(list)
    for row in rows:
        if row.payout_part_id in birth_of:
            rows_of[row.payout_part_id].append(row)
    plans = pv.plans_for(session, list(birth_of), period_end)
    parts = pv.part_plans(session, period_end, birth_of, rows_of, tracks, plans) if birth_of else {}
    bases = [r for f in GUARANTEE_FAMILIES for r in _adopted(session, f)]
    return _Loaded(batch, aa.first_month_after(period_end), states, birth_of, plans, parts, bases, dict(problems))


def _stress(period_end: date, loaded: _Loaded) -> dict[uuid.UUID, PartResult]:
    stress = {code: cb.stress_model(model) for code, model in _Guarantee(loaded.bases).models.items()}
    factors: dict[tuple, Decimal | None] = {}

    def factor(code: str, birth: date, schedule: pp.Schedule) -> Decimal | None:
        key = (code, birth, schedule)
        if key not in factors:
            try:
                factors[key] = pl.factor(stress[code], birth, period_end, schedule)
            except pp.PlanError:
                factors[key] = None  # inga rättigheter kvar efter dagen
        return factors[key]

    out = {}
    for part_id, part in loaded.parts.items():
        birth = loaded.birth_of[part_id]
        pairs = [(r.guarantee, a) for r in part.rows if (a := factor(r.source.basis_code, birth, part.schedule)) is not None]
        value = cb.part_stress(pairs, part.floor)
        out[part_id] = PartResult(loaded.states[part_id], part, value, cb.stress_gap(value.value, part.capital))
    return out


def stress_by_part(session: Session, period_end: date) -> dict[uuid.UUID, PartResult]:
    """V_stress, kapital och gap per uttagsdel (betrodd kod och prov; individrader lämnar inte tjänsten)."""
    return _stress(period_end, _load(session, period_end))


def compute(session: Session, period_end: date) -> Computation:
    """E_min per ett stängt månadsslut ur journalen. Skriver ingenting."""
    loaded = _load(session, period_end)
    batch, next_month, plans, problems, bases = (loaded.batch, loaded.next_month, loaded.plans, loaded.problems,
                                                 loaded.bases)
    parts = loaded.parts
    cells = {state: {"parts": 0, "parts_with_gap": 0, "guarantee_sek": ZERO, "stress_value_sek": ZERO,
                     "capital_sek": ZERO, "stress_gap_sek": ZERO} for state in STATES}
    floors = 0
    for result in _stress(period_end, loaded).values():
        floors += result.stress.floor is not None and result.stress.floor == result.stress.value
        cell = cells[result.state]
        cell["parts"] += 1
        cell["parts_with_gap"] += result.gap > 0
        cell["guarantee_sek"] += result.part.guarantee
        cell["stress_value_sek"] += result.stress.value
        cell["capital_sek"] += result.part.capital
        cell["stress_gap_sek"] += result.gap

    amounts, missing_m = [], 0
    for part_id, plan in plans.items():
        if part_id not in parts or not parts[part_id].schedule.has_right(next_month):
            continue
        m, _ = pv.decided_amount(session, plan, next_month)
        if m <= 0:
            missing_m += 1
        amounts.append(m)
    liquidity = cb.liquidity(amounts)

    from services import (
        pension_claims as pc,  # bolagskontot; importeras här för att undvika en importcykel
    )

    company = pc.account_balance(session, pc.COMPANY, next_month)
    gap_total = sum((c["stress_gap_sek"] for c in cells.values()), ZERO)
    e_min = cb.e_min(gap_total, liquidity)
    shortfall = max(ZERO, e_min - company)
    totals = {
        "parts": sum(c["parts"] for c in cells.values()),
        "parts_with_gap": sum(c["parts_with_gap"] for c in cells.values()),
        "floor_parts": floors,
        "guarantee_sek": str(sum((c["guarantee_sek"] for c in cells.values()), ZERO).quantize(CENT)),
        "stress_value_sek": str(sum((c["stress_value_sek"] for c in cells.values()), ZERO).quantize(CENT)),
        "capital_sek": str(sum((c["capital_sek"] for c in cells.values()), ZERO).quantize(CENT)),
        "stress_gap_sek": str(gap_total.quantize(CENT)),
        "liquidity_parts": len(amounts), "liquidity_m_sek": str(sum(amounts, ZERO)),
        "liquidity_sek": str(liquidity), "e_min_sek": str(e_min), "company_balance_sek": str(company),
        "shortfall_sek": str(shortfall),
    }
    sources = {
        "journal": {"kind": batch.kind, "period_end": period_end.isoformat(), "checksum": batch.checksum},
        "plans": sorted(p.checksum for p in plans.values()),
        "guarantee_bases": {r.code: r.checksum for r in bases},
        "company_balance_sek": str(company),
    }
    checks = [
        {"name": "journalens läge", "passed": True,
         "detail": f"{batch.kind} per {period_end} med kontrollsumman {batch.checksum[:12]}"},
        {"name": "födelsedatum och läge på alla delar", "passed": not problems,
         "detail": "inga delar utan födelsedatum eller läge" if not problems else
                   "; ".join(f"{n} delar: {reason}" for reason, n in sorted(problems.items()))},
        {"name": "beslutat M för nästa månad", "passed": missing_m == 0,
         "detail": f"{len(amounts)} delar med en rätt i {next_month:%Y-%m}; {missing_m} utan positivt M"},
        {"name": "E_min = stressgap + likviditet", "passed": e_min >= gap_total + liquidity,
         "detail": f"{gap_total.quantize(CENT)} + {liquidity} → {e_min} kr (uppåt till öre)"},
    ]
    content = {
        "method": METHOD, "design": DESIGN, "rules": ["PR-ITP1-028", "PR-ITP1-009"], "kind": KIND,
        "period_end": period_end.isoformat(), "next_month": next_month.isoformat(),
        "stress": {"risk_factor": str(cb.STRESS_RISK), "net_interest_rate": "0", "tail": "full"},
        "sources": sources, "totals": totals, "cells": _cells(cells), "checks": checks,
        "outcome": "shortfall" if shortfall > 0 else "covered", "quantities": QUANTITIES,
    }
    return Computation(period_end=period_end, content=content, checksum=vb.checksum(content),
                       source_checksum=vb.checksum(sources), e_min=e_min, stress_gap=gap_total.quantize(CENT),
                       liquidity=liquidity, company_balance=company, shortfall=shortfall,
                       checks_passed=all(c["passed"] for c in checks))


# --- sparad kontroll ------------------------------------------------------------------------------


def _case(session: Session, computation: Computation, check: ActuarialCheck, actor: str, today: date) -> uuid.UUID:
    """Öppnar ärendet `capital_buffer` för perioden eller uppdaterar det öppna (A8-5)."""
    details = {"reason": "capital_buffer_below_e_min", "period_end": computation.period_end.isoformat(),
               "check_id": str(check.id), "e_min_sek": str(computation.e_min),
               "company_balance_sek": str(computation.company_balance), "shortfall_sek": str(computation.shortfall),
               "text": f"Bolagskontot {computation.company_balance} kr understiger E_min {computation.e_min} kr med "
                       f"{computation.shortfall} kr (PR-ITP1-028). Inga operationer stoppas i v1; kapital tillförs "
                       "med register_company_capital."}
    case = session.scalar(select(Case).where(Case.case_type == KIND, Case.status != "closed")
                          .order_by(Case.created_at).limit(1))
    if case is not None:
        case.details = {**(case.details or {}), **details, "checks": [*(case.details or {}).get("checks", []), details]}
    else:
        case = Case(id=cl.stable_id(KIND, computation.period_end.isoformat(), computation.checksum),
                    case_number=pl.next_case_number(session), case_type=KIND, status="open", channel="system",
                    received_date=today, source_reference=f"actuarial_check:{check.id}",
                    details={**details, "checks": [details]}, created_by=actor)
        session.add(case)
    session.flush()
    return case.id


def save(session: Session, computation: Computation, actor: str, today: date) -> tuple[ActuarialCheck, bool]:
    """Sparar kontrollen som utkast; samma resultat ger ingen ny rad (acceptansfall 7)."""
    _require(session)
    if session.bind.dialect.name == "postgresql":
        session.execute(select(func.pg_advisory_xact_lock(6044, computation.period_end.toordinal())))
    existing = session.scalar(select(ActuarialCheck).where(ActuarialCheck.kind == KIND,
                                                           ActuarialCheck.checksum == computation.checksum))
    if existing is not None:
        return existing, False
    version = (session.scalar(select(func.max(ActuarialCheck.version)).where(
        ActuarialCheck.kind == KIND, ActuarialCheck.period_end == computation.period_end)) or 0) + 1
    check = ActuarialCheck(
        kind=KIND, period_end=computation.period_end, version=version, status="draft",
        source_checksum=computation.source_checksum, checksum=computation.checksum, content=computation.content,
        e_min_sek=computation.e_min, stress_gap_sek=computation.stress_gap, liquidity_sek=computation.liquidity,
        company_balance_sek=computation.company_balance, shortfall_sek=computation.shortfall,
        checks_passed=computation.checks_passed, created_by=actor)
    session.add(check)
    session.flush()
    if computation.shortfall > 0:
        check.case_id = _case(session, computation, check, actor, today)
        session.flush()
    return check, True


def get(session: Session, check_id: uuid.UUID, *, lock: bool = False) -> ActuarialCheck:
    _require(session)
    query = select(ActuarialCheck).where(ActuarialCheck.id == check_id, ActuarialCheck.kind == KIND)
    check = session.scalar(query.with_for_update() if lock else query)
    if check is None:
        raise BufferError(f"Kontrollen {check_id} finns inte")
    return check


def latest(session: Session, period_end: date | None = None) -> ActuarialCheck | None:
    """Senaste kontrollen, för en period eller överallt: högsta period och version."""
    _require(session)
    query = select(ActuarialCheck).where(ActuarialCheck.kind == KIND)
    if period_end is not None:
        query = query.where(ActuarialCheck.period_end == period_end)
    return session.scalar(query.order_by(ActuarialCheck.period_end.desc(), ActuarialCheck.version.desc()).limit(1))


def review(session: Session, check_id: uuid.UUID, reviewed_checksum: str, actor: str, note: str) -> ActuarialCheck:
    """Aktuariens granskning (G1): binder kontrollsumman efter att underlaget räknats om och är detsamma."""
    check = get(session, check_id)
    if session.bind.dialect.name == "postgresql":
        session.execute(select(func.pg_advisory_xact_lock(6045, check.period_end.toordinal())))
        session.expire_all()
    check = get(session, check_id, lock=True)
    if check.status != "draft":
        raise BufferError(f"Kontrollen är {check.status} – bara ett utkast kan granskas; kör kontrollen igen")
    if reviewed_checksum != check.checksum or vb.checksum(check.content) != check.checksum:
        raise BufferError("Granskningen gäller ett annat underlag än det sparade – läs kontrollen igen")
    if not check.checks_passed:
        failed = ", ".join(c["name"] for c in check.content["checks"] if not c["passed"])
        raise BufferError(f"Kontrollerna är inte godkända ({failed}) – E_min kan inte granskas")
    if compute(session, check.period_end).checksum != check.checksum:
        raise BufferError("Underlaget har ändrats sedan kontrollen räknades (journal, planer, grunder eller "
                          "bolagskonto) – kör kontrollen igen och granska den nya")
    previous = session.scalar(select(ActuarialCheck).where(
        ActuarialCheck.kind == KIND, ActuarialCheck.period_end == check.period_end,
        ActuarialCheck.status == "reviewed").with_for_update())
    if previous is not None:
        previous.status = "superseded"
        session.flush()
        check.supersedes_id = previous.id
    check.status, check.reviewed_by, check.reviewed_at, check.review_note = "reviewed", actor, datetime.now(UTC), note
    session.flush()
    return check


# --- hänvisningen i stängningen och bolagskontot --------------------------------------------------


def reviewed_before(session: Session, month: date) -> ActuarialCheck | None:
    """Den senast granskade kontrollen för en period före månaden, eller None (även utan tabellen)."""
    if not checks_present(session):
        return None
    return session.scalar(select(ActuarialCheck).where(
        ActuarialCheck.kind == KIND, ActuarialCheck.status == "reviewed",
        ActuarialCheck.period_end < month.replace(day=1)).order_by(ActuarialCheck.period_end.desc()).limit(1))


def stress_gap_text(session: Session, month: date) -> str:
    """Stängningens text om stressgapet: hänvisning till senast granskade E_min, annars som förut (W7)."""
    check = reviewed_before(session, month)
    if check is None:
        return NOT_REVIEWED
    text = (f"E_min per {check.period_end}: {check.e_min_sek} kr (stressgap {check.stress_gap_sek} kr + likviditet "
            f"{check.liquidity_sek} kr), granskad av {check.reviewed_by}, kontroll {check.id}")
    if check.shortfall_sek > 0:
        text += f"; bolagskontot {check.company_balance_sek} kr, brist {check.shortfall_sek} kr"
    return text


def summary(check: ActuarialCheck | None) -> dict | None:
    """Kontrollen utan celler, för bolagskontots och stängningens sammanställningar."""
    if check is None:
        return None
    return {"check_id": str(check.id), "period_end": check.period_end.isoformat(), "version": check.version,
            "status": check.status, "e_min_sek": str(check.e_min_sek), "stress_gap_sek": str(check.stress_gap_sek),
            "liquidity_sek": str(check.liquidity_sek), "company_balance_sek": str(check.company_balance_sek),
            "shortfall_sek": str(check.shortfall_sek), "checks_passed": check.checks_passed,
            "reviewed_by": check.reviewed_by}


__all__ = ["KIND", "NOT_REVIEWED", "QUANTITIES", "BufferError", "Computation", "PartResult", "checks_present",
           "compute", "get", "latest", "review", "reviewed_before", "save", "stress_by_part", "stress_gap_text", "summary"]
