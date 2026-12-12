"""Generalrepetition av januari 2027 på en kopia av Lakebase i den isolerade testdatabasen `svc_test`.

Läser in en Lakebase-backup i ett eget, tillfälligt schema i `svc_test` och kör där, med simulerade datum,
det som väntar i Lakebase fram till den första utbetalningen:

1. 2026-12-15: standardflödets varv som torrkörning, sedan förfallobevakningen (`period_2026_11/check_overdue.py`).
2. 2026-12-16: bankdelen (`period_2026_11/bank_payments.py`) och varvet som torrkörning 2026-12-17.
3. 2027-01-01: decembers AVK (`paket_b_steg9/adopt_avk_december.py`).
4. 2027-01-04: varvet som torrkörning (månadsstängningens förberedelse), decembers stängning
   (`paket_b_steg3/close_month.py --month 2026-12-01`) och `paket_b_steg9/verify.py`.
5. 2027-01-04–05: den första bankfilen, godkännandet och bankens kvitton genom tjänstelagret, med facit
   kontrollerat mot steg 9:s rapport.

Skripten körs i den här processen med databasmotorn utbytt mot kopians, som i proven. `DATABASE_URL` sätts till
en ogiltig adress innan något körs, så att ingen kod kan nå Lakebase. Skriptens loggar skrivs till
`logs/simulation/januari-repetition/<schema>/` i huvudkatalogen, aldrig till de verkliga körloggarna. Schemat tas
bort efteråt om inte `--keep` anges. Backupen läses bara.

Användning (från repo-roten, i .venv):
    python -X utf8 scripts/simulation/januari_repetition/rehearse.py --backup <huvudkatalog>/backups/20261210T200656Z
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import runpy
import shutil
import subprocess
import sys
import traceback
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SIM = REPO_ROOT / "scripts" / "simulation"
sys.path.insert(0, str(REPO_ROOT / "src"))

import utils.db as udb  # läser .env

LAKEBASE_URL = os.environ.get("DATABASE_URL")
TEST_URL = os.environ.get("SERVICES_TEST_POSTGRES_URL")
BLOCKED_URL = "postgresql://repetition.invalid/ingen-lakebase"

EXPECTED = {"gross_sek": Decimal("21664.63"), "tax_sek": Decimal(6418), "net_sek": Decimal("15246.63"),
            "orders": 4, "lines": 5}  # paket B steg 9:s rapport


def main_checkout() -> Path:
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=REPO_ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    return Path(common).parent


def same(a: str | None, b: str | None) -> bool:
    from sqlalchemy.engine import make_url

    return bool(a and b) and make_url(a).render_as_string(hide_password=False) == \
        make_url(b).render_as_string(hide_password=False)


class Stop(Exception):
    pass


class Rehearsal:
    def __init__(self, engine, backup: Path, out: Path):
        self.engine, self.backup, self.out = engine, backup, out
        self.steps: list[dict] = []

    # --- skripten i processen ---------------------------------------------------------------------

    def _common(self, folder: str):
        spec = importlib.util.spec_from_file_location("common", SIM / folder / "common.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules["common"] = module
        spec.loader.exec_module(module)
        module.OUT = self.out
        return module

    def script(self, folder: str, name: str, *argv: str, day: date | None = None) -> None:
        from services.operations.common import business_day

        self._common(folder)
        sys.argv = [name, *argv]
        try:
            with business_day(day):
                runpy.run_path(str(SIM / folder / name), run_name="__main__")
        except SystemExit as stop:
            code = stop.code
        else:
            code = 0
        if code not in (0, None):
            raise Stop(f"{folder}/{name} {' '.join(argv)}: {code}")

    def read(self, stem: str) -> dict:
        return json.loads((self.out / f"{stem}_{self.engine.dialect.name}.json").read_text(encoding="utf-8"))

    def point(self, folder: str, name: str, stem: str, *argv: str, day: date | None = None,
              key: str = "review_checksum") -> dict:
        """Granskning och sedan skarp körning med granskningens summa, som i Lakebase."""
        self.script(folder, name, *argv, day=day)
        review = self.read(stem)
        self.script(folder, name, *argv, "--apply", "--backup", str(self.backup), "--reviewed-checksum",
                    review[key], day=day)
        return review

    def record(self, day: date, step: str, **result) -> None:
        entry = {"day": day.isoformat(), "step": step, **result}
        self.steps.append(entry)
        print(f"\n=== {day} {step}\n{json.dumps(result, indent=2, ensure_ascii=False, default=str)}", flush=True)

    # --- tjänstelagret och varvet ------------------------------------------------------------------

    def execute(self, day: date, operation: str, data: dict):
        from services import Actor, OperationContext, ProductRuleCatalog, ServiceLayer
        from services.db import session_factory_for
        from services.operations.common import business_day

        service = ServiceLayer(session_factory=session_factory_for(self.engine), rules=ProductRuleCatalog())
        ctx = OperationContext(actor=Actor.human("karl"), reason="Generalrepetition av januari på kopia i svc_test")
        with business_day(day):
            return service.execute(operation, ctx, data).output

    def flow_dry_run(self, day: date) -> None:
        from services.operations.common import business_day
        from services.standard_flow import Inbox, StandardFlow

        inbox = Inbox(self.out / "inkorg")
        inbox.ensure()
        with business_day(day):
            report = StandardFlow(self.engine, inbox, run_id=f"SF-REP-{day:%Y%m%d}").run(dry_run=True)
        self.record(day, "standardflödet, torrkörning", line=report.line(), cases=dict(report.cases),
                    month_close=report.month_close)

    # --- ordningen ---------------------------------------------------------------------------------

    def run(self) -> None:
        d15, d16, d17 = date(2026, 12, 15), date(2026, 12, 16), date(2026, 12, 17)
        jan1, jan4, jan5 = date(2027, 1, 1), date(2027, 1, 4), date(2027, 1, 5)

        self.flow_dry_run(d15)
        review = self.point("period_2026_11", "check_overdue.py", "check_overdue_preview_20261215",
                            "--as-of", d15.isoformat())
        self.script("period_2026_11", "verify.py", "--phase", "overdue", "--as-of", d15.isoformat())
        self.record(d15, "förfallobevakningen", overdue=review["overdue"], verify=self._verify("verify_overdue"))

        review = self.point("period_2026_11", "bank_payments.py", "bank_preview", "--as-of", d16.isoformat())
        self.script("period_2026_11", "verify.py", "--phase", "bank", "--as-of", d16.isoformat())
        self.record(d16, "bankdelen", events=review.get("events"), verify=self._verify("verify_bank"))
        self.flow_dry_run(d17)

        review = self.point("paket_b_steg9", "adopt_avk_december.py", "adopt_avk_december_preview", "--rate", "0.002",
                            day=jan1, key="content_checksum")
        self.record(jan1, "decembers AVK", code=review["code"], checksum=review["content_checksum"])

        self.flow_dry_run(jan4)
        review = self.point("paket_b_steg3", "close_month.py", "close_month_preview_2026-12", "--month", "2026-12-01",
                            day=jan4)
        self.record(jan4, "decembers stängning", passed=review["passed"], checksum=review["review_checksum"],
                    controls=[(c["step"], c["passed"]) for c in review["controls"]],
                    premiums={k: v for k, v in review.get("premiums", {}).items() if k != "additions"})
        replaced = main_checkout() / "logs" / "simulation" / "paket-b-steg9" / "reopen_ledger_postgresql.json"
        self.script("paket_b_steg9", "verify.py", "--replaced", str(replaced), day=jan4)
        self.record(jan4, "steg 9:s kontroll", checks=[(c.get("name"), c.get("passed"))
                                                       for c in self.read("verify")["checks"]])

        self.payout(jan4, jan5)

    def _verify(self, stem: str) -> str:
        result = self.read(stem)
        failed = [c["name"] for c in result["checks"] if not c["ok"]]
        if failed:
            raise Stop(f"{stem}: {failed}")
        return f"{result['passed']} av {result['total']}"

    def payout(self, day: date, receipt_day: date) -> None:
        from services import payout_orders as po
        from services import pension_claims as pc
        from services.db import session_factory_for
        from simulation.counterparties import payout_receipt_file

        factory = session_factory_for(self.engine)
        with factory() as s:
            claims = po.claims_payment_view(s, date(2026, 12, 1))
        days = sorted({c["payment_day"] for c in claims})
        created = self.execute(day, "create_payout_orders", {"payment_day": days[0]}).payload
        file = created["file"]
        approved = self.execute(day, "approve_payout_order", {"file_id": file["file_id"],
                                                               "reviewed_checksum": file["checksum"]}).payload
        orders = approved["bank_file"]["orders"]
        sim = payout_receipt_file(approved["bank_file"], None, bank_date=day, seed=2027, round_number=1)
        receipts = self.execute(receipt_day, "import_payout_receipts", sim.payload).payload
        with factory() as s:
            liability = pc.account_balance(s, pc.LIABILITY, date(2027, 1, 1))
            tax_liability = pc.account_balance(s, po.TAX_LIABILITY, date(2027, 1, 1))
            after = po.claims_payment_view(s, date(2026, 12, 1))
        gross = sum((Decimal(c["gross_sek"]) for c in claims), Decimal(0))
        net = sum((Decimal(o["amount_sek"]) for o in orders), Decimal(0))
        outcome = {"payment_days": days, "claims": len(claims), "gross_sek": gross, "orders": len(orders),
                   "net_sek": net, "tax_sek": gross - net, "execution_date": file.get("execution_date"),
                   "delayed": file.get("execution_date") != days[0], "blocked": created.get("blocked"),
                   "file_checksum": file["checksum"], "receipts": {k: v for k, v in receipts.items()
                                                                   if k not in ("receipts", "lines")},
                   "liability_after_sek": liability, "tax_liability_sek": tax_liability,
                   "claims_states_after": sorted({c["state"] for c in after})}
        problems = [f"{k}: {outcome[k]} ≠ {v}" for k, v in (("gross_sek", EXPECTED["gross_sek"]),
                                                            ("tax_sek", EXPECTED["tax_sek"]),
                                                            ("net_sek", EXPECTED["net_sek"]),
                                                            ("orders", EXPECTED["orders"]),
                                                            ("claims", EXPECTED["lines"])) if outcome[k] != v]
        if tax_liability != EXPECTED["tax_sek"]:
            problems.append(f"skatteskulden {tax_liability} ≠ {EXPECTED['tax_sek']}")
        if liability != 0 or outcome["claims_states_after"] != ["paid"]:
            problems.append(f"skulden {liability} och anspråkens läge {outcome['claims_states_after']}")
        outcome["problems"] = problems
        self.record(day, "första utbetalningen", **outcome)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--backup", type=Path, required=True, help="Lakebase-backupen (mapp med manifest.json)")
    parser.add_argument("--keep", action="store_true", help="Behåll schemat i svc_test efteråt")
    args = parser.parse_args()

    if not (args.backup / "manifest.json").is_file():
        raise SystemExit(f"STOPP: {args.backup} saknar manifest.json")
    if not TEST_URL:
        raise SystemExit("STOPP: SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")
    if same(TEST_URL, LAKEBASE_URL):
        raise SystemExit("STOPP: SERVICES_TEST_POSTGRES_URL är Lakebase – repetitionen körs aldrig mot beståndet")
    os.environ["DATABASE_URL"] = BLOCKED_URL  # ingen kod i processen kan nå Lakebase

    from sqlalchemy import create_engine

    from utils.backup import restore_database

    schema = f"repetition_{datetime.now(UTC):%Y%m%d%H%M%S}"
    out = main_checkout() / "logs" / "simulation" / "januari-repetition" / schema
    out.mkdir(parents=True, exist_ok=True)
    # Periodens tidigare körloggar (intaget 2026-12-08 med flera) läses av verify.py; kopior, originalen rörs inte
    for path in (main_checkout() / "logs" / "simulation" / "paket-a-2026-11").glob("*.json"):
        shutil.copy2(path, out / path.name)
    admin = create_engine(TEST_URL)
    with admin.begin() as conn:
        conn.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    engine = create_engine(TEST_URL, connect_args={"options": f"-csearch_path={schema}"})
    udb.make_engine = lambda *a, **k: engine  # skriptens motor är kopian
    rehearsal = Rehearsal(engine, args.backup, out)
    status = 0
    try:
        restored = restore_database(engine, args.backup)
        rehearsal.record(date.today(), "återställd kopia", schema=schema, backup=args.backup.name,
                         rows=sum(restored.values()), tables=len(restored))
        rehearsal.run()
    except Exception as exc:  # noqa: BLE001 – stoppet redovisas i rapporten
        status = 1
        rehearsal.steps.append({"step": "STOPP", "error": f"{type(exc).__name__}: {exc}",
                                "trace": traceback.format_exc()[-3000:]})
        print(f"\nSTOPP: {type(exc).__name__}: {exc}", flush=True)
    finally:
        (out / "repetition.json").write_text(json.dumps({"schema": schema, "backup": str(args.backup),
                                                         "steps": rehearsal.steps}, indent=2, ensure_ascii=False,
                                                        default=str), encoding="utf-8")
        engine.dispose()
        if not args.keep:
            with admin.begin() as conn:
                conn.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        admin.dispose()
    print(f"\nRapport: {out / 'repetition.json'}" + ("" if args.keep else f" (schemat {schema} borttaget)"))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
