"""Återställer en backup (från scripts/maintenance/backup_database.py) till databasen.

Skapar saknade tabeller och läser in alla rader. Avbryter om någon av
tabellerna redan innehåller data – inget skrivs över. Löpnumrens sekvenser
ställs efter de återställda raderna. Används t.ex. om Lakebase-projektet
försvinner: skapa nytt projekt, uppdatera DATABASE_URL, kör det här skriptet.

Körs mot den delade databasen – stäm av enligt AGENTS.md §4.5 först.

Med --prov-svc-test återställs backupen i stället till ett nytt, tillfälligt
schema i den isolerade testdatabasen (SERVICES_TEST_POSTGRES_URL). Radantalen
jämförs med manifestet och varje sekvens med det högsta id:t, och schemat tas
sedan bort. Lakebase rörs inte: skriptet vägrar om testdatabasen är driftens.

Användning (från repo-roten, i .venv):
    python scripts/maintenance/restore_database.py backups/20261011T120000Z
    python scripts/maintenance/restore_database.py backups/20261011T120000Z --prov-svc-test
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from models import Base  # noqa: E402
from utils.backup import restore_database  # noqa: E402
from utils.db import make_engine  # noqa: E402


def sequence_problems(conn) -> list[str]:
    """Sekvenser vars nästa värde inte ligger över tabellens högsta id."""
    quote = conn.dialect.identifier_preparer.quote
    problems = []
    for table in Base.metadata.sorted_tables:
        for col in table.primary_key.columns:
            sequence = conn.exec_driver_sql("SELECT pg_get_serial_sequence(%(t)s, %(c)s)",
                                            {"t": quote(table.name), "c": col.name}).scalar()
            if sequence is None:
                continue
            last, called = conn.exec_driver_sql(f"SELECT last_value, is_called FROM {sequence}").one()
            upcoming = last + 1 if called else last
            highest = conn.exec_driver_sql(f"SELECT COALESCE(MAX({quote(col.name)}), 0) FROM {quote(table.name)}").scalar()
            if upcoming <= highest:
                problems.append(f"{sequence}: nästa {upcoming}, högsta id {highest}")
    return problems


def trial_restore(source: Path, *, keep: bool) -> int:
    """Återställer till ett nytt schema i svc_test, kontrollerar och tar bort schemat."""
    from dotenv import load_dotenv
    from sqlalchemy import create_engine

    from utils.preview_environment import PreviewError, database_url

    load_dotenv()
    try:
        url = database_url(os.environ)  # vägrar om testdatabasen är driftens
    except PreviewError as exc:
        print(f"STOPP: {exc}", file=sys.stderr)
        return 2
    schema = f"aterstallningsprov_{datetime.now(UTC):%Y%m%d%H%M%S}"
    admin = create_engine(url)
    with admin.begin() as conn:
        conn.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        restored = restore_database(engine, source)
        expected = json.loads((source / "manifest.json").read_text(encoding="utf-8"))["row_counts"]
        differing = {name: (expected.get(name), count) for name, count in restored.items()
                     if expected.get(name) != count}
        with engine.connect() as conn:
            problems = sequence_problems(conn)
        print(f"Provåterställning i svc_test, schema {schema}: {len(restored)} tabeller, "
              f"{sum(restored.values())} rader")
        skipped = sorted(set(expected) - set(restored))
        if skipped:
            print(f"  Utanför modellerna, inte återställda: {', '.join(skipped)}")
        print("  Radantal: " + ("som i manifestet" if not differing else f"avviker {differing}"))
        print("  Sekvenser: " + ("alla efter högsta id" if not problems else "; ".join(problems)))
        return int(bool(differing or problems))
    finally:
        engine.dispose()
        if not keep:
            with admin.begin() as conn:
                conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
            print(f"  Schemat {schema} är borttaget.")
        admin.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="Backupmapp med manifest.json")
    parser.add_argument("--prov-svc-test", action="store_true",
                        help="Provåterställ till ett tillfälligt schema i svc_test i stället för Lakebase")
    parser.add_argument("--behall", action="store_true", help="Behåll provschemat (bara med --prov-svc-test)")
    args = parser.parse_args()
    if args.behall and not args.prov_svc_test:
        parser.error("--behall gäller bara --prov-svc-test")
    if args.prov_svc_test:
        raise SystemExit(trial_restore(args.source, keep=args.behall))

    restored = restore_database(make_engine(), args.source)
    print(f"Återställt från {args.source}:")
    for name, count in restored.items():
        print(f"  {name}: {count} rader")


if __name__ == "__main__":
    main()
