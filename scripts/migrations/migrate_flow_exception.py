"""Schemamigration mot Lakebase: standardflödets ärendetyp `flow_exception` (B-064 SF8).

Vidgar i en transaktion `ck_cases_type` och `ck_cases_subject` med ärendetypen `flow_exception`, som får sakna person
och arbetsgivare – databasschema §9g. Inga tabeller skapas och inga rader ändras. Agentrollerna berörs inte.

Standard är torrkörning i en skrivskyddad transaktion: visar SQL, läge och radantal, och ändrar ingenting. En skarp
körning kräver --apply och --backup med backupmappen. Körs mot den delade databasen – stäm av enligt AGENTS.md §4.5
först, pausa standardflödet (drift/PAUS) och ta backup med scripts/maintenance/backup_database.py. Varje
Lakebase-ingrepp kräver Karls separata OK.

Standardflödets skarpa varv kräver migrationen; torrkörningen (`run_standard_flow.py --dry-run`) fungerar utan den.

Användning (från repo-roten, i .venv):
    python scripts/migrations/migrate_flow_exception.py                                     # torrkörning
    python scripts/migrations/migrate_flow_exception.py --apply --backup backups/20261212T090000Z
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from utils.db import make_engine
from utils.migration_flow_exception import migrate_flow_exception


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="Genomför ändringen (annars bara torrkörning)")
    parser.add_argument("--backup", type=Path, help="Backupmapp (med manifest.json) tagen före migrationen")
    args = parser.parse_args()

    if args.apply:
        manifest = args.backup / "manifest.json" if args.backup else None
        if manifest is None or not manifest.is_file():
            raise SystemExit("Ange --backup med en backupmapp från scripts/maintenance/backup_database.py (manifest.json saknas)")
        counts = json.loads(manifest.read_text(encoding="utf-8")).get("row_counts")
        if not counts:
            raise SystemExit("Backupmanifestet saknar radantal")
        print(f"Backup: {args.backup} ({counts.get('cases', '?')} ärenden)")

    result = migrate_flow_exception(make_engine(), dry_run=not args.apply)
    if result.already_applied:
        print("Ärendetypen flow_exception är införd – ingenting gjort.")
        return
    print("--- MIGRERAT ---" if result.applied else "--- TORRKÖRNING (skrivskyddad transaktion, inget ändrat) ---")
    for statement in result.statements:
        print(statement.rstrip() + ";\n")
    print("Läge: " + ", ".join(f"{k}={'ja' if v else 'nej'}" for k, v in result.state.items()))
    print("Radantal" + (" efter migrationen" if result.applied else "") + ":")
    for name, count in result.row_counts.items():
        print(f"  {name}: {count}")
    if not result.applied:
        print("Kör med --apply --backup <mapp> för att genomföra – först efter Karls OK.")


if __name__ == "__main__":
    main()
