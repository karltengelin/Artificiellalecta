"""Seedar basbeloppstabellen med IBB 2023–2027.

Värden ur 01_domän/ITP1_regelverk.md §5 (2023–2026 verifierade 2026-07-12, 2027 mot SFS 2026:1870
2027-01-01). Att raden finns här betyder inte att den är införd i Lakebase; det är ett eget steg.
Idempotent: befintliga år uppdateras, nya läggs till (upsert).

Användning (från repo-roten, i .venv):
    python scripts/setup/seed_base_amounts.py
"""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from sqlalchemy.dialects.postgresql import insert  # noqa: E402

from models import BaseAmount  # noqa: E402
from utils.db import make_engine, session_scope  # noqa: E402

BASE_AMOUNTS = [
    {"year": 2023, "income_base_amount_sek": Decimal("74300"), "source": "Regeringen/Pensionsmyndigheten (historik, se ITP1_regelverk.md §6)"},
    {"year": 2024, "income_base_amount_sek": Decimal("76200"), "source": "Regeringen/Pensionsmyndigheten (historik, se ITP1_regelverk.md §6)"},
    {"year": 2025, "income_base_amount_sek": Decimal("80600"), "source": "Regeringen/Pensionsmyndigheten (historik, se ITP1_regelverk.md §6)"},
    {"year": 2026, "income_base_amount_sek": Decimal("83400"), "source": "Förordning (2025:1002)"},
    {"year": 2027, "income_base_amount_sek": Decimal("86600"), "source": "Förordning (2026:1870)"},
]


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    engine = make_engine()
    with session_scope(engine) as session:
        for row in BASE_AMOUNTS:
            stmt = insert(BaseAmount).values(**row)
            stmt = stmt.on_conflict_do_update(
                index_elements=[BaseAmount.year],
                set_={
                    "income_base_amount_sek": stmt.excluded.income_base_amount_sek,
                    "source": stmt.excluded.source,
                },
            )
            session.execute(stmt)
    print(f"Seedade/uppdaterade {len(BASE_AMOUNTS)} basbeloppsår: "
          f"{[r['year'] for r in BASE_AMOUNTS]}")


if __name__ == "__main__":
    main()
