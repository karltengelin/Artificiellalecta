"""Gemensamt för körskripten för paket A:s andra operativa period, 2026-11 (novemberlönerna, B-046).

Allt som gäller just perioden står här: period, spärrdatum, arbetsgivare, filernas scenario och
betalningsmönstren (Karls val P1–P5 2026-11-29, "Ja, bygg så"). Nästa period kan kopiera mappen och byta
den här filen. Oktoberskripten i `period_2026_10/` ändras inte; de är körloggen för den perioden.

Skripten importerar verksamhetskoden ur `src/` i den checkout de ligger i. Utdata, simulerade filer och facit
skrivs till huvudkatalogens `logs/simulation/paket-a-2026-11/`, även när skriptet körs från en worktree.

Ordningen i Lakebase, med verklig kalender. Varje skrivande punkt kräver Karls separata OK i chatten, en
färsk backup (`scripts/maintenance/backup_database.py`) och samordning enligt AGENTS.md §4.5:

1. tidigast 2026-12-08: `intake_and_invoicing.py` – filer, intag, godkännande och fakturor;
2. tidigast 2026-12-09: `check_overdue.py` – påminnelseärende för INV-000001 (rest 15 362,24 kr);
3. tidigast 2026-12-15: `check_overdue.py` – påminnelseärende för INV-000003 (1 392,12 kr);
4. tidigast 2026-12-16: `bank_payments.py` – novembers betalningar och SvenskIndustries sena betalning av
   oktobers rester, samma händelser igen (fall 15) och stängning av påminnelseärendena;
5. `verify.py --phase intake|overdue|bank` (skrivskyddad) efter varje punkt.

Granskningen är standard och sker i en `READ ONLY`-transaktion. Den skarpa körningen kräver
`--apply --backup <mapp> --reviewed-checksum <summa>`, och summan binder dagen och innehållet som granskades.
`--as-of` (simulerad dag) godtas bara i SQLite och i den isolerade testdatabasen (`svc_test`), aldrig i Lakebase.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "src"))


def _main_checkout() -> Path:
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=REPO_ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    return Path(common).parent


OUT = _main_checkout() / "logs" / "simulation" / "paket-a-2026-11"
OUT.mkdir(parents=True, exist_ok=True)

PERIOD = date(2026, 11, 1)
OCTOBER = date(2026, 10, 1)
SEED = 2026
#: Spärrdatum (verklig kalender, samma mönster som oktober: 2026-11-08 och 2026-11-14)
INTAKE_EARLIEST = date(2026, 12, 8)
OVERDUE_EARLIEST = date(2026, 12, 9)
BANK_EARLIEST = date(2026, 12, 16)
#: Decembers stängning bokar allokeringar med mottagningsdag senast månadsslutet (stoppunkten S3)
DECEMBER, DECEMBER_END = date(2026, 12, 1), date(2026, 12, 31)

SVENSKINDUSTRIES, TEKNIKNORDEN = "5553972661", "5507466372"
#: P2: samma två arbetsgivare som i oktober
EMPLOYERS = {SVENSKINDUSTRIES: "SvenskIndustries AB #02", TEKNIKNORDEN: "TeknikNorden AB #01"}
#: P5: arbetsgivaren som betalar oktobers rester sent, två dagar efter respektive förfallodag
LATE_PAYER = SVENSKINDUSTRIES
LATE_DAYS = 2

#: Läget i Lakebase efter oktober (designstoppet P1-PREMIE-001, ATT_GORA paket A steg 8). Kontrolleras före varje punkt.
OCTOBER_OPEN = {"INV-000001": Decimal("15362.24"), "INV-000003": Decimal("1392.12")}
SUSPENSE_CASE = "CASE-000011"
SUSPENSE_SEK = Decimal("36261.66")
#: Allokerat på fakturarader med mottagningsdag i november (fall 37, novembers premier)
NOVEMBER_ALLOCATED = Decimal("51623.90")

REASON = "Paket A period 2026-11 (B-046, P1-PREMIE-001), efter Karls godkännande."
EXECUTORS = {"codex": "Codex", "claude": "Claude"}


def operation_reason(executor: str | None = None) -> str:
    """Ange utförare uttryckligen när den är känd. Utelämnad uppgift ger ingen namngiven utförare."""
    if executor is None:
        return REASON
    if executor not in EXECUTORS:
        raise ValueError(f"Okänd utförare {executor!r}")
    return f"{REASON} Utförare är {EXECUTORS[executor]}."


def salary_scenarios():
    """P3: filerna utan avvikelser – alla premiebetalande i november med aktuell lön."""
    from simulation.counterparties import SalaryScenario

    return {org: SalaryScenario() for org in EMPLOYERS}


def november_behaviours():
    """P4: båda betalar hela beloppet dagen efter fakturadagen."""
    from simulation.counterparties import PaymentBehaviour

    return {org: PaymentBehaviour(kind="on_time", days_after_invoice=1) for org in EMPLOYERS}


def october_behaviours():
    """P5: oktobers rester betalas sent, efter påminnelsen."""
    from simulation.counterparties import PaymentBehaviour

    return {LATE_PAYER: PaymentBehaviour(kind="late", days_late=LATE_DAYS)}


def fribrev_population() -> set[str]:
    """De 35 från paket B steg 9 (fribrev); de ska inte finnas i novembers filer (P1-PENSION-001 §12.1 Q2)."""
    from simulation.pension_population import MEMBERS

    return {m.personal_id_number for m in MEMBERS}


# --- databas, dag och granskning -------------------------------------------------------------------


def engine():
    from utils.db import make_engine

    return make_engine()


def simulated_day_allowed(eng) -> bool:
    """Simulerad dag bara i SQLite eller i den isolerade testdatabasen, aldrig i Lakebase."""
    if eng.dialect.name == "sqlite":
        return True
    from sqlalchemy.engine import make_url

    def same(a, b) -> bool:
        return bool(a and b) and make_url(a).render_as_string(hide_password=False) == \
            make_url(b).render_as_string(hide_password=False)

    url = eng.url.render_as_string(hide_password=False)
    return same(url, os.environ.get("SERVICES_TEST_POSTGRES_URL")) and not same(url, os.environ.get("DATABASE_URL"))


def business_day(eng, as_of: date | None, earliest: date) -> date:
    """Dagens datum, eller `--as-of` där det är tillåtet. Stoppar före spärrdatumet."""
    if as_of is not None and not simulated_day_allowed(eng):
        raise SystemExit("STOPP: --as-of godtas bara i SQLite och i svc_test, aldrig i Lakebase")
    day = as_of or date.today()
    if day < earliest:
        raise SystemExit(f"STOPP: tidigast {earliest} (i dag {day})")
    return day


@contextmanager
def at(day: date):
    """Operationernas affärsdag (`services.operations.common.today`)."""
    from services.operations.common import business_day as _business_day

    with _business_day(day):
        yield


@contextmanager
def read_only(eng):
    """En session i en `READ ONLY`-transaktion som alltid rullas tillbaka."""
    from sqlalchemy.orm import Session

    with eng.connect() as conn:
        if eng.dialect.name == "postgresql":
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
        with Session(bind=conn) as session:
            yield session
        conn.rollback()


def require_backup(path: Path | None) -> Path:
    manifest = path / "manifest.json" if path else None
    if manifest is None or not manifest.is_file():
        raise SystemExit("Ange --backup med en backupmapp från scripts/maintenance/backup_database.py "
                         "(manifest.json saknas)")
    return manifest


def checksum(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
                          .encode("utf-8")).hexdigest()


def require_reviewed(review: dict, reviewed: str | None) -> None:
    if reviewed != review["review_checksum"]:
        raise SystemExit("STOPP: underlaget har ändrats sedan granskningen (eller --reviewed-checksum saknas) – "
                         "granska igen")


def call(eng, day: date, operation: str, data: dict, case_id: str | None = None, *, executor: str | None = None):
    from services import Actor, OperationContext, ProductRuleCatalog, ServiceLayer
    from services.db import session_factory_for

    ctx = OperationContext(actor=Actor.human("karl"), reason=operation_reason(executor), case_id=case_id)
    service = ServiceLayer(session_factory=session_factory_for(eng), rules=ProductRuleCatalog(today=day))
    with at(day):
        return service.execute(operation, ctx, data).output


def counts(eng) -> dict[str, int]:
    from sqlalchemy import inspect

    with eng.connect() as c:
        return {n: c.exec_driver_sql(f'SELECT count(*) FROM "{n}"').scalar_one()
                for n in sorted(inspect(c).get_table_names())}


def delta(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    return {n: after[n] - before.get(n, 0) for n in after if after[n] != before.get(n)}


def write(name: str, eng, data) -> Path:
    path = OUT / f"{name}_{eng.dialect.name}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path


def read(name: str, eng) -> dict:
    path = OUT / f"{name}_{eng.dialect.name}.json"
    if not path.is_file():
        raise SystemExit(f"Körloggen {path} saknas – kör punkten först")
    return json.loads(path.read_text(encoding="utf-8"))


def receivables(session) -> dict:
    """Öppet per debetfaktura, avstämningskontot och CASE-000011, ur paket A:s tabeller. Skriver ingenting."""
    from sqlalchemy import func, select

    from models import Case, Invoice
    from models.bank import PaymentAllocation
    from services.operations.invoices import _open_amount

    open_by_invoice = {}
    for invoice in session.scalars(select(Invoice).where(Invoice.invoice_type == "debit")
                                   .order_by(Invoice.invoice_number)):
        open_sek = Decimal(_open_amount(session, invoice)).quantize(Decimal("0.01"))
        if open_sek:
            open_by_invoice[invoice.invoice_number] = open_sek
    suspense = session.scalar(select(func.coalesce(func.sum(PaymentAllocation.amount_sek), 0))
                              .where(PaymentAllocation.kind == "suspense"))
    case = session.scalar(select(Case).where(Case.case_number == SUSPENSE_CASE))
    return {"open": open_by_invoice, "suspense_sek": Decimal(suspense).quantize(Decimal("0.01")),
            "suspense_case": None if case is None else {"status": case.status, "type": case.case_type,
                                                        "reason": (case.details or {}).get("reason")}}


def october_problems(state: dict, *, paid: bool = False) -> list[str]:
    """Avvikelser från läget efter oktober: rester, avstämningskontot och CASE-000011."""
    problems = []
    october = {n: v for n, v in state["open"].items() if n in OCTOBER_OPEN}
    want = {} if paid else OCTOBER_OPEN
    if october != want:
        problems.append(f"oktobers öppna fakturor {october}, väntat {want}")
    if state["suspense_sek"] != SUSPENSE_SEK:
        problems.append(f"avstämningskontot {state['suspense_sek']} kr, väntat {SUSPENSE_SEK} kr")
    if (state["suspense_case"] or {}).get("status") in (None, "closed"):
        problems.append(f"{SUSPENSE_CASE} är inte öppet: {state['suspense_case']}")
    return problems


def add_common_arguments(parser: argparse.ArgumentParser, apply_help: str) -> None:
    parser.add_argument("--apply", action="store_true", help=apply_help)
    parser.add_argument("--backup", type=Path, help="Backupmapp (manifest.json) tagen före punkten")
    parser.add_argument("--reviewed-checksum", help="review_checksum ur granskningen")
    parser.add_argument("--as-of", type=date.fromisoformat,
                        help="Simulerad dag ÅÅÅÅ-MM-DD (bara SQLite och svc_test, aldrig Lakebase)")


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    print(OUT)
