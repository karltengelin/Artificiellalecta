"""Granska och kör kapitalteamets fristående, syntetiska portföljmånad."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from services.errors import InvalidInputError
from simulation.paper_portfolio_month import run_paper_month


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve", metavar="SHA256", help="Kontrollsumma för granskat förslag.")
    parser.add_argument("--operator", help="Operatörens identifierare i demokvittensen.")
    args = parser.parse_args()
    if bool(args.approve) != bool(args.operator):
        parser.error("--approve och --operator måste anges tillsammans")
    try:
        result = run_paper_month(args.approve, args.operator)
    except InvalidInputError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, default=str, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
