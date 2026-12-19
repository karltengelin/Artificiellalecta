"""Förbered Postgres-tabellen och den skyddade läsvyn för bolagsuppdrag.

Torrkörning visar SQL utan databasanslutning. Skarp körning kräver separat
operatörsbesked, samordning och backup enligt AGENTS.md §4.5.

    python scripts/migrations/migrate_company_missions.py
    python scripts/migrations/migrate_company_missions.py --apply --backup <mapp>
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from utils.db import make_engine
from utils.migration_company_missions import company_schema_statements, migrate_company_missions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--schema", default="public")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args()
    statements = company_schema_statements(args.schema)
    if not args.apply:
        print(";\n\n".join(statements) + ";")
        return
    manifest = args.backup / "manifest.json" if args.backup else None
    if not manifest or not manifest.is_file() or not json.loads(manifest.read_text(encoding="utf-8")).get("row_counts"):
        raise SystemExit("Ange en aktuell backup med manifest.json enligt AGENTS.md §4.5")
    engine = make_engine()
    try:
        with engine.begin() as conn:
            migrate_company_missions(conn, args.schema)
    finally:
        engine.dispose()
    print("Uppdragstabell och skyddad läsvy är införda. Sätt rollrättigheter separat.")


if __name__ == "__main__":
    main()
