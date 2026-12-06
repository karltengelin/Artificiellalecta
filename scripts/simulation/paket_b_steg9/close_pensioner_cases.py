"""Paket B steg 9, efter punkt 7: stäng pensionärernas ärenden `payout_review` från novembers stängning (V6).

Novembers stängning gav ett ärende `payout_review` per person som passerat 66 utan plan. För de fyra
pensionärerna beslutades planerna i punkt 7 (`pensioners.py --phase start`), och frågan i deras ärenden är
därmed avgjord. Planerna registrerades utan ärendenumret, så `close_case` tillåter inte utfallet `approved`;
ärendena stängs med `no_action` och en anteckning som hänvisar till planen. Karl valde det 2026-12-06.

Skriptet väljer de öppna ärendena `payout_review` vars uttagsdel har en plan som gäller i december 2026. De
sju i kohorten saknar plan och begäran och står kvar öppna (V6: plan efter kundens begäran).

Standard är granskning i en `READ ONLY`-transaktion; ingenting skrivs. Den skarpa körningen kräver backup, den
granskade summan och Karls separata OK.

    python scripts/simulation/paket_b_steg9/close_pensioner_cases.py
    python scripts/simulation/paket_b_steg9/close_pensioner_cases.py --apply --backup backups/<mapp> --reviewed-checksum <summa>

Databasen väljs med DATABASE_URL. Resultatet skrivs till huvudkatalogens
`logs/simulation/paket-b-steg9/close_pensioner_cases*_<dialekt>.json`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from common import DECEMBER, context, engine, read_only, require_backup, service, write

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--apply", action="store_true", help="Stäng ärendena (annars bara granskning)")
parser.add_argument("--backup", type=Path, help="Backupmapp (manifest.json) tagen före körningen")
parser.add_argument("--reviewed-checksum", help="review_checksum ur granskningen")
args = parser.parse_args()

from sqlalchemy import select  # noqa: E402

from models import Case, InsuredPerson, PayoutPart  # noqa: E402
from services import payout_plans as plans  # noqa: E402
from services import valuation_bases as vb  # noqa: E402

EXPECTED = 4
REASON = "Paket B steg 9: pensionärernas ärenden payout_review efter beslutade planer (V6, B-057)"
FORMS = {"lifelong": "livsvarig", "fixed_term": "tidsbegränsad"}
eng = engine()

with read_only(eng) as s:
    cases = list(s.scalars(select(Case).where(Case.case_type == "payout_review", Case.status != "closed")
                           .order_by(Case.case_number)))
    in_force = {str(k): v for k, v in plans.plans_in_force(
        s, [c.details["payout_part_id"] for c in cases if c.details.get("payout_part_id")], DECEMBER).items()}
    close, keep = [], []
    for c in cases:
        person = s.get(InsuredPerson, c.insured_person_id)
        name = f"{person.first_name} {person.last_name}"
        plan = in_force.get(str(c.details.get("payout_part_id")))
        if plan is None:
            keep.append({"case_number": c.case_number, "name": name})
            continue
        part = s.get(PayoutPart, plan.payout_part_id)
        note = (f"Plan beslutad 2026-12-06 efter kundens begäran om start i december 2026 (B-057 punkt 7): "
                f"{FORMS.get(plan.form, plan.form)} plan för uttagsdel {part.part_number}, version {plan.version}, från "
                f"{plan.first_right.isoformat()}, M {plan.m_sek} kr. Planen registrerades utan ärendenumret, "
                f"därför no_action (V6).")
        close.append({"case_number": c.case_number, "name": name, "plan_id": str(plan.id),
                      "close": {"case_number": c.case_number, "outcome": "no_action", "closing_note": note}})
if len(close) != EXPECTED:
    raise SystemExit(f"STOPP: {len(close)} ärenden med plan, väntat {EXPECTED}: {[c['case_number'] for c in close]}")
body = {"close": close, "keep_open": keep}
digest = vb.checksum(body)
preview = {**body, "review_checksum": digest}
write("close_pensioner_cases_preview", eng, preview)
print(json.dumps(preview, indent=2, ensure_ascii=False, default=str))
if not args.apply:
    print(f"GRANSKAT: kör med --apply --backup <mapp> --reviewed-checksum {digest} efter Karls OK")
    raise SystemExit(0)

require_backup(args.backup)
if args.reviewed_checksum != digest:
    raise SystemExit("Granskningssumman stämmer inte med underlaget – granska igen")
svc, ctx = service(eng), context(REASON)
results = []
for item in close:
    output = svc.execute("close_case", ctx, item["close"]).output
    results.append(output.model_dump(mode="json"))
    print(f"Stängt: {item['case_number']} {item['name']}")
write("close_pensioner_cases", eng, {"review_checksum": digest, "results": results})
print(f"KÖRT: {len(results)} ärenden stängda, {len(keep)} står kvar öppna")
