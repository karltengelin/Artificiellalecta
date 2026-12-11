"""Ett varv av standardflödet (B-064): paket A:s kedja och en förberedd månadsstängning i betrodd kod.

    python scripts/operations/run_standard_flow.py --db demo --once
    python scripts/operations/run_standard_flow.py --db lakebase --once --dry-run

Körs i drift vardagar 07.05 i samma Windows-uppgift som ärendearbetaren, före den och efter motpartskalendern
(scripts/simulation/deliver_counterparty_files.py). Varvet börjar alltid med en torrkörning som rullas tillbaka.
Finns något att göra tas backup (Lakebase) och varvet körs skarpt. Med --dry-run stannar det vid torrkörningen.

- Spärrfilen `drift/PAUS` i huvudkatalogen stoppar varvet direkt (slutkod 0, statusrad "pausat").
- Ett affärsstopp gäller objektet och blir ett ärende. Ett tekniskt fel stoppar varvet med slutkod 1, utan
  personuppgifter i loggen.
- Ett skarpt varv kräver ärendetypen `flow_exception` (scripts/migrations/migrate_flow_exception.py) i Postgres.
- `--as-of` sätter affärsdagen och tillåts bara i SQLite och den isolerade testdatabasen, aldrig i Lakebase.

Statusraden skrivs till standard ut; den schemalagda uppgiften leder den till logs/standard_flow.log.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from services.operations.common import business_day
from services.standard_flow import (
    FlowLocked,
    Inbox,
    StandardFlow,
    StandardFlowPolicy,
    exceptions_present,
)
from utils.backup import backup_database
from web.config import WebSettings
from web.database import build_engine

PAUSE = REPO_ROOT / "drift" / "PAUS"


def simulated_day_allowed(engine) -> bool:
    """Simulerad dag bara i SQLite eller i den isolerade testdatabasen, aldrig i Lakebase."""
    if engine.dialect.name == "sqlite":
        return True
    test_url, live_url = os.environ.get("SERVICES_TEST_POSTGRES_URL"), os.environ.get("DATABASE_URL")
    url = engine.url.render_as_string(hide_password=False)
    return bool(test_url) and url == test_url and url != live_url


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, choices=("demo", "svc_test", "lakebase"))
    parser.add_argument("--once", action="store_true", required=True, help="Ett varv (det enda läget)")
    parser.add_argument("--dry-run", action="store_true", help="Bara torrkörningen; ingenting ändras")
    parser.add_argument("--inbox", type=Path, default=REPO_ROOT / "inkorg", help="Inkorgen (standard: huvudkatalogen)")
    parser.add_argument("--backups", type=Path, default=REPO_ROOT / "backups")
    parser.add_argument("--as-of", type=date.fromisoformat, help="Affärsdag (bara SQLite och svc_test)")
    args = parser.parse_args()
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")

    if PAUSE.exists():
        print(f"{stamp} Standardflödet är pausat ({PAUSE.relative_to(REPO_ROOT)} finns) – inget varv.", flush=True)
        return 0
    try:
        policy, policy_hash = StandardFlowPolicy.load()
        engine = build_engine(replace(WebSettings.from_env(), database=args.db))
        if args.as_of and not simulated_day_allowed(engine):
            print(f"{stamp} --as-of är inte tillåtet mot den här databasen.", flush=True)
            return 2
        if not args.dry_run and not exceptions_present(engine):
            print(f"{stamp} Ärendetypen flow_exception är inte införd – kör migrate_flow_exception.py efter OK, "
                  "eller kör med --dry-run.", flush=True)
            return 1
        flow = StandardFlow(engine, Inbox(args.inbox), policy=policy, policy_hash=policy_hash)
        flow.inbox.ensure()

        def backup() -> Path | None:
            if engine.dialect.name != "postgresql" or args.db != "lakebase":
                return None
            return backup_database(engine, args.backups, meta={"scheduled": True, "standard_flow": flow.run_id})

        with business_day(args.as_of):  # None: dagens datum
            report = flow.run(dry_run=args.dry_run, backup=backup)
    except FlowLocked as error:
        print(f"{stamp} {error}.", flush=True)
        return 1
    except Exception:  # noqa: BLE001 – inga råa databasfel eller personuppgifter i driftloggen
        print(f"{stamp} Standardflödet stoppades av ett tekniskt fel. Kontrollera anslutning, schema och policy; "
              "det som hann göras är gjort helt, steg för steg.", flush=True)
        return 1
    print(f"{stamp} {report.line()}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
