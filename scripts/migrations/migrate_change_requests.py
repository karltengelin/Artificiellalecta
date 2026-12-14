"""Schemamigration: ändringsärendena i projekt 11 (databasschema.md, B-065 AP9, D3).

Skapar `change_requests`, `change_request_events` och `change_release_events` tomma, med index och
villkor, i en transaktion. Övriga tabeller ändras inte och deras radantal kontrolleras. Idempotent: finns
tabellerna görs ingenting. Inga agenträttigheter: ärendena skrivs av webbens och demoskriptets betrodda kod.

Standard är torrkörning: visar SQL och radantal, ändrar ingenting.

- **Lakebase:** en skarp körning kräver --apply och --backup med backupmappen. Stäm av enligt AGENTS.md
  §4.5, ta backup med scripts/maintenance/backup_database.py och kör bara efter operatörens OK.
- **Förhandsmiljön (--forhandsmiljo):** kopian i svc_test, schemat `forhandsmiljo`. Miljön förseglas som i
  start_preview.py, så Lakebase kan inte nås. Ingen backup krävs: kopian återställs med reset_preview.py,
  och en återställning skapar tabellerna tomma även utan migrationen.

Användning (från repo-roten, i .venv):
    python scripts/migrations/migrate_change_requests.py                                     # torrkörning
    python scripts/migrations/migrate_change_requests.py --forhandsmiljo --apply
    python scripts/migrations/migrate_change_requests.py --apply --backup backups/20261208T120000Z
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from utils.migration_change_requests import TABLES, migrate_change_requests


def preview_engine():
    """Förhandsmiljöns kopia, efter att miljön förseglats."""
    from dotenv import load_dotenv

    from utils.preview_environment import PreviewError, seal_environment
    from web.config import WebConfigError
    from web.database import svc_test_engine

    load_dotenv()
    try:
        seal_environment(os.environ)
        return svc_test_engine()
    except (PreviewError, WebConfigError) as exc:
        raise SystemExit(str(exc)) from None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="Skapa tabellerna (annars bara torrkörning)")
    parser.add_argument("--backup", type=Path, help="Backupmapp (med manifest.json) tagen före migrationen")
    parser.add_argument("--forhandsmiljo", action="store_true",
                        help="Kör mot förhandsmiljöns kopia i svc_test i stället för Lakebase")
    args = parser.parse_args()

    if args.forhandsmiljo:
        if args.backup:
            parser.error("--backup gäller Lakebase. Förhandsmiljöns kopia återställs med reset_preview.py.")
        engine = preview_engine()
        print("Mål: förhandsmiljöns kopia i svc_test (schemat forhandsmiljo)")
    else:
        if args.apply:
            manifest = args.backup / "manifest.json" if args.backup else None
            if manifest is None or not manifest.exists():
                raise SystemExit("Ange --backup med en backupmapp från scripts/maintenance/backup_database.py "
                                 "(manifest.json saknas)")
            counts = json.loads(manifest.read_text(encoding="utf-8"))["row_counts"]
            print(f"Backup: {args.backup} ({counts.get('insured_persons', '?')} försäkrade)")
        from utils.db import make_engine

        engine = make_engine()
        print("Mål: Lakebase (DATABASE_URL)")

    try:
        result = migrate_change_requests(engine, dry_run=not args.apply)
    finally:
        engine.dispose()
    if result.already_applied:
        print(f"Tabellerna {', '.join(TABLES)} finns – ingenting gjort.")
        return
    print("--- MIGRERAT ---" if result.applied else "--- TORRKÖRNING (inget ändrat) ---")
    for statement in result.statements:
        print(statement.rstrip() + ";\n")
    print("Radantal" + (" (oförändrade)" if result.applied else "") + ":")
    for name, count in result.row_counts.items():
        print(f"  {name}: {count}")
    if not result.applied:
        print("Kör med --apply (och --backup <mapp> mot Lakebase) för att genomföra.")


if __name__ == "__main__":
    main()
