"""Paket A period 2026-11, punkt 2 och 3: förfallobevakningen för oktobers rester (fall 17, PR-ITP1-017).

Bevakningen (`check_overdue_invoices`) körs inte av ärendearbetaren. Här körs den med verklig kalender:
tidigast 2026-12-09 ger den ett ärende `payment_overdue` för SvenskIndustries rest 15 362,24 kr på INV-000001
(förfallodag 2026-12-08), och tidigast 2026-12-15 ett för INV-000003, 1 392,12 kr (förfallodag 2026-12-14).
Samma dag igen ger ingen ny effekt. Efter 30 dagars dröjsmål eskaleras ärendet till operatören; med Karls val P5
betalas resterna före det (`bank_payments.py`). Ingen avgift, ränta, uppsägning eller ändrad garanti.

Standard är granskning i en `READ ONLY`-transaktion: vilka debetfakturor som är förfallna, det öppna beloppet
och vad bevakningen skulle göra (nytt ärende, eskalering eller inget), med granskningssumman. En förfallen faktura
som inte hör till oktobers rester stoppar punkten.

    python scripts/simulation/period_2026_11/check_overdue.py                     # granskning
    python scripts/simulation/period_2026_11/check_overdue.py --apply --backup backups/<mapp> --reviewed-checksum <summa> --executor codex

Utföraren anges uttryckligen i loggens motivering. Utelämnad utförare lämnar motiveringen utan namn.

Databasen väljs med DATABASE_URL. Resultatet skrivs till `logs/simulation/paket-a-2026-11/check_overdue_<dag>_*.json`.
"""
from __future__ import annotations

import argparse
import json
from datetime import date

import common as c

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
c.add_common_arguments(parser, "Kör bevakningen (annars bara granskning)")
parser.add_argument("--executor", choices=tuple(c.EXECUTORS), help="Utförare som anges i körmotiveringen")
args = parser.parse_args()

from sqlalchemy import select

from models import Case, Invoice
from services.operations.invoices import ESCALATION_DAYS, _open_amount

CHANGING = {"cases", "operation_events"}


def review(eng, day: date) -> dict:
    planned, problems = [], []
    with c.read_only(eng) as s, c.at(day):
        state = c.receivables(s)
        problems += c.october_problems(state)
        for invoice in s.scalars(select(Invoice).where(Invoice.invoice_type == "debit", Invoice.due_date < day)
                                 .order_by(Invoice.invoice_number)):
            open_sek = _open_amount(s, invoice)
            if open_sek <= 0:
                continue
            days = (day - invoice.due_date).days
            case = s.scalar(select(Case).where(Case.case_type == "payment_overdue",
                                               Case.employer_id == invoice.employer_id,
                                               Case.source_reference == invoice.invoice_number))
            if case is None:
                action = "created"
            elif days >= ESCALATION_DAYS and case.status != "closed" and not case.details.get("escalated"):
                action = "escalated"
            else:
                action = "none"
            planned.append({"invoice": invoice.invoice_number, "due_date": invoice.due_date.isoformat(),
                            "days_overdue": days, "open_sek": str(open_sek), "action": action,
                            "case": case.case_number if case else None})
            if invoice.invoice_number not in c.OCTOBER_OPEN:
                problems.append(f"{invoice.invoice_number} är förfallen men hör inte till oktobers rester")
    body = {"day": day.isoformat(), "overdue": planned, "october": state, "problems": problems}
    body["review_checksum"] = c.checksum(body)
    return body


eng = c.engine()
day = c.business_day(eng, args.as_of, c.OVERDUE_EARLIEST)
preview = review(eng, day)
c.write(f"check_overdue_preview_{day:%Y%m%d}", eng, preview)
print(json.dumps({k: v for k, v in preview.items() if k != "october"}, indent=2, ensure_ascii=False, default=str))
if preview["problems"]:
    raise SystemExit("STOPP: " + "; ".join(preview["problems"]))
if not any(p["action"] != "none" for p in preview["overdue"]):
    print("Inget nytt att bevaka i dag – ingen ny effekt")
    raise SystemExit(0)
if not args.apply:
    print(f"GRANSKAT: kör med --apply --backup <mapp> --reviewed-checksum {preview['review_checksum']} efter Karls OK")
    raise SystemExit(0)

c.require_backup(args.backup)
c.require_reviewed(preview, args.reviewed_checksum)
before = c.counts(eng)
result = c.call(eng, day, "check_overdue_invoices", {}, executor=args.executor)
for a in result.actions:
    print(f"{a.invoice_number}: {a.action} {a.case_number}, {a.days_overdue} dagar, {a.open_sek} kr")
want = sorted((p["invoice"], p["action"]) for p in preview["overdue"] if p["action"] != "none")
assert sorted((a.invoice_number, a.action) for a in result.actions) == want, (result.actions, want)
row_delta = c.delta(before, c.counts(eng))
print("ändrade radantal:", row_delta)
assert set(row_delta) <= CHANGING, set(row_delta) - CHANGING
print("KÖRT; logg", c.write(f"check_overdue_{day:%Y%m%d}", eng,
                            {**result.model_dump(mode="json"), "review_checksum": preview["review_checksum"],
                             "row_delta": row_delta}))
