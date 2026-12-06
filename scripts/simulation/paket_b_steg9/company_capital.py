"""Paket B steg 9, efter punkt 7: granskning av E_min per 2026-11-30 (A8 G1) och påfyllning av bolagskontot.

Bakgrund: insättningen på 520 000 kr (B-057 Q6) gjordes 2026-12-06 före den första E_min. Utkastet till E_min per
2026-11-30 gav 3 071 077,66 kr och en brist på 2 551 077,66 kr. Karl valde 2026-12-06 att granska E_min först och
sedan boka 10 000 000 kr simulerat ägarkapital med hänvisning till den granskade kontrollen (PR-ITP1-028).

| Steg | Vad |
|---|---|
| `review` | `review_capital_buffer_check` (G1) för det senaste utkastet per 2026-11-30. Granskningen räknar om underlaget och visar E_min, bristen och kontrollerna |
| `deposit` | `register_company_capital` med 10 000 000 kr och hänvisning till den granskade E_min-kontrollen |
| `rerun` | `run_capital_buffer_check` per 2026-11-30 efter insättningen: ett nytt utkast som ska visa bristen 0 kr och granskas med `review` |
| `close-case` | `close_case` för kapitalärendet från den första kontrollen, med utfallet `no_action`, när den gällande granskade E_min har brist 0 kr |

Standard är granskning i en `READ ONLY`-transaktion; ingenting skrivs. Den skarpa körningen kräver backup, den
granskade summan och Karls separata OK.

    python scripts/simulation/paket_b_steg9/company_capital.py --step review                  # granskning
    python scripts/simulation/paket_b_steg9/company_capital.py --step review --apply --backup backups/<mapp> --reviewed-checksum <summa>

Databasen väljs med DATABASE_URL. Resultatet skrivs till huvudkatalogens
`logs/simulation/paket-b-steg9/company_capital_<steg>*_<dialekt>.json`.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from common import NOV_END, context, engine, read_only, require_backup, service, write

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--step", required=True, choices=("review", "deposit", "rerun", "close-case"))
parser.add_argument("--apply", action="store_true", help="Kör steget (annars bara granskning)")
parser.add_argument("--backup", type=Path, help="Backupmapp (manifest.json) tagen före steget")
parser.add_argument("--reviewed-checksum", help="review_checksum ur granskningen")
args = parser.parse_args()

from sqlalchemy import select  # noqa: E402

from models import Case  # noqa: E402
from services import capital_buffer as buffer  # noqa: E402
from services import valuation_bases as vb  # noqa: E402

AMOUNT = Decimal("10000000.00")
DECIDED_ON = date(2026, 12, 6)
REVIEW_NOTE = ("Granskad av Karl 2026-12-06 (G1): E_min per 2026-11-30 enligt PR-ITP1-028 godkänd. Bristen mot "
               "bolagskontots 520 000 kr täcks med en insättning på 10 000 000 kr simulerat ägarkapital.")
DOCUMENT_REF = "Karls beslut i chatten 2026-12-06: påfyllning över E_min per 2026-11-30 (PR-ITP1-028, A8)"
REASON = "Paket B steg 9: E_min per 2026-11-30 och bolagskontot (A8 G1, PR-ITP1-028)"
eng = engine()


def summary(check) -> dict:
    totals = check.content["totals"]
    return {"check_id": str(check.id), "period_end": check.period_end.isoformat(), "version": check.version,
            "status": check.status, "checksum": check.checksum, "checks_passed": check.checks_passed,
            "checks": [{"name": c["name"], "passed": c["passed"]} for c in check.content["checks"]],
            "totals": totals, "case_id": str(check.case_id) if check.case_id else None,
            "reviewed_by": check.reviewed_by}


with read_only(eng) as s:
    check = buffer.latest(s, NOV_END)
    if check is None:
        raise SystemExit("STOPP: ingen E_min-kontroll per 2026-11-30 – kör run_capital_buffer_check först")
    view = summary(check)
    fresh = buffer.compute(s, NOV_END)
    first = s.scalar(select(buffer.ActuarialCheck).where(buffer.ActuarialCheck.kind == buffer.KIND,
                                                         buffer.ActuarialCheck.period_end == NOV_END,
                                                         buffer.ActuarialCheck.version == 1))
    case = s.get(Case, first.case_id) if first is not None and first.case_id else None
    case_view = ({"case_number": case.case_number, "case_type": case.case_type, "status": case.status}
                 if case is not None else None)
    recomputed = fresh.checksum
if args.step == "review":
    if check.status != "draft":
        raise SystemExit(f"STOPP: kontrollen {check.id} är {check.status}; bara ett utkast kan granskas")
    if recomputed != check.checksum:
        raise SystemExit("STOPP: underlaget har ändrats sedan kontrollen räknades – kör kontrollen igen")
    if not check.checks_passed:
        raise SystemExit("STOPP: kontrollerna är inte godkända")
    t = view["totals"]
    note = REVIEW_NOTE if check.version == 1 else (
        f"Granskad av Karl {DECIDED_ON.isoformat()} (G1): E_min per 2026-11-30 enligt PR-ITP1-028 godkänd efter "
        f"påfyllningen, version {check.version}: E_min {t['e_min_sek']} kr mot bolagskontot "
        f"{t['company_balance_sek']} kr, brist {t['shortfall_sek']} kr.")
    body = {"check": view, "recomputed_checksum": recomputed, "note": note}
elif args.step == "close-case":
    if case_view is None or case_view["status"] == "closed":
        raise SystemExit(f"STOPP: inget öppet kapitalärende att stänga ({case_view})")
    if check.status != "reviewed" or Decimal(view["totals"]["shortfall_sek"]) != 0:
        raise SystemExit("STOPP: den gällande E_min är inte granskad med brist 0 kr")
    note = (f"Bristen ur E_min-kontrollen {first.id} (2 551 077,66 kr) är täckt: bolagskontot fylldes på med "
            f"10 000 000 kr 2026-12-06, och den granskade kontrollen {check.id} (version {check.version}) ger "
            f"brist 0 kr. Insättningen registrerades utan ärendenumret, därför no_action (B-059, tillägg 2026-12-06).")
    body = {"check": view, "case": case_view, "close": {"case_number": case_view["case_number"],
                                                        "outcome": "no_action", "closing_note": note}}
elif args.step == "rerun":
    if recomputed == check.checksum:
        raise SystemExit(f"STOPP: underlaget är oförändrat sedan kontrollen {check.id} – ingen ny kontroll behövs")
    body = {"previous": view, "new": {"checksum": recomputed, "checks_passed": fresh.checks_passed,
                                      "e_min_sek": str(fresh.e_min), "stress_gap_sek": str(fresh.stress_gap),
                                      "liquidity_sek": str(fresh.liquidity),
                                      "company_balance_sek": str(fresh.company_balance),
                                      "shortfall_sek": str(fresh.shortfall)}}
else:
    if check.status != "reviewed":
        raise SystemExit(f"STOPP: kontrollen {check.id} är {check.status}; granska E_min (--step review) först")
    body = {"check": view, "capital": {"amount_sek": str(AMOUNT), "decided_on": DECIDED_ON.isoformat(),
                                       "document_ref": DOCUMENT_REF, "emin_reference": str(check.id)}}
digest = vb.checksum({"step": args.step, **body})
preview = {"step": args.step, **body, "review_checksum": digest}
write(f"company_capital_{args.step}_preview", eng, preview)
print(json.dumps(preview, indent=2, ensure_ascii=False, default=str))
if not args.apply:
    print(f"GRANSKAT: kör med --apply --backup <mapp> --reviewed-checksum {digest} efter Karls OK")
    raise SystemExit(0)

require_backup(args.backup)
if args.reviewed_checksum != digest:
    raise SystemExit("Granskningssumman stämmer inte med underlaget – granska igen")
svc, ctx = service(eng), context(REASON)


def run(name: str, data: dict) -> dict:
    """Kör operationen; resultatet är `JsonResult` eller en Pydantic-modell (t.ex. `close_case`)."""
    output = svc.execute(name, ctx, data).output
    return output.payload if hasattr(output, "payload") else output.model_dump(mode="json")


if args.step == "review":
    data = {"check_id": str(check.id), "reviewed_checksum": check.checksum, "note": body["note"]}
    result = run("review_capital_buffer_check", data)
elif args.step == "close-case":
    result = run("close_case", body["close"])
elif args.step == "rerun":
    result = run("run_capital_buffer_check", {"period_end": NOV_END.isoformat()})
    if result["review_checksum"] != recomputed:
        raise SystemExit("STOPP: den sparade kontrollen har en annan summa än granskningen – läs den igen")
else:
    result = run("register_company_capital", body["capital"])
write(f"company_capital_{args.step}", eng, {"review_checksum": digest, "result": result})
print(json.dumps(result, indent=2, ensure_ascii=False, default=str)[:3000])
print(f"KÖRT: steget {args.step}")
