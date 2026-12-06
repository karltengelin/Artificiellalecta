"""Paket B steg 9: skrivskyddad genomgång av ärendena `payout_review` från novembers stängning (V6, B-057 Q1).

Novembers stängning gav ett ärende per person som passerat 66 utan plan: de 7 i kohorten födda 1959–1960 och
de 4 pensionärerna. Skriptet listar varje ärende med status, försäkring, uttagsdel, 66-årsmånad, delens läge,
plan som gäller i december, registrerade begäranden, kundkapital C per 2026-11-30 och personens övriga öppna pensionsärenden och
skrivoperationer som utförts med ärendenumret (det som avgör om utfallet `approved` är möjligt).

Allt läses i en `READ ONLY`-transaktion. Ingenting skrivs utom körloggen.

    python scripts/simulation/paket_b_steg9/review_cases.py

Databasen väljs med DATABASE_URL. Resultatet skrivs till huvudkatalogens `logs/simulation/paket-b-steg9/`.
Utskriften och loggen innehåller namn men inga personnummer.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from decimal import Decimal

from common import DECEMBER, NOV_END, engine, read_only, write

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
args = parser.parse_args()

from sqlalchemy import select

from models import Case, InsuredPerson, OperationEventRecord, PayoutPart, PayoutPartState, PayoutRequest, Policy
from services import capital_ledger as cl
from services import payout_plans as plans
from services.pension_desk import PENSION_CASE_TYPES

eng = engine()
with read_only(eng) as s:
    cases = list(s.scalars(select(Case).where(Case.case_type == "payout_review").order_by(Case.case_number)))
    balance: dict[str, Decimal] = defaultdict(Decimal)
    for t in cl.tracks(s, NOV_END):
        balance[str(t.payout_part_id)] += t.balance
    part_ids = [c.details.get("payout_part_id") for c in cases]
    in_force = plans.plans_in_force(s, [p for p in part_ids if p], DECEMBER)
    in_force = {str(k): v for k, v in in_force.items()}
    rows = []
    for c in cases:
        person = s.get(InsuredPerson, c.insured_person_id)
        policy = s.get(Policy, c.policy_id) if c.policy_id else None
        part_id = c.details.get("payout_part_id")
        part = s.scalar(select(PayoutPart).where(PayoutPart.id == part_id)) if part_id else None
        state = s.scalar(select(PayoutPartState).where(PayoutPartState.payout_part_id == part_id,
                                                       PayoutPartState.valid_to.is_(None))) if part_id else None
        requests = [{"kind": r.kind, "change_month": r.change_month.isoformat()}
                    for r in s.scalars(select(PayoutRequest).where(PayoutRequest.insured_person_id == person.id))]
        others = [f"{o.case_number} {o.case_type} {o.status}" for o in s.scalars(
            select(Case).where(Case.insured_person_id == person.id, Case.id != c.id,
                               Case.case_type.in_(PENSION_CASE_TYPES), Case.status != "closed"))]
        plan = in_force.get(str(part_id))
        executed = sorted({e for e in s.scalars(select(OperationEventRecord.operation).where(
            OperationEventRecord.case_id == c.case_number, OperationEventRecord.outcome == "executed",
            OperationEventRecord.kind.in_(("write", "external"))))})
        rows.append({
            "case_number": c.case_number, "status": c.status, "outcome": getattr(c, "outcome", None),
            "received_date": c.received_date.isoformat(), "name": f"{person.first_name} {person.last_name}",
            "person_status": person.status, "policy_number": policy.policy_number if policy else None,
            "part_number": part.part_number if part else None, "reason": c.details.get("reason"),
            "sixty_six_month": c.details.get("sixty_six_month"),
            "part_state": state.state if state else None, "state_from": state.valid_from.isoformat() if state else None,
            "plan": None if plan is None else {"form": plan.form, "first_right": plan.first_right.isoformat(),
                                               "m_sek": str(plan.m_sek)},
            "requests": requests, "capital_c_2026_11_30": str(balance.get(str(part_id), Decimal("0.00"))),
            "other_open_cases": others, "executed_with_case_number": executed})

path = write("review_cases", eng, {"cases": rows})
for r in rows:
    plan = r["plan"]
    print(f"{r['case_number']}  {r['status']:<11} {r['name']:<22} {r['policy_number']} del {r['part_number']}  "
          f"66: {r['sixty_six_month']}  läge: {r['part_state']} ({r['state_from']})  C: {r['capital_c_2026_11_30']}  "
          f"plan: {plan['form'] + ' från ' + plan['first_right'] + ', M ' + plan['m_sek'] if plan else '-'}  "
          f"begäran: {len(r['requests'])}  andra öppna: {', '.join(r['other_open_cases']) or '-'}  "
          f"utfört med ärendenumret: {', '.join(r['executed_with_case_number']) or '-'}")
print(f"\n{len(rows)} ärenden payout_review. Logg: {path}")
