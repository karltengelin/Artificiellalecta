"""Skrivskyddad kontroll av paket A:s period 2026-11 efter varje punkt (B-046, P1-PREMIE-001 §7).

    python scripts/simulation/period_2026_11/verify.py --phase intake    # efter punkt 1
    python scripts/simulation/period_2026_11/verify.py --phase overdue   # efter punkt 2 och 3
    python scripts/simulation/period_2026_11/verify.py --phase bank      # efter punkt 4

Alla faser kontrollerar novembers filer, premier och fakturor (fall 1–3, 6–7, 18), att de 35 med fribrev inte
finns med, att CASE-000011 och avstämningskontots 36 261,66 kr är orörda, att novembers allokeringar är
oförändrade och att inbetalt = fördelat + avstämningskonto. Faserna lägger till läget efter respektive punkt:
`intake` – fakturerat och obetalt; `overdue` – ett påminnelseärende per förfallen rest från oktober och ingen
eskalering; `bank` – allt betalt, påminnelserna stängda, inga dubbla händelser (fall 15), inga öppna
fordringar och vad decembers månadsstängning väntas boka.

Läser körloggarna i `logs/simulation/paket-a-2026-11/` och skriver `verify_<fas>_<dialekt>.json`. Avslutas med
kod 1 om någon kontroll faller.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import common as c

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--phase", choices=("intake", "overdue", "bank"), required=True)
parser.add_argument("--as-of", type=date.fromisoformat,
                    help="Simulerad dag ÅÅÅÅ-MM-DD (bara SQLite och svc_test, aldrig Lakebase)")
args = parser.parse_args()

from sqlalchemy import func, select

from models import (
    BaseAmount,
    Case,
    Employer,
    InsuredPerson,
    Invoice,
    InvoiceLineRecord,
    Policy,
    PolicyBenefit,
    PremiumTransaction,
    SalaryFile,
    SalaryReport,
)
from models.bank import BankEvent, PaymentAllocation
from utils.bank_calendar import next_bank_day

C = Decimal("0.01")
checks: list[tuple[str, bool, str]] = []


def check(name, ok, detail=""):
    checks.append((name, bool(ok), str(detail)))
    print(f"{'OK  ' if ok else 'FEL '} {name}" + (f" – {detail}" if detail else ""))


def cents(x: Decimal) -> Decimal:
    return Decimal(x).quantize(C, ROUND_HALF_UP)


def total(values) -> Decimal:
    return sum((Decimal(v) for v in values), Decimal(0)).quantize(C)


def expected_premium(salary: Decimal, pnr: str, ceiling: Decimal) -> Decimal:
    born = date(int(pnr[:4]), int(pnr[4:6]), 1)
    if not (date(born.year + 25, born.month, 1) <= c.PERIOD < date(born.year + 66, born.month, 1)):
        return Decimal("0.00")
    return cents(min(salary, ceiling) * Decimal("0.045")) + cents(max(salary - ceiling, 0) * Decimal("0.30"))


def luhn_ok(s: str) -> bool:
    digits = [int(ch) * (2 if i % 2 else 1) for i, ch in enumerate(reversed(s))]
    return sum(d - 9 if d > 9 else d for d in digits) % 10 == 0


eng = c.engine()
if args.as_of is not None and not c.simulated_day_allowed(eng):
    raise SystemExit("STOPP: --as-of godtas bara i SQLite och i svc_test, aldrig i Lakebase")
day = args.as_of or date.today()
intake = c.read("intake", eng)
fribrev = c.fribrev_population()

with c.read_only(eng) as s, c.at(day):
    ibb = s.scalar(select(BaseAmount.income_base_amount_sek).where(BaseAmount.year == c.PERIOD.year))
    ceiling = Decimal(ibb) * Decimal("7.5") / 12
    state = c.receivables(s)
    november_invoices = {}
    for org, entry in intake["employers"].items():
        emp = s.scalar(select(Employer).where(Employer.org_number == org))
        print(f"\n== {emp.name} ({org})")
        files = s.scalars(select(SalaryFile).where(SalaryFile.employer_id == emp.id,
                                                   SalaryFile.period_month == c.PERIOD)).all()
        check("en fil för 2026-11, godkänd; samma fil igen gav samma intag (fall 6)",
              len(files) == 1 and files[0].status == "approved" and entry["fall6_same_file"],
              f"{len(files)} fil(er), {files[0].file_reference if files else '-'}")
        check("samma referens med ändrat innehåll stoppades (fall 7)",
              entry["fall7_conflict"].startswith(("ConflictError", "BlockedError")), entry["fall7_conflict"][:90])
        rows = files[0].content["rows"]
        file_pnrs = {r["personal_id_number"] for r in rows}
        check("ingen av de 35 med fribrev finns i filen", not (file_pnrs & fribrev),
              f"{len(file_pnrs)} rader, {len(file_pnrs & fribrev)} av de 35")
        reports = s.execute(select(SalaryReport, InsuredPerson.personal_id_number)
                            .join(InsuredPerson, InsuredPerson.id == SalaryReport.insured_person_id)
                            .where(SalaryReport.employer_id == emp.id, SalaryReport.period_month == c.PERIOD)).all()
        by_pnr = {pnr: r for r, pnr in reports}
        check("ett löneunderlag per rad, från filen med källa employer",
              set(by_pnr) == file_pnrs and all(r.source == "employer" and (r.source_reference or "")
                                                .startswith(files[0].file_reference) for r in by_pnr.values()),
              f"{len(by_pnr)} löneunderlag")
        prem = s.execute(select(PremiumTransaction, InsuredPerson.personal_id_number)
                         .join(PolicyBenefit, PolicyBenefit.id == PremiumTransaction.benefit_id)
                         .join(Policy, Policy.id == PolicyBenefit.policy_id)
                         .join(InsuredPerson, InsuredPerson.id == Policy.insured_person_id)
                         .where(PremiumTransaction.period_month == c.PERIOD,
                                InsuredPerson.employer_id == emp.id)).all()
        check("en premierad per löneunderlag, typ premium",
              sorted(p for _, p in prem) == sorted(by_pnr) and {p.transaction_type for p, _ in prem} == {"premium"},
              f"{len(prem)} premierader")
        wrong = [(pnr, p.amount_sek) for p, pnr in prem
                 if p.amount_sek != expected_premium(by_pnr[pnr].pensionable_salary_sek, pnr, ceiling)]
        check("premien = 4,5 % upp till 7,5 IBB/12 + 30 % över, inom åldersfönstret (fall 1, 2, 18)", not wrong,
              f"avvikelser {wrong[:3]}" if wrong else f"premiesumma {total(p.amount_sek for p, _ in prem)}")
        check("premien spåras till löneunderlagets id och version",
              all((p.calculation_basis.get("salary_report") or {}).get("id") == str(by_pnr[pnr].id)
                  for p, pnr in prem))
        invs = s.scalars(select(Invoice).where(Invoice.employer_id == emp.id, Invoice.period_month == c.PERIOD)).all()
        inv = invs[0] if invs else None
        lines = s.scalars(select(InvoiceLineRecord).where(InvoiceLineRecord.invoice_id == inv.id)).all() if inv else []
        positive = {p.id: p for p, _ in prem if p.amount_sek > 0}
        check("en debetfaktura; fakturering igen gav ingen ny",
              len(invs) == 1 and inv.invoice_type == "debit" and entry["invoice_again_new"] == 0,
              inv.invoice_number if inv else "-")
        check("fakturaraderna = premieraderna med belopp > 0; summan stämmer (fall 3)",
              inv is not None and {ln.premium_transaction_id for ln in lines} == set(positive)
              and inv.total_sek == total(ln.amount_sek for ln in lines) == total(p.amount_sek for p in positive.values()),
              f"{len(lines)} rader, {inv.total_sek if inv else '-'} kr")
        check("förfallodag = fakturadag + 30 dagar, nästa bankdag; OCR med kontrollsiffra",
              inv is not None and inv.due_date == next_bank_day(inv.invoice_date + timedelta(days=30))
              and luhn_ok(inv.ocr_reference), f"{inv.invoice_date} till {inv.due_date}" if inv else "-")
        deviations = s.scalar(select(func.count()).select_from(Case).where(
            Case.employer_id == emp.id, Case.period_month == c.PERIOD, Case.case_type == "salary_file_deviation"))
        check("inga avvikelseärenden för november (P3)", deviations == 0, deviations)
        if inv is not None:
            november_invoices[inv.invoice_number] = (inv, [p for p in positive.values()])

    print("\n== Gemensamt")
    events = s.scalars(select(BankEvent)).all()
    allocs = s.scalars(select(PaymentAllocation)).all()
    event_day = {e.id: e.received_date for e in events}
    on_lines = total(a.amount_sek for a in allocs if a.kind == "invoice_line")
    check("CASE-000011 öppet och avstämningskontot oförändrat (Karls beslut 2026-11-14)",
          (state["suspense_case"] or {}).get("status") not in (None, "closed") and state["suspense_sek"] == c.SUSPENSE_SEK,
          f"{state['suspense_case']}, {state['suspense_sek']} kr")
    in_november = total(a.amount_sek for a in allocs if a.kind == "invoice_line"
                        and date(2026, 11, 1) <= event_day[a.bank_event_id] <= date(2026, 11, 30))
    check("allokeringarna med mottagningsdag i november oförändrade", in_november == c.NOVEMBER_ALLOCATED,
          f"{in_november} kr")
    received = total(e.amount_sek for e in events)
    check("inbetalt = fördelat + avstämningskonto", received == on_lines + state["suspense_sek"],
          f"{received} = {on_lines} + {state['suspense_sek']}")
    reminders = {cs.source_reference: cs for cs in s.scalars(select(Case).where(Case.case_type == "payment_overdue"))}

    if args.phase in ("intake", "overdue"):
        print(f"\n== Läget efter {'intaget' if args.phase == 'intake' else 'bevakningen'}")
        check("novembers premierader är invoiced och fakturorna obetalda",
              all({p.status for p in rows_} == {"invoiced"} and state["open"].get(n) == inv.total_sek
                  for n, (inv, rows_) in november_invoices.items()))
        october = {n: v for n, v in state["open"].items() if n in c.OCTOBER_OPEN}
        check("oktobers rester står kvar öppna", october == c.OCTOBER_OPEN, october)
        overdue = {n for n in c.OCTOBER_OPEN if s.scalar(select(Invoice.due_date).where(Invoice.invoice_number == n)) < day}
        if args.phase == "intake":
            check("inga påminnelseärenden än", not reminders, sorted(reminders))
        else:
            check("ett öppet påminnelseärende per förfallen rest, inget för annat",
                  set(reminders) == overdue and all(r.status != "closed" for r in reminders.values()),
                  {n: r.case_number for n, r in reminders.items()})
            check("påminnelsernas belopp = resterna; ingen eskalering före 30 dagar",
                  all(Decimal(r.details["open_sek"]) == c.OCTOBER_OPEN[n] and not r.details.get("escalated")
                      and r.assigned_to is None for n, r in reminders.items()),
                  {n: (r.details["open_sek"], r.details["days_overdue"]) for n, r in reminders.items()})
            check("novembers fakturor är inte förfallna",
                  all(inv.due_date >= day for inv, _ in november_invoices.values()))
    else:
        print("\n== Läget efter bankdelen")
        bank = c.read("bank", eng)
        mine = [e for e in events if e.file_reference == bank["file"]]
        check("bankfilens händelser registrerade en gång, ingen ur andra filen (fall 15)",
              len(mine) == bank["first"]["new_events"]
              and not [e for e in events if e.file_reference == f"{bank['file']}-B"],
              f"{len(mine)} händelser")
        check("alla händelser har mottagningsdag i december",
              all(c.DECEMBER <= e.received_date <= c.DECEMBER_END for e in mine),
              sorted({e.received_date.isoformat() for e in mine}))
        keys = Counter(a.allocation_key for a in allocs)
        check("inga dubbla allokeringar", max(keys.values()) == 1, f"{len(allocs)} allokeringar")
        mine_ids = {e.id for e in mine}
        check("hela filen fördelad på fakturarader", total(a.amount_sek for a in allocs if a.bank_event_id in mine_ids
                                                           and a.kind == "invoice_line") == total(e.amount_sek for e in mine))
        for n, (inv, rows_) in november_invoices.items():
            days = {event_day[a.bank_event_id] for a in allocs if a.invoice_id == inv.id and a.kind == "invoice_line"}
            check(f"{n}: betald, premieraderna paid med mottagningsdagen",
                  n not in state["open"] and {p.status for p in rows_} == {"paid"}
                  and {p.paid_date for p in rows_} == days and len(days) == 1, f"{sorted(days)}")
        check("oktobers rester betalda", not any(n in state["open"] for n in c.OCTOBER_OPEN))
        check("påminnelseärendena stängda som no_action",
              set(reminders) == set(c.OCTOBER_OPEN)
              and all((r.status, r.outcome) == ("closed", "no_action") for r in reminders.values()),
              {n: (r.case_number, r.status, r.outcome) for n, r in reminders.items()})
        check("inga öppna fordringar", not state["open"], state["open"])
        unmatched = s.scalar(select(func.count()).select_from(Case).where(Case.case_type == "payment_unmatched"))
        check("inga nya betalningsärenden (bara CASE-000011)", unmatched == 1, unmatched)
        december = total(a.amount_sek for a in allocs if a.kind == "invoice_line"
                         and c.DECEMBER <= event_day[a.bank_event_id] <= c.DECEMBER_END)
        want = total([inv.total_sek for inv, _ in november_invoices.values()] + list(c.OCTOBER_OPEN.values()))
        check("decembers stängning väntas boka novembers fakturor + oktobers rester", december == want,
              f"{december} kr")

ok = sum(1 for _, good, _ in checks if good)
print(f"\n{ok} av {len(checks)} kontroller godkända")
c.write(f"verify_{args.phase}", eng, {"day": day.isoformat(), "passed": ok, "total": len(checks),
                                      "checks": [{"name": n, "ok": g, "detail": d} for n, g, d in checks]})
sys.exit(0 if ok == len(checks) else 1)
