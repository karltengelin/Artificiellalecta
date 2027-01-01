"""Paket B steg 9 punkt 8: prognos för decembers stängning innan AVK-SIM-2026-03 är antagen (B-057 Q5).

`paket_b_steg3/close_month.py` blockeras tills decembers AVK är antagen. Det här skriptet räknar samma
stängning (`month_close.plan_month`) med serien ur `adopt_avk_december.py`:s granskning, som bara finns i
minnet. Allt läses i en `READ ONLY`-transaktion som rullas tillbaka. Det finns inget `--apply`.

Resultatet är en prognos och ersätter inte granskningen: stängningen bokas bara med `review_checksum` ur
`close_month.py`, körd efter att AVK är antagen.

    python scripts/simulation/paket_b_steg9/adopt_avk_december.py --rate 0.002      # skriver seriens granskning
    python scripts/simulation/paket_b_steg9/preview_december_close.py

Databasen väljs med DATABASE_URL. Resultatet skrivs till huvudkatalogens `logs/simulation/paket-b-steg9/`.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from common import DEC_END, DECEMBER, OUT, engine, read_only, write

argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()

from sqlalchemy import select

from models import InsuredPerson, PayoutPart, Policy, PolicyBenefit
from services import month_close as mc
from services import valuation_bases as vb
from services.operations.common import today
from simulation import pension_population as pop

eng = engine()
preview = json.loads((OUT / f"adopt_avk_december_preview_{eng.dialect.name}.json").read_text(encoding="utf-8"))
content = vb.normalize("return_series", preview["assumptions"])
if vb.checksum(content) != preview["content_checksum"]:
    raise SystemExit("STOPP: seriens granskning stämmer inte med sin kontrollsumma – kör adopt_avk_december.py igen")
rates = {date.fromisoformat(m["month"]): Decimal(m["rate"]) for m in content["months"]}
basis = SimpleNamespace(code=preview["code"], checksum=preview["content_checksum"], assumptions=content)


def assumed_returns(session, valuation_date, months):
    if valuation_date != DEC_END or months != [DECEMBER]:
        raise SystemExit(f"STOPP: oväntad avkastningsfråga {valuation_date} {months}")
    return basis, rates


mc._returns = assumed_returns  # bara i den här processen
with read_only(eng) as s:
    plan = mc.plan_month(s, DECEMBER, today())
    names = {m.personal_id_number: m for m in pop.PENSIONERS}
    owner = {str(part): names[pnr] for part, pnr in s.execute(
        select(PayoutPart.id, InsuredPerson.personal_id_number)
        .join(PolicyBenefit, PolicyBenefit.id == PayoutPart.benefit_id)
        .join(Policy, Policy.id == PolicyBenefit.policy_id)
        .join(InsuredPerson, InsuredPerson.id == Policy.insured_person_id)
        .where(InsuredPerson.personal_id_number.in_(list(names)))).all()}
    summary = plan.summary()
    claims = [{k: v for k, v in row.items()} for row in plan.claim_rows]
    company_case, review_cases = plan.company_case, plan.review_cases

gross: dict[str, Decimal] = {}
for row in claims:
    member = owner.get(str(row["payout_part_id"]))
    name = f"{member.first_name} {member.last_name}" if member else f"okänd del {row['payout_part_id']}"
    gross[name] = gross.get(name, Decimal(0)) + Decimal(str(row["gross_sek"]))
write("preview_december_close", eng, {**summary, "gross_per_person": gross, "company_case": company_case,
                                      "review_cases": review_cases})
print(json.dumps({"return_basis": summary["return_basis"], "totals": summary["totals"],
                  "pension": summary.get("pension"), "payout": summary.get("payout"),
                  "premiums": {k: v for k, v in summary["premiums"].items() if k != "additions"},
                  "standard_start_pending": len(summary.get("standard_start_pending") or []),
                  "gross_per_person": gross, "gross_total": sum(gross.values(), Decimal(0)),
                  "company_case": company_case, "review_cases": len(review_cases),
                  "problems": summary["problems"]}, indent=1, ensure_ascii=False, default=str))
for c in summary["controls"]:
    print(f"  {'OK ' if c['passed'] else 'FEL'} {c['step']}: {c['detail']}")
print("PROGNOS godkänd" if plan.passed else "PROGNOS: hinder eller avvikande kontroller")
raise SystemExit(0 if plan.passed else 1)
