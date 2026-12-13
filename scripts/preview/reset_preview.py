"""Återställer förhandsmiljöns kopia av Lakebase i `svc_test` från en backup på disk (B-065 AP9).

Januarirepetitionens metod: backupen kontrolleras mot manifestets kontrollsummor, läses in i ett nytt schema i
`svc_test` och byts sedan in som `forhandsmiljo` i ett steg. Den förra kopian tas bort först när den nya är inläst.
Vilken backup kopian kommer från sparas i schemats kommentar och visas i miljönotisen.

Skriptet läser bara backupfilerna och ansluter bara till `svc_test`. Driftens adresser spärras innan något
importeras, så ingen kod i processen kan nå Lakebase. **En ny kopia av dagens Lakebase kräver först en ny backup**
(`scripts/maintenance/backup_database.py`), och den läser Lakebase och tas bara efter Karls OK för just den
körningen.

Förhandsmiljöns server ska vara stängd under återställningen. Ett kvitto skrivs till
`logs/preview/` i huvudkatalogen.

    python -X utf8 scripts/preview/reset_preview.py --visa
    python -X utf8 scripts/preview/reset_preview.py                       # senaste backupen i <huvudkatalog>/backups
    python -X utf8 scripts/preview/reset_preview.py --backup <huvudkatalog>/backups/20261210T200656Z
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--backup", type=Path, help="Lakebase-backupen (mapp med manifest.json); standard den senaste")
    parser.add_argument("--visa", action="store_true", help="Visa bara nuvarande kopia")
    args = parser.parse_args()

    from dotenv import load_dotenv

    load_dotenv()
    from utils.preview_environment import (
        PORT,
        SCHEMA,
        PreviewError,
        describe_copy,
        latest_backup,
        main_checkout,
        port_in_use,
        reset_copy,
        seal_environment,
    )

    try:
        seal_environment(os.environ)  # före varje import som kan läsa en databasadress
        url = os.environ["SERVICES_TEST_POSTGRES_URL"]
        current = describe_copy(url)
        print(f"Nuvarande kopia i {SCHEMA}: " + (
            f"backup {current.backup}, återställd {current.restored_at}, {current.rows} rader" if current else "ingen"))
        if args.visa:
            return 0
        backup = (args.backup or latest_backup(main_checkout(REPO_ROOT) / "backups")).resolve()
        if not (backup / "manifest.json").is_file():
            raise PreviewError(f"{backup} saknar manifest.json")
        if port_in_use(PORT):
            raise PreviewError(f"Port {PORT} används – stäng förhandsmiljöns server innan kopian återställs")
        print(f"Läser in backup {backup.name} …", flush=True)
        info = reset_copy(url, backup)
    except PreviewError as exc:
        print(f"STOPP: {exc}", file=sys.stderr)
        return 2
    out = main_checkout(REPO_ROOT) / "logs" / "preview"
    out.mkdir(parents=True, exist_ok=True)
    receipt = out / f"reset_{datetime.now(UTC):%Y%m%dT%H%M%SZ}.json"
    receipt.write_text(json.dumps({"schema": SCHEMA, "backup_path": str(backup), **info.__dict__}, indent=2,
                                  ensure_ascii=False), encoding="utf-8")
    print(f"Klart: {SCHEMA} är en kopia av backup {info.backup} ({info.tables} tabeller, {info.rows} rader).")
    print(f"Kvitto: {receipt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
