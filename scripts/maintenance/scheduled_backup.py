"""Schemalagd backup: tar, kontrollerar, kopierar och gallrar. Bara läsning mot databasen.

Tar en backup av databasen (DATABASE_URL), läser hela backupen igen och kontrollerar kontrollsummor
och radantal, kopierar den till en valfri andra plats (--mirror) och gallrar därefter de backuper
som det här skriptet själv har tagit, så att den nya backupen ersätter den förra (--keep 1). Manuella
backuper, till exempel de som tas före en migration, gallras aldrig. Den förra ersätts inte om den nya
backupen eller kopian inte klarar kontrollen. Tänkt att köras högst en gång i månaden.

Varje körning lägger en rad i logs/backup.log. Slutkoden är 0 vid lyckad körning, 1 om en backup togs
men inte klarade kontrollen, och 2 om ingen backup kunde tas (till exempel ingen databasanslutning).
Windows Schemaläggaren visar därmed ett misslyckande. Se 02_system/backup_beslutsforslag.md.

Användning (från repo-roten, i .venv):
    python scripts/maintenance/scheduled_backup.py
    python scripts/maintenance/scheduled_backup.py --mirror D:/backup/artificiellalecta
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from utils.backup import run_scheduled_backup
from utils.db import make_engine


def log_line(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"{stamp} {text}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", type=Path, default=REPO_ROOT / "backups", help="Rotmapp för backuper")
    parser.add_argument("--mirror", type=Path, default=None, help="Rotmapp på en annan plats för en kopia")
    parser.add_argument("--keep", type=int, default=1, help="Antal schemalagda backuper som behålls")
    parser.add_argument("--log", type=Path, default=REPO_ROOT / "logs" / "backup.log")
    args = parser.parse_args()
    if args.keep < 1:
        parser.error("--keep ska vara minst 1")

    try:
        result = run_scheduled_backup(
            make_engine(), args.target, mirror=args.mirror, keep=args.keep,
        )
    except Exception as exc:  # noqa: BLE001 - felmeddelandet kan innehålla anslutningsuppgifter, så bara typen loggas
        log_line(args.log, f"FEL ingen backup kunde tas ({type(exc).__name__})")
        print(f"Ingen backup kunde tas ({type(exc).__name__}). Se {args.log}.", file=sys.stderr)
        return 2

    check = result.check
    summary = (f"{result.folder.name} tabeller={check.tables} rader={check.rows} byte={check.bytes} "
               f"kopia={'ja' if result.mirror else 'nej'} gallrade={len(result.pruned)}")
    if not result.ok:
        problems = list(check.problems) + list(result.mirror_check.problems if result.mirror_check else ())
        log_line(args.log, f"FEL backupen klarade inte kontrollen {summary} problem={'; '.join(problems)}")
        print("Backupen klarade inte kontrollen:", *problems, sep="\n  ", file=sys.stderr)
        return 1
    log_line(args.log, f"OK {summary}")
    print(f"OK {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
