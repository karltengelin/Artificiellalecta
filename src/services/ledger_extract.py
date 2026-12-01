"""Värderingens datautdrag ur den operativa journalen: källan `ledger` (paket B steg 2, B-047 punkt 4, B-042).

A6 (`services.valuation.compute_valuation`) läser journalen med `source="ledger"` i stället för att
rekonstruera S-04 ur premiehistoriken (P1-PENSION-001 §6, PB4). Utdraget har samma form som S-04
(`ValuationExtract`), så värderingen, segmenten och kontrollerna är oförändrade:

- **Kapital** per försäkring är summan av kundkapitalets spår på dess uttagsdelar per dagen.
- **Garantidelar** är journalens gällande versioner: P_j, mottagning, grund, A_g och G_j. Ursprungets
  referens är premieraden för S-04 och allokeringen för paket A.
- **Historik:** månadssummor och flöden före övergången kommer ur det sparade S-04-utdraget som
  verifikationen pekar ut; ingen historik bokas om. Månader efter övergången kommer ur journalens
  stängningar (steg 3): månadssummorna ur varje månads gällande version och flödena ur kapitalposterna.
  Avkastningsgrunden är den sist stängda månadens AVK.
- **Per uttagsdel (A8 steg a, B-059 punkt 1):** en försäkring med en plan som gäller månaden efter dagen,
  eller med en del i utbetalning eller paus, värderas per del (`services.payout_valuation`): garantidelarna
  omräknade till planen, golvet och kapitalet per del (`ExtractPolicy.payout_parts`).
- **Ej beräknat:** försäkringarna som inte fördes över, med S-04:s orsak, försäkringar med en avslutad del
  och delar i utbetalning eller paus utan gällande plan.

Journalen ger ett utdrag bara för en dag den har ett stängt läge för: det ingående läget per
2026-10-31 och varje stängd månads slut (steg 3). Andra dagar blockeras.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from analytics.portfolio_snapshot import birth_date
from models import (
    InsuredPerson,
    LedgerCapitalEntry,
    LedgerGuaranteePart,
    Policy,
    PolicyState,
    ValuationBasis,
    ValuationExtractRecord,
)
from services import capital_ledger as cl
from services import payout_valuation as pv
from services import valuation_bases as vb
from services.payout_parts import parts_by_policy, summary_state
from services.valuation_extract import (
    CALCULATED_STATES,
    NOT_CALCULATED,
    PAYOUT_REASONS,
    CapitalFlows,
    ExtractError,
    ExtractPayoutPart,
    ExtractPolicy,
    GuaranteePart,
    MonthTotals,
    NotCalculated,
    Plan,
    QualityCheck,
    ValuationExtract,
    extract_checksum,
    month_end,
)
from skills.calculation import actuarial_annuity as aa

SOURCE = "ledger"
ZERO = Decimal("0.00")


def covered_dates(session: Session) -> list[date]:
    """Dagarna journalen har ett stängt läge för: det ingående läget och de stängda månaderna."""
    batch = cl.opening_batch(session)
    return [batch.period_end, *cl.closed_month_ends(session)] if batch is not None else []


def _closed_months(session: Session, valuation_date: date) -> list[dict]:
    """De stängda månadernas gällande sammanställningar till och med dagen, i ordning."""
    return [cl.effective_batch(session, end).content for end in cl.closed_month_ends(session)
            if end <= valuation_date]


def _month_totals(content: dict) -> MonthTotals:
    t = content["totals"]
    return MonthTotals(month=date.fromisoformat(content["month"]), rate=Decimal(content["return_basis"]["rate"]),
                       fee_rate=Decimal(content["parameters"]["fee_rate"]),
                       tax_rate=Decimal(content["parameters"]["tax_rate"]), opening=Decimal(t["opening_sek"]),
                       returns=Decimal(t["returns_sek"]), fees=Decimal(t["fees_sek"]), taxes=Decimal(t["taxes_sek"]),
                       fees_waived=Decimal(t["fees_waived_sek"]), taxes_waived=Decimal(t["taxes_waived_sek"]),
                       premiums=Decimal(t["premiums_sek"]), closing=Decimal(t["closing_sek"]))


def _flows_after(session: Session, opening_end: date, valuation_date: date) -> dict:
    """Kapitalflöden per försäkring ur journalens poster efter det ingående läget, till och med dagen."""
    rows = session.execute(
        select(LedgerCapitalEntry.payout_part_id, LedgerCapitalEntry.reason, func.sum(LedgerCapitalEntry.amount_sek))
        .where(LedgerCapitalEntry.account == cl.CUSTOMER, LedgerCapitalEntry.month > opening_end,
               LedgerCapitalEntry.month <= valuation_date.replace(day=1))
        .group_by(LedgerCapitalEntry.payout_part_id, LedgerCapitalEntry.reason)).all()
    policy_of = cl.policy_of_parts(session, {part for part, _, _ in rows})
    out: dict = defaultdict(lambda: defaultdict(lambda: ZERO))
    for part, reason, total in rows:
        out[policy_of[part]][reason] += Decimal(total).quantize(Decimal("0.01"))
    return out


def _opening_extract(session: Session, batch) -> ValuationExtract:
    record = session.get(ValuationExtractRecord, batch.extract_id)
    if record is None or record.checksum != batch.extract_checksum:
        raise ExtractError("Det sparade S-04-utdraget som journalen öppnades med saknas")
    extract = ValuationExtract.model_validate(record.content)
    if extract_checksum(extract) != batch.extract_checksum:
        raise ExtractError("Det sparade S-04-utdraget har ändrat innehåll")
    return extract


def build_ledger_extract(session: Session, valuation_date: date) -> ValuationExtract:
    """Bygger värderingens utdrag ur journalen per ett månadsslut (källan `ledger`). Skriver ingenting."""
    if valuation_date != month_end(valuation_date):
        raise ExtractError("Värderingsdatumet ska vara ett månadsslut")
    batch = cl.opening_batch(session)
    if batch is None:
        raise ExtractError("Kapitaljournalen har inget ingående läge – övergången från S-04 är inte gjord")
    try:
        cl.verify_opening(session, batch)
    except cl.LedgerError as exc:
        raise ExtractError(str(exc)) from exc
    if valuation_date not in covered_dates(session):
        raise ExtractError(f"Journalen har inget stängt läge per {valuation_date}; den har "
                           f"{', '.join(map(str, covered_dates(session)))}. Månadsstängningen byggs i paket B steg 3")
    opening = _opening_extract(session, batch)

    parts = cl.guarantee_parts(session, valuation_date)
    found_tracks = cl.tracks(session, valuation_date)
    policy_of = cl.policy_of_parts(session, {r.payout_part_id for r in parts})
    g_by_policy, c_by_policy = defaultdict(list), defaultdict(lambda: ZERO)
    for row in parts:
        g_by_policy[policy_of[row.payout_part_id]].append(row)
    for t in found_tracks:
        c_by_policy[t.policy_id] += t.balance
    journal_policies = set(g_by_policy) | set(c_by_policy)

    policies = session.execute(
        select(Policy.id, InsuredPerson.personal_id_number).join(InsuredPerson, InsuredPerson.id == Policy.insured_person_id)
        .where(Policy.start_date <= valuation_date).order_by(Policy.id)).all()
    db_ids = {str(p) for p, _ in policies}
    states = defaultdict(list)
    for policy_id, state in session.execute(select(PolicyState.policy_id, PolicyState.state).where(
            PolicyState.valid_from <= valuation_date,
            (PolicyState.valid_to.is_(None)) | (PolicyState.valid_to >= valuation_date))):
        states[str(policy_id)].append(state)
    payout = parts_by_policy(session, [p for p, _ in policies], on=valuation_date)
    payout = {str(k): v for k, v in payout.items()}
    flows_before = {p.policy_id: p.flows for p in opening.policies}
    closed_months = _closed_months(session, valuation_date)
    flows_after = _flows_after(session, batch.period_end, valuation_date)
    not_transferred = [NotCalculated.model_validate(n) for n in batch.content["not_transferred"]]

    # A8 steg a (B-059 punkt 1): försäkringar med beslutad plan eller del i utbetalning värderas per del
    part_rows, parts_of_policy = defaultdict(list), defaultdict(set)
    for row in parts:
        part_rows[row.payout_part_id].append(row)
        parts_of_policy[policy_of[row.payout_part_id]].add(row.payout_part_id)
    for t in found_tracks:
        parts_of_policy[t.policy_id].add(t.payout_part_id)
    plans = pv.plans_for(session, [p for own in parts_of_policy.values() for p in own], valuation_date)
    births = {str(p): birth_date(pnr) for p, pnr in policies}
    candidates = {}
    for key, own in parts_of_policy.items():
        reason = PAYOUT_REASONS.get(summary_state(payout.get(key, [])))
        born = births.get(key)
        if reason == "terminated" or born is None:
            continue
        planned = any(p in plans for p in own) or any(r.plan_kind == "plan" for r in g_by_policy.get(key, []))
        if planned:  # utan plan behåller en del i utbetalning S-04:s skäl som förut
            candidates.update({p: born if born.day == 1 else born.replace(day=2) for p in own})
    per_part = pv.part_plans(session, valuation_date, candidates, part_rows, found_tracks, plans) if candidates else {}

    problems, out, not_calculated = [], [], list(not_transferred)
    for policy_id, pnr in policies:
        key = str(policy_id)
        if key not in journal_policies:
            continue
        born = birth_date(pnr)
        if born is None:
            problems.append(f"{key}: födelsedatum saknas")
            continue
        reason = PAYOUT_REASONS.get(summary_state(payout.get(key, [])))
        own = parts_of_policy.get(key, set())
        by_part = bool(own) and all(p in per_part for p in own)
        if reason == "terminated" or (reason is not None and not by_part):
            # En försäkring som inte fördes över men senare fått premie på en ej startad del redovisas en gång
            if key not in {n.policy_id for n in not_transferred}:
                not_calculated.append(NotCalculated(policy_id=key, reason=NOT_CALCULATED[reason]))
            continue
        found = states.get(key, [])
        if len(found) != 1 or found[0] not in CALCULATED_STATES:
            problems.append(f"{key}: {'inget läge' if not found else 'motstridiga eller okända lägen'}")
            continue
        flows = flows_before.get(key, CapitalFlows(premiums=ZERO, returns=ZERO, fees=ZERO, taxes=ZERO))
        if key in flows_after:  # avgift och skatt är negativa poster i journalen men positiva flöden i utdraget
            after = flows_after[key]
            flows = CapitalFlows(premiums=flows.premiums + after["premium"], returns=flows.returns + after["return"],
                                 fees=flows.fees - after["fee"], taxes=flows.taxes - after["tax"])
        if by_part:
            mine = sorted((per_part[p] for p in own), key=lambda x: x.part_number)
            views = {v.part_number: v.state for v in payout.get(key, [])}
            if any(views.get(x.part_number) == "ended" for x in mine):
                not_calculated.append(NotCalculated(policy_id=key, reason=NOT_CALCULATED["terminated"]))
                continue
            if any(views.get(x.part_number) in ("in_payout", "paused") and not x.planned for x in mine):
                not_calculated.append(NotCalculated(policy_id=key, reason=NOT_CALCULATED["payout_without_plan"]))
                continue
            first = aa.first_month_after(valuation_date)
            guarantee = [GuaranteePart(premium_id=cl.origin_ref(r.source), period_month=r.source.period_month,
                                       received_month=r.source.received_month, premium=r.source.premium_sek,
                                       basis=r.source.basis_code, factor=r.factor, guarantee=r.guarantee,
                                       payout_part=x.part_number) for x in mine for r in x.rows]
            out.append(ExtractPolicy(
                policy_id=key, birth_month=f"{born:%Y-%m}", born_on_first=born.day == 1, state=found[0],
                plan=Plan(kind="payout_parts", start=min(max(x.schedule.first_right, first) for x in mine)),
                guarantee_parts=guarantee, capital=c_by_policy.get(key, ZERO), flows=flows, source=SOURCE,
                payout_parts=[ExtractPayoutPart(part_number=x.part_number, planned=x.planned,
                                                schedule=x.schedule.plain(), floor=x.floor,
                                                floor_rights=x.floor_rights, capital=x.capital) for x in mine]))
            continue
        model_birth = born if born.day == 1 else born.replace(day=2)
        rows = sorted(g_by_policy.get(key, []), key=lambda r: (r.received_month, cl.origin_ref(r)))
        guarantee = [GuaranteePart(premium_id=cl.origin_ref(r), period_month=r.period_month,
                                   received_month=r.received_month, premium=r.premium_sek, basis=r.basis_code,
                                   factor=r.factor, guarantee=r.guarantee_sek_per_month) for r in rows]
        out.append(ExtractPolicy(policy_id=key, birth_month=f"{born:%Y-%m}", born_on_first=born.day == 1,
                                 state=found[0], plan=Plan(kind="reference_lifelong",
                                                           start=aa.reference_start(model_birth, valuation_date)),
                                 guarantee_parts=guarantee, capital=c_by_policy.get(key, ZERO), flows=flows,
                                 source=SOURCE))
    outside = len(db_ids - journal_policies - {n.policy_id for n in not_transferred})

    used = sorted({(r.basis_code, r.basis_checksum) for r in parts})
    if closed_months:
        avk = closed_months[-1]["return_basis"]
        bases = {avk["code"]: avk["checksum"]}
    else:
        bases = {code: digest for code, digest in opening.bases.items() if vb.family_of(code) == "AVK-SIM"}
    bases.update(dict(used))
    months = [*opening.months, *(_month_totals(c) for c in closed_months)]
    versions = {name: sorted({*opening.parameters.get(name, []),
                              *(v for c in closed_months for v in c["parameters"][name])})
                for name in ("capital_fee_rate", "customer_tax_rate")}
    checks = _checks(session, batch, valuation_date, months, out, not_calculated, outside, problems, used,
                     len(policies), found_tracks)
    extract = ValuationExtract(valuation_date=valuation_date, source=SOURCE, bases=dict(sorted(bases.items())),
                               parameters=versions, policies=out, not_calculated=not_calculated,
                               outside_population=outside, months=months, checks=checks,
                               approved=all(c.passed for c in checks))
    extract.checksum = extract_checksum(extract)
    return extract


def _checks(session, batch, valuation_date, months, out, not_calculated, outside, problems, used, db_policies,
            found_tracks) -> list[QualityCheck]:
    accounted = len(out) + len(not_calculated) + outside + len(problems)
    checks = [
        QualityCheck(name="ingående läge", passed=True,
                     detail=f"Verifikationen {batch.checksum[:12]} med S-04 {batch.extract_checksum[:12]} och "
                            "godkända kontroller"),
        QualityCheck(name="antal försäkringar", passed=accounted == db_policies,
                     detail=f"{len(out)} i utdraget, {len(not_calculated)} ej beräknade, {outside} utan garanti och "
                            f"kapital och {len(problems)} med fel, mot {db_policies} försäkringar i beståndet"),
        QualityCheck(name="fullständiga uppgifter", passed=not problems,
                     detail="; ".join(problems[:5]) or "Alla försäkringar i journalen har födelsedag och ett läge"),
    ]
    known = {r.code: r.checksum for r in session.scalars(select(ValuationBasis).where(
        ValuationBasis.code.in_([code for code, _ in used])))}
    wrong = [code for code, digest in used if known.get(code) != digest]
    for code in known:
        try:
            vb.verify_checksum(session.scalar(select(ValuationBasis).where(ValuationBasis.code == code)))
        except vb.BasisError:
            wrong.append(code)
    checks.append(QualityCheck(name="kända grunder", passed=not wrong,
                               detail=", ".join(sorted(set(wrong))) or "Varje garantidel har en antagen grund med "
                                                                       "oförändrad kontrollsumma"))
    negative = [x.policy_id for x in out if x.capital < 0 or any(g.guarantee < 0 for g in x.guarantee_parts)]
    negative += [t.policy_id for t in found_tracks if t.balance < 0]
    checks.append(QualityCheck(name="inga negativa belopp", passed=not negative,
                               detail=", ".join(sorted(set(negative))[:5]) or "Inget negativt C, spår eller G_j"))
    # §6.2 p. 5: en premie får aldrig ge både ett S-04-ursprung och ett ursprung ur paket A
    s04 = select(LedgerGuaranteePart.premium_transaction_id).where(LedgerGuaranteePart.origin_kind == "s04_premium")
    double = session.scalar(select(func.count()).select_from(LedgerGuaranteePart).where(
        LedgerGuaranteePart.origin_kind == "payment_allocation", LedgerGuaranteePart.value_date <= valuation_date,
        LedgerGuaranteePart.premium_transaction_id.in_(s04)))
    checks.append(QualityCheck(name="en källa per premie", passed=not double,
                               detail=f"{double} premierader har både S-04-ursprung och allokering" if double else
                               "Ingen premie finns både som S-04-ursprung och som allokering i paket A"))
    final = sum((x.capital for x in out), ZERO)
    closing = months[-1].closing if months else ZERO
    excluded = sum((t.balance for t in found_tracks if t.policy_id not in {x.policy_id for x in out}), ZERO)
    ok = final + excluded == closing
    what = "S-04:s utgående" if valuation_date == batch.period_end else "månadsstängningens utgående"
    checks.append(QualityCheck(name="kapitalavstämning", passed=ok,
                               detail=f"ΣC = {final + excluded} kr ur journalens spår mot {what} {closing} kr" if ok
                               else f"ΣC {final} kr + {excluded} kr utanför utdraget avviker från {closing} kr"))
    return checks


__all__ = ["SOURCE", "build_ledger_extract", "covered_dates"]
