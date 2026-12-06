"""Kontrollerar en backup och provåterställer den till en tillfällig SQLite i minnet.

Rör ingen databas. Kontrollen läser hela backupen: filerna finns, kontrollsummorna stämmer (för
backuper som har dem) och radantalen stämmer med manifestet. Med --drill återställs backupen också
till en tom SQLite i minnet, så att man ser att den går att läsa in i modellerna.

Användning (från repo-roten, i .venv):
    python scripts/maintenance/verify_backup.py backups/20261206T101917Z
    python scripts/maintenance/verify_backup.py backups/20261206T101917Z --drill
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from utils.backup import restore_drill, verify_backup


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="Backupmapp med manifest.json")
    parser.add_argument("--drill", action="store_true", help="Provåterställ till SQLite i minnet")
    args = parser.parse_args()

    check = verify_backup(args.folder)
    print(f"{args.folder}: {check.tables} tabeller, {check.rows} rader, {check.bytes} byte")
    print("  kontrollsummor:", "kontrollerade" if check.checksummed else "saknas (äldre backup)")
    for problem in check.problems:
        print(f"  PROBLEM {problem}")
    ok = check.ok
    if ok and args.drill:
        drill = restore_drill(args.folder)
        print(f"  provåterställning: {len(drill.restored)} tabeller återställda")
        if drill.skipped:
            print(f"  VARNING tabeller som saknas i modellerna och inte återställs: {', '.join(drill.skipped)}")
        for name in drill.mismatches:
            print(f"  PROBLEM {name}: radantalet avviker efter återställning")
        ok = drill.ok
    print("OK" if ok else "FEL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
