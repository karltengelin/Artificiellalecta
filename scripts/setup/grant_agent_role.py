"""Ger ett agentteams begränsade databasroll sina rättigheter (harness.md §5.1).

Rollen skapas av operatören i Databricks (inloggning med lösenord, ingen superuser,
inga medlemskap). Skriptet ansluter med DATABASE_URL (app_backend, tabellernas ägare)
och ger exakt rättigheterna i src/utils/agent_roles.py: SELECT på teamets tabeller,
INSERT på händelseloggen och – för försäkringsteamet – godkännandekön (plus SELECT på
tidsstämpelkolumnerna, som INSERT … RETURNING kräver), ingenting annat.

Standard är torrkörning: förkontroller, nuvarande rättigheter och SQL som skulle köras.
Inget ändras utan --apply. Ändrar databasens rättigheter – samordna enligt AGENTS.md §4.5.

Användning (från repo-roten, i .venv):
    python scripts/setup/grant_agent_role.py                 # torrkörning, team forsakring
    python scripts/setup/grant_agent_role.py --apply         # kör GRANT i en transaktion
    python scripts/setup/grant_agent_role.py --team aktuarie # torrkörning för agent_aktuarie
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from utils.agent_roles import (
    ROLE_GRANTS,
    current_column_privileges,
    current_privileges,
    inspect_role,
)
from utils.company_roles import COMPANY_ROLE_GRANTS, inspect_company_privileges, temporary_tables_allowed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--team", choices=sorted(ROLE_GRANTS))
    target.add_argument("--service", choices=sorted(COMPANY_ROLE_GRANTS), help="Bolagsuppdrag eller bolagsaggregat")
    parser.add_argument("--schema", default="public")
    parser.add_argument("--apply", action="store_true", help="Kör GRANT (annars bara torrkörning)")
    parser.add_argument("--backup", type=Path, help="Backupmapp vid införande av bolagsroller")
    args = parser.parse_args()

    from utils.db import make_engine

    if args.service and args.apply:
        manifest = args.backup / "manifest.json" if args.backup else None
        if not manifest or not manifest.is_file() or not json.loads(manifest.read_text(encoding="utf-8")).get("row_counts"):
            parser.error("--service --apply kräver --backup med manifest enligt AGENTS.md §4.5")
    grants = COMPANY_ROLE_GRANTS[args.service] if args.service else ROLE_GRANTS[args.team or "forsakring"]
    engine = make_engine()
    with engine.connect() as conn:
        print(f"Ansluten som {conn.exec_driver_sql('SELECT current_user').scalar_one()}, roll: {grants.role}")
        problems = inspect_role(conn, grants, args.schema)
        print(f"Nuvarande rättigheter: {current_privileges(conn, grants.role, args.schema) or '(inga)'}")
        if args.service and not problems and temporary_tables_allowed(conn, grants.role):
            message = "Rollen kan skapa temporära tabeller. PUBLIC TEMP kräver separat beslut."
            if args.apply:
                parser.error(message)
            print("Obs: " + message)
    if problems:
        print("Stoppar – förkontrollen hittade problem:")
        for problem in problems:
            print(f"  - {problem}")
        sys.exit(1)

    statements = grants.statements(args.schema)
    print("SQL:" if args.apply else "SQL som skulle köras (torrkörning):")
    for statement in statements:
        print(f"  {statement};")
    if not args.apply:
        print("Inget ändrat. Kör med --apply för att verkställa.")
        return

    with engine.begin() as conn:
        for statement in statements:
            conn.exec_driver_sql(statement)
        if args.service:
            problems = inspect_company_privileges(conn, grants, args.schema)
            if problems:
                raise RuntimeError("Rolländringen rullas tillbaka: " + "; ".join(problems))
    with engine.connect() as conn:
        print(f"Rättigheter efter: {current_privileges(conn, grants.role, args.schema)}")
        print(f"Kolumnrättigheter: {current_column_privileges(conn, grants.role, args.schema)}")


if __name__ == "__main__":
    main()
