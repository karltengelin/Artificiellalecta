"""Schemamigration mot Lakebase: aktuariens kontroller och kvartalsbokslut, A8 steg b–c (B-059, P6-A8-001 A8-6,
A8-8 och A8-10).

Skapar i en transaktion tabellerna `actuarial_checks` och `valuation_closings` och vidgar `ck_cases_type` och
`ck_cases_subject` med ärendetypen `capital_buffer` – databasschema §9m och §9n. Inga rader ändras. Agentrollerna får inga rättigheter här;
läsrätten för `agent_aktuarie` ges efteråt med scripts/setup/grant_agent_role.py.

Standard är torrkörning i en skrivskyddad transaktion: visar SQL, läge, hinder och radantal, och ändrar
ingenting. En skarp körning kräver --apply och --backup med backupmappen. Körs mot den delade databasen – stäm
av enligt AGENTS.md §4.5 först och ta backup med scripts/maintenance/backup_database.py. Varje Lakebase-ingrepp
kräver Karls separata OK, och först efter paket B steg 7:s migration (införd 2026-11-29).

Koden fungerar utan migrationen: kontrollens och bokslutets operationer blockeras med en hänvisning hit, och
stängningen och bolagskontot visar stressgapet som förut (Karls val W7).

Användning (från repo-roten, i .venv):
    python scripts/migrations/migrate_actuarial_checks.py                                     # torrkörning
    python scripts/migrations/migrate_actuarial_checks.py --apply --backup backups/20261203T090000Z
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from utils.db import make_engine
from utils.migration_actuarial_checks import migrate_actuarial_checks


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

    result = migrate_actuarial_checks(make_engine(), dry_run=not args.apply)
    if result.already_applied:
        print("Aktuariens kontroller är införda – ingenting gjort.")
        return
    print("--- MIGRERAT ---" if result.applied else "--- TORRKÖRNING (skrivskyddad transaktion, inget ändrat) ---")
    for statement in result.statements:
        print(statement.rstrip() + ";\n")
    print("Läge: " + ", ".join(f"{k}={'ja' if v else 'nej'}" for k, v in result.state.items()))
    print("Hinder:" if result.problems else "Hinder: inga")
    for problem in result.problems:
        print(f"  {problem}")
    print("Radantal" + (" efter migrationen" if result.applied else "") + ":")
    for name, count in result.row_counts.items():
        print(f"  {name}: {count}")
    if not result.applied:
        print("Kör med --apply --backup <mapp> för att genomföra – först efter Karls OK och steg 7:s migration.")


if __name__ == "__main__":
    main()
