"""Paket A period 2026-11, punkt 1: novemberlönernas filer, intag, godkännande och fakturering (B-046).

Karls val 2026-11-29 (P2–P3): SvenskIndustries AB #02 och TeknikNorden AB #01 lämnar var sin fil utan
avvikelser, med alla som betalar premie i november. De 35 från paket B steg 9 har fribrev och kommer inte med,
varken som rader eller som saknade rader (P1-PENSION-001 §12.1 Q2). Verklig kalender: filernas mottagningsdag
och fakturadagen är dagens datum, tidigast 2026-12-08; förfallodagen blir 30 dagar senare, nästa bankdag.

Standard är granskning i en `READ ONLY`-transaktion: simulatorns filer, intagets validering med
förhandsberäknad premie, kontrollen av de 35 och av läget efter oktober, och granskningssumman. Ingenting skrivs.
Den skarpa körningen tar emot filerna (samma fil igen ger samma intag, fall 6; samma referens med ändrat
innehåll stoppas, fall 7), godkänner dem med intagets kontrollsumma och fakturerar perioden.

    python scripts/simulation/period_2026_11/intake_and_invoicing.py                     # granskning
    python scripts/simulation/period_2026_11/intake_and_invoicing.py --apply --backup backups/<mapp> --reviewed-checksum <summa>

Granskning och skarp körning görs samma dag, eftersom summan binder filernas mottagningsdag. Databasen väljs med
DATABASE_URL. Resultatet skrivs till huvudkatalogens `logs/simulation/paket-a-2026-11/`.
"""
from __future__ import annotations

import argparse
import copy
import json
from datetime import date, timedelta

import common as c

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
c.add_common_arguments(parser, "Ta emot, godkänn och fakturera (annars bara granskning)")
args = parser.parse_args()

from sqlalchemy import func, select

from models import Employer, InsuredPerson, Invoice, SalaryFile
from services.errors import ServiceError
from services.operations.salary_files import SalaryFileInput, _validate, file_checksum
from simulation.counterparties import salary_file
from utils.bank_calendar import next_bank_day

CHANGING = {"salary_files", "salary_reports", "premium_transactions", "invoices", "invoice_lines", "cases",
            "operation_events"}


def sixty_six(pnr: str) -> date:
    return date(int(pnr[:4]) + 66, int(pnr[4:6]), 1)


def review(eng, day: date) -> tuple[dict, dict]:
    """Granskningen och simulatorns filer. Skriver ingenting."""
    fribrev = c.fribrev_population()
    files, out, problems = {}, {}, []
    with c.read_only(eng) as s, c.at(day):
        state = c.receivables(s)
        problems += c.october_problems(state)
        done = []
        for org, scenario in c.salary_scenarios().items():
            employer = s.scalar(select(Employer).where(Employer.org_number == org))
            if employer is None:
                problems.append(f"{org}: arbetsgivaren finns inte")
                continue
            if s.scalar(select(SalaryFile.id).where(SalaryFile.employer_id == employer.id,
                                                    SalaryFile.period_month == c.PERIOD)):
                done.append(org)
                continue
            if s.scalar(select(Invoice.id).where(Invoice.employer_id == employer.id,
                                                 Invoice.period_month == c.PERIOD)):
                problems.append(f"{org}: faktura för {c.PERIOD:%Y-%m} finns redan")
            sim = salary_file(s, org, c.PERIOD, received_date=day, seed=c.SEED, scenario=scenario)
            rows = SalaryFileInput.model_validate(sim.payload).rows
            validation = _validate(s, employer, c.PERIOD, rows)
            pnrs = {r.personal_id_number for r in rows}
            missing = {m["personal_id_number"] for m in validation["missing"]}
            in_file_fribrev = sorted((pnrs | missing) & fribrev)
            at_employer = s.scalar(select(func.count()).select_from(InsuredPerson).where(
                InsuredPerson.employer_id == employer.id, InsuredPerson.personal_id_number.in_(fribrev)))
            summary = validation["summary"]
            if summary["deviations"] or summary["missing"]:
                problems.append(f"{org}: {summary['deviations']} avvikande och {summary['missing']} saknade rader "
                                f"– filen ska vara utan avvikelser (P3)")
            if in_file_fribrev:
                problems.append(f"{org}: {len(in_file_fribrev)} av de 35 med fribrev finns i filen eller som saknade")
            files[org] = sim
            out[org] = {
                "name": c.EMPLOYERS[org], "reference": sim.reference, "file_checksum": sim.payload["checksum"],
                "rows": len(rows), "summary": summary,
                "fribrev_at_employer": at_employer, "fribrev_in_file": in_file_fribrev,
                "premium_zero_66": sorted(p for p in pnrs if sixty_six(p) <= c.PERIOD),
                "turns_66_in_december": sorted(p for p in pnrs if sixty_six(p) == c.DECEMBER),
                "expected_due_date": next_bank_day(day + timedelta(days=30)).isoformat(),
            }
        if done and len(done) != len(c.EMPLOYERS):
            problems.append(f"Bara {done} har en fil för {c.PERIOD:%Y-%m} – delvis körd punkt")
    body = {"day": day.isoformat(), "period": c.PERIOD.isoformat(), "seed": c.SEED, "employers": out,
            "already_done": done, "october": state, "problems": problems}
    body["review_checksum"] = c.checksum({k: v for k, v in body.items() if k != "already_done"})
    return body, files


def apply(eng, day: date, preview: dict, files: dict) -> dict:
    log: dict = {"day": day.isoformat(), "period": c.PERIOD.isoformat(), "review_checksum": preview["review_checksum"],
                 "employers": {}}
    before = c.counts(eng)
    for org, sim in files.items():
        sim.write(c.OUT)
        entry = log["employers"][org] = {"reference": sim.reference}
        view = c.call(eng, day, "import_salary_file", sim.payload)
        sm = view.summary
        entry["intake"] = {"file_id": str(view.file_id), "valid": sm.valid, "deviations": sm.deviations,
                           "missing": sm.missing, "premium_preview_sek": str(sm.premium_preview_sek)}
        print(f"{org}: intag {sm.valid} giltiga, {sm.deviations} avvikande, {sm.missing} saknade, "
              f"förhandsberäknat {sm.premium_preview_sek} kr")
        assert (sm.valid, sm.deviations, sm.missing) == (preview["employers"][org]["summary"]["valid"], 0, 0)

        again = c.call(eng, day, "import_salary_file", sim.payload)  # fall 6
        entry["fall6_same_file"] = again.file_id == view.file_id
        assert entry["fall6_same_file"]

        changed = copy.deepcopy(sim.payload)  # fall 7: samma referens, ändrat innehåll
        row = next(r for r in changed["rows"] if r["pensionable_salary_sek"] not in ("0.00", "0"))
        row["pensionable_salary_sek"] = f"{float(row['pensionable_salary_sek']) + 100:.2f}"
        changed["checksum"] = file_checksum(org, c.PERIOD, changed["file_reference"], day, changed["rows"])
        try:
            c.call(eng, day, "import_salary_file", changed)
            entry["fall7_conflict"] = "INGEN KONFLIKT"
        except ServiceError as exc:
            entry["fall7_conflict"] = f"{type(exc).__name__}: {exc}"
        print(f"  fall 7: {entry['fall7_conflict'][:100]}")
        assert entry["fall7_conflict"].startswith(("ConflictError", "BlockedError"))

        decision = c.call(eng, day, "approve_salary_file", {"employer_org_number": org,
                                                             "file_reference": sim.reference,
                                                             "expected_digest": view.review_digest})
        entry["approval"] = decision.model_dump(mode="json")
        print(f"  godkänd: {decision.salary_reports} löneunderlag, {decision.premium_rows} premierader, "
              f"{decision.premium_total_sek} kr, {len(decision.cases)} ärenden")
        assert not decision.cases

    for org in files:
        run = c.call(eng, day, "create_invoice", {"employer_org_number": org, "period_month": c.PERIOD.isoformat()})
        [inv] = run.invoices
        log["employers"][org]["invoice"] = {"number": inv.invoice_number, "total_sek": str(inv.total_sek),
                                            "invoice_date": inv.invoice_date.isoformat(),
                                            "due_date": inv.due_date.isoformat(), "ocr": inv.ocr_reference,
                                            "lines": len(inv.lines), "skipped": len(run.skipped)}
        print(f"{org}: {inv.invoice_number} {inv.total_sek} kr, {len(inv.lines)} rader, fakturadag {inv.invoice_date}, "
              f"förfaller {inv.due_date}, OCR {inv.ocr_reference}")
        assert inv.due_date.isoformat() == preview["employers"][org]["expected_due_date"] and not run.skipped
        again = c.call(eng, day, "create_invoice", {"employer_org_number": org, "period_month": c.PERIOD.isoformat()})
        log["employers"][org]["invoice_again_new"] = len(again.invoices)
        assert not again.invoices

    log["row_delta"] = c.delta(before, c.counts(eng))
    print("ändrade radantal:", log["row_delta"])
    assert set(log["row_delta"]) <= CHANGING, set(log["row_delta"]) - CHANGING
    return log


eng = c.engine()
day = c.business_day(eng, args.as_of, c.INTAKE_EARLIEST)
preview, files = review(eng, day)
c.write("intake_preview", eng, preview)
print(json.dumps({k: v for k, v in preview.items() if k != "october"}, indent=2, ensure_ascii=False, default=str))
if preview["already_done"] and not files:
    print(f"Filerna för {c.PERIOD:%Y-%m} finns redan – ingen ny effekt")
    raise SystemExit(0)
if preview["problems"]:
    raise SystemExit("STOPP: " + "; ".join(preview["problems"]))
if not args.apply:
    print(f"GRANSKAT: kör med --apply --backup <mapp> --reviewed-checksum {preview['review_checksum']} efter Karls OK")
    raise SystemExit(0)

c.require_backup(args.backup)
c.require_reviewed(preview, args.reviewed_checksum)
result = apply(eng, day, preview, files)
print("KÖRT; logg", c.write("intake", eng, result))
