"""Motpartskalendern: levererar dagens lönefiler och bankfiler till standardflödets inkorg (B-064 SF3).

    python scripts/simulation/deliver_counterparty_files.py --db demo
    python scripts/simulation/deliver_counterparty_files.py --db svc_test --as-of 2026-11-25

Körs före standardflödets varv i samma Windows-uppgift. Läser databasen i en skrivskyddad transaktion och
skriver bara filer: inkorgen (`inkorg/lonefiler`, `inkorg/bankfiler`) och facit i `simulering/facit/`, utanför
inkorgen. Kalendern står i src/simulation/counterparty_calendar.yaml. Spärrfilen `drift/PAUS` stoppar även
leveransen. `--as-of` tillåts bara i SQLite och den isolerade testdatabasen.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "operations"))

from run_standard_flow import PAUSE, simulated_day_allowed
from sqlalchemy.orm import Session

from services.standard_flow import Inbox
from simulation.counterparty_calendar import CounterpartyCalendar, deliver
from web.config import WebSettings
from web.database import build_engine


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, choices=("demo", "svc_test", "lakebase"))
    parser.add_argument("--inbox", type=Path, default=REPO_ROOT / "inkorg")
    parser.add_argument("--facit", type=Path, default=REPO_ROOT / "simulering" / "facit")
    parser.add_argument("--as-of", type=date.fromisoformat, help="Leveransdag (bara SQLite och svc_test)")
    args = parser.parse_args()
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    if PAUSE.exists():
        print(f"{stamp} Standardflödet är pausat – ingen leverans.", flush=True)
        return 0
    engine = build_engine(replace(WebSettings.from_env(), database=args.db))
    if args.as_of and not simulated_day_allowed(engine):
        print(f"{stamp} --as-of är inte tillåtet mot den här databasen.", flush=True)
        return 2
    day = args.as_of or date.today()
    with engine.connect() as conn:
        if engine.dialect.name == "postgresql":
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")  # simulatorn skriver aldrig i databasen (PA8)
        with Session(bind=conn) as session:
            delivered = deliver(session, Inbox(args.inbox), args.facit, day, CounterpartyCalendar.load())
        conn.rollback()
    kinds = {"salary": "lönefiler", "bank": "bankfiler"}
    counts = ", ".join(f"{kinds[k]} {sum(d.kind == k for d in delivered)}" for k in kinds)
    print(f"{stamp} Motpartskalendern {day}: levererat {counts}.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
