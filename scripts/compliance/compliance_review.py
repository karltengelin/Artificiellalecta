"""Complianceöversyn: kontrollerar spårbarheten mellan regelverk, tolkningar, produktregler och styrdokument.

Läser bara dokumenten i repot (ingen databas, inga personuppgifter) och skriver en rapport med
misstänkta avvikelser. Fynden är skäl att titta närmare, inte avgöranden. Se
03_skills/regelverk/complianceöversyn.md.

Användning (från repo-roten, i .venv):
    python scripts/compliance/compliance_review.py
    python scripts/compliance/compliance_review.py --output logs/compliance_review.md
    python scripts/compliance/compliance_review.py --fail-on fel      # slutkod 1 om något fel finns

Slutkod 0 om inget fynd når gränsen i --fail-on (standard: inget stoppar), annars 1.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from skills.regulatory.compliance_review import (
    DEFAULT_STALE_DAYS,
    SEVERITY_ORDER,
    review_compliance,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", type=date.fromisoformat, default=None, help="Översynsdatum ÅÅÅÅ-MM-DD (standard: i dag)")
    parser.add_argument("--stale-days", type=int, default=DEFAULT_STALE_DAYS,
                        help="Dagar efter vilka en källkontroll räknas som gammal")
    parser.add_argument("--output", type=Path, default=None, help="Skriv rapporten (Markdown) till den här filen")
    parser.add_argument("--fail-on", choices=SEVERITY_ORDER[:2], default=None,
                        help="Ge slutkod 1 om något fynd av den här graden eller allvarligare finns")
    args = parser.parse_args()

    report = review_compliance(REPO_ROOT, today=args.date, stale_days=args.stale_days)
    markdown = report.to_markdown()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(markdown, encoding="utf-8")
        print(f"Rapport skriven till {args.output}: {report.count('fel')} fel, "
              f"{report.count('varning')} varningar, {report.count('info')} info")
    else:
        print(markdown)
    if args.fail_on:
        limit = SEVERITY_ORDER.index(args.fail_on)
        if any(SEVERITY_ORDER.index(f.severity) <= limit for f in report.findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
