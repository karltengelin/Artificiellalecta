"""Granska, frys kursunderlag och kör kapitalteamets fristående portföljmånad."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from services.errors import InvalidInputError
from simulation.paper_portfolio_history import freeze_prices, run_historical_month
from simulation.paper_portfolio_month import run_paper_month


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--locked-prices", type=Path, metavar="JSON", help="Spela upp låsta kurser för oktober 2025.")
    mode.add_argument("--freeze-prices", type=Path, metavar="CSV", help="Importera och frys ett lokalt kursutdrag.")
    parser.add_argument("--output", type=Path, metavar="JSON", help="Ny fil för det frysta underlaget.")
    parser.add_argument("--workbook-sha256", help="SHA-256 för årsfilen som CSV-utdraget kommer från.")
    parser.add_argument("--approve", metavar="SHA256", help="Kontrollsumma för granskat förslag.")
    parser.add_argument("--operator", help="Operatörens identifierare i demokvittensen.")
    args = parser.parse_args()
    if bool(args.approve) != bool(args.operator):
        parser.error("--approve och --operator måste anges tillsammans")
    if args.freeze_prices:
        if args.output is None or not args.workbook_sha256 or args.approve:
            parser.error("--freeze-prices kräver --output och --workbook-sha256 och kör ingen affär")
    elif args.output is not None or args.workbook_sha256:
        parser.error("--output och --workbook-sha256 används vid import med --freeze-prices")
    try:
        if args.freeze_prices:
            digest = freeze_prices(args.freeze_prices, args.output, args.workbook_sha256)
            result = {"status": "frozen", "market_data_sha256": digest, "file": args.output}
        elif args.locked_prices:
            result = run_historical_month(args.locked_prices, args.approve, args.operator)
        else:
            result = run_paper_month(args.approve, args.operator)
    except (InvalidInputError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, default=str, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
