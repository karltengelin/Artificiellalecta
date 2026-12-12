"""Genererar beslutsrätten per roll (B-065 K11, AP2).

Skriver 02_system/beslutsratt_per_roll.md: per människans roll och agentteam vad agenten gör själv,
vad den bara får föreslå och vad bara en människa får göra. Allt räknas fram ur åtkomstregistret med
golven, körpolicyn, teamens databasroller och webbens roller (src/agents/decision_rights.py) – samma
logik som åtkomstkontrollen. Kräver ingen databasanslutning och inga modellanrop.

Kör efter ändringar i operationer, åtkomstregistret, körpolicyn, databasrollerna, webbens roller eller
produktreglernas status. tests/test_decision_rights.py fallerar om filen inte är aktuell.

Användning (från repo-roten, i .venv):
    python scripts/documentation/list_decision_rights.py           # skriver filen
    python scripts/documentation/list_decision_rights.py --check   # felkod 1 om filen inte är aktuell
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="Jämför bara, skriv inte")
    parser.add_argument("--output", type=Path, help="Målfil (standard 02_system/beslutsratt_per_roll.md)")
    args = parser.parse_args()

    from agents.decision_rights import DEFAULT_PATH, build, render_markdown

    output = args.output or DEFAULT_PATH
    content = render_markdown(build())
    current = output.read_text(encoding="utf-8") if output.exists() else None
    if args.check:
        if current != content:
            print(f"{output} är inte aktuell – kör python scripts/documentation/list_decision_rights.py")
            sys.exit(1)
        print(f"{output} är aktuell")
        return
    output.write_text(content, encoding="utf-8", newline="\n")
    print(f"Skrev {output}" + (" (oförändrad)" if current == content else ""))


if __name__ == "__main__":
    main()
