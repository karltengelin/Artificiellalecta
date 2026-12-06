"""Spela upp ett låst lokalt månadsunderlag för Paket D."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from capital.month import replay_month  # noqa: E402


def load_record(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("month", data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("underlag", type=Path)
    parser.add_argument("--previous", type=Path, help="Föregående låsning vid rättelse")
    args = parser.parse_args()
    try:
        result = replay_month(load_record(args.underlag), previous=load_record(args.previous) if args.previous else None)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Kapitalmånadens underlag kunde inte spelas upp: {exc}\n")
    body = result["body"]
    print(f"{body['period'][:7]} | version {body['version']} | {result['checksum']}")
    print(f"NAV {body['opening_nav_sek']:,.2f} till {body['closing_nav_sek']:,.2f} SEK | TWR {body['twr']:.8%}")


if __name__ == "__main__":
    main()
