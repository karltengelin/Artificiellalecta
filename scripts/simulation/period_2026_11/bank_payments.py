"""Paket A period 2026-11, punkt 4: bankfilen med novembers betalningar och oktobers sena rester (B-046).

Karls val 2026-11-29:
- P4: SvenskIndustries AB #02 och TeknikNorden AB #01 betalar novemberfakturan i sin helhet dagen efter
  fakturadagen. TeknikNordens överbetalning från oktober (36 261,66 kr, CASE-000011) ligger kvar på
  avstämningskontot och rörs inte.
- P5: SvenskIndustries betalar oktobers rester sent, efter påminnelsen: två dagar efter respektive förfallodag,
  det vill säga INV-000001:s rest 15 362,24 kr med bankdag 2026-12-10 och INV-000003, 1 392,12 kr, med bankdag
  2026-12-16. Efter betalningen stängs påminnelseärendena `payment_overdue` som `no_action`.

Allt kommer i en bankfil per dagens datum, tidigast 2026-12-16. Fall 15 provas som i oktober: samma fil igen och
samma händelser i en andra fil med egen referens ger inga nya händelser eller allokeringar. Alla betalningar har
mottagningsdag i december och bokas därför i decembers månadsstängning (paket B, tidigast 2027-01-01).

Standard är granskning i en `READ ONLY`-transaktion: filen, facit, ärendena som ska stängas och
granskningssumman. Ingenting skrivs.

    python scripts/simulation/period_2026_11/bank_payments.py                     # granskning
    python scripts/simulation/period_2026_11/bank_payments.py --apply --backup backups/<mapp> --reviewed-checksum <summa>

Granskning och skarp körning görs samma dag (filens referens och innehåll följer dagen). Databasen väljs med
DATABASE_URL. Resultatet skrivs till huvudkatalogens `logs/simulation/paket-a-2026-11/`.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from decimal import Decimal

import common as c

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
c.add_common_arguments(parser, "Importera bankfilen och stäng påminnelseärendena (annars bara granskning)")
args = parser.parse_args()

from sqlalchemy import select

from models import Case, Employer, Invoice
from services.operations.payments import bank_file_checksum
from simulation.counterparties import BANK_SOURCE, VERSION, bank_file

CHANGING = {"bank_events", "payment_allocations", "operation_events"}
CLOSING_NOTE = ("Arbetsgivaren betalade resten av {invoice} efter påminnelsen, {amount} kr med bankdag {day} "
                "(bankfil {file}). Fakturan är betald; ingen avgift eller ränta (PR-ITP1-017).")


def review(eng, day: date) -> tuple[dict, dict | None]:
    problems = []
    with c.read_only(eng) as s, c.at(day):
        state = c.receivables(s)
        november = {}
        for org in c.EMPLOYERS:
            inv = s.scalar(select(Invoice).join(Employer, Employer.id == Invoice.employer_id).where(
                Employer.org_number == org, Invoice.period_month == c.PERIOD, Invoice.invoice_type == "debit"))
            if inv is None:
                problems.append(f"{org}: ingen faktura för {c.PERIOD:%Y-%m} – kör intake_and_invoicing.py först")
            else:
                november[org] = {"invoice": inv.invoice_number, "total_sek": str(inv.total_sek),
                                 "open_sek": str(state["open"].get(inv.invoice_number, Decimal("0.00")))}
        if november and all(Decimal(v["open_sek"]) == 0 for v in november.values()) \
                and not any(n in state["open"] for n in c.OCTOBER_OPEN):
            return {"day": day.isoformat(), "already_done": True, "november": november}, None
        problems += c.october_problems(state)
        reminders = {}
        for number in c.OCTOBER_OPEN:
            case = s.scalar(select(Case).where(Case.case_type == "payment_overdue", Case.source_reference == number))
            if case is None:
                problems.append(f"Påminnelseärendet för {number} saknas – kör check_overdue.py först")
            else:
                reminders[number] = {"case": case.case_number, "status": case.status}
        nov = bank_file(s, c.PERIOD, c.november_behaviours(), as_of=day, seed=c.SEED)
        octo = bank_file(s, c.OCTOBER, c.october_behaviours(), as_of=day, seed=c.SEED)
    for sim in (nov, octo):
        if sim.facit["pending"]:
            problems.append(f"väntande betalningar efter filens dag: {sim.facit['pending']}")
    events = sorted(nov.payload["events"] + octo.payload["events"], key=lambda e: (e["received_date"], e["event_id"]))
    reference = f"SIM{VERSION}-BANK-{day:%Y%m%d}-S{c.SEED}"
    payload = {"source_system": BANK_SOURCE, "file_reference": reference,
               "checksum": bank_file_checksum(BANK_SOURCE, reference, events), "events": events}
    facit = {"events": nov.facit["events"] + octo.facit["events"], "as_of": day.isoformat(),
             "total_sek": str(sum((Decimal(e["amount_sek"]) for e in events), Decimal(0)))}
    by_invoice = {f["invoice"]: Decimal(f["amount_sek"]) for f in facit["events"]}
    want = {v["invoice"]: Decimal(v["open_sek"]) for v in november.values()} | c.OCTOBER_OPEN
    if by_invoice != want or len(events) != len(want):
        problems.append(f"filens betalningar {by_invoice} stämmer inte med de öppna fakturorna {want}")
    if any(f["expected"] != "allocated" for f in facit["events"]):
        problems.append("alla händelser ska fördelas på fakturarader")
    body = {"day": day.isoformat(), "already_done": False, "file": reference, "file_checksum": payload["checksum"],
            "events": events, "facit": facit, "november": november, "reminders": reminders, "october": state,
            "problems": problems}
    body["review_checksum"] = c.checksum(body)
    return body, payload


def apply(eng, day: date, preview: dict, payload: dict) -> dict:
    (c.OUT / f"{payload['file_reference']}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False),
                                                              encoding="utf-8")
    (c.OUT / f"{payload['file_reference']}.facit.json").write_text(
        json.dumps({"facit": preview["facit"]}, indent=2, ensure_ascii=False), encoding="utf-8")
    log = {"day": day.isoformat(), "file": payload["file_reference"], "review_checksum": preview["review_checksum"]}
    before = c.counts(eng)
    n = len(payload["events"])
    first = c.call(eng, day, "import_bank_file", payload)
    log["first"] = first.model_dump(mode="json")
    print(f"bankfilen: {first.new_events} nya, {first.allocated_sek} kr fördelat, {first.unallocated_sek} kr på "
          f"avstämningskontot, {first.paid_premium_rows} premierader betalda")
    assert (first.new_events, first.unallocated_sek) == (n, 0)
    assert Decimal(first.allocated_sek) == Decimal(preview["facit"]["total_sek"])

    again = c.call(eng, day, "import_bank_file", payload)  # samma fil igen
    log["same_file_again"] = again.model_dump(mode="json", include={"new_events", "already_received"})
    assert (again.new_events, again.already_received) == (0, n)

    second_ref = f"{payload['file_reference']}-B"  # fall 15: samma händelser i en annan fil
    second = {**payload, "file_reference": second_ref,
              "checksum": bank_file_checksum(payload["source_system"], second_ref, payload["events"])}
    (c.OUT / f"{second_ref}.json").write_text(json.dumps(second, indent=2, ensure_ascii=False), encoding="utf-8")
    dup = c.call(eng, day, "import_bank_file", second)
    log["fall15_second_file"] = dup.model_dump(mode="json", include={"file_reference", "new_events",
                                                                      "already_received", "allocated_sek"})
    print(f"fall 15, {second_ref}: {dup.new_events} nya, {dup.already_received} redan mottagna")
    assert (dup.new_events, dup.already_received) == (0, n)

    received = {e["event_id"]: e["received_date"] for e in payload["events"]}
    paid_on = {f["invoice"]: (f["amount_sek"], received[f["event_id"]]) for f in preview["facit"]["events"]}
    closed = []
    for number, reminder in preview["reminders"].items():
        if reminder["status"] == "closed":
            continue
        amount, paid_day = paid_on[number]
        note = CLOSING_NOTE.format(invoice=number, amount=amount, day=paid_day, file=payload["file_reference"])
        result = c.call(eng, day, "close_case", {"case_number": reminder["case"], "outcome": "no_action",
                                                 "closing_note": note}, reminder["case"])
        closed.append(result.model_dump(mode="json"))
        print(f"stängt: {result.case_number} {result.outcome}")
    log["closed"] = closed
    log["row_delta"] = c.delta(before, c.counts(eng))
    print("ändrade radantal:", log["row_delta"])
    assert set(log["row_delta"]) <= CHANGING, set(log["row_delta"]) - CHANGING
    return log


eng = c.engine()
day = c.business_day(eng, args.as_of, c.BANK_EARLIEST)
preview, payload = review(eng, day)
c.write("bank_preview", eng, preview)
print(json.dumps({k: v for k, v in preview.items() if k != "october"}, indent=2, ensure_ascii=False, default=str))
if preview["already_done"]:
    print("Fakturorna är redan betalda – ingen ny effekt")
    raise SystemExit(0)
if preview["problems"]:
    raise SystemExit("STOPP: " + "; ".join(preview["problems"]))
if not args.apply:
    print(f"GRANSKAT: kör med --apply --backup <mapp> --reviewed-checksum {preview['review_checksum']} efter Karls OK")
    raise SystemExit(0)

c.require_backup(args.backup)
c.require_reviewed(preview, args.reviewed_checksum)
result = apply(eng, day, preview, payload)
print("KÖRT; logg", c.write("bank", eng, result))
