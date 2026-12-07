"""Stäm av en fristående kapitalmånad från en lokal, skrivskyddad portföljkopia."""

import argparse
import json
import sqlite3
import sys
from datetime import date
from decimal import InvalidOperation
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from capital.month import StandaloneFunding, read_flows, read_marks, read_statement, reconcile_month  # noqa: E402
from models import Portfolio  # noqa: E402
from services.errors import InvalidInputError  # noqa: E402
from utils.checksums import canonical_hash  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("portfolio", type=Path, help="Lokal SQLite-fil med portfölj och öppningskvitto")
    parser.add_argument("sources", type=Path, help="Låst JSON-underlag för månadens kurser, flöden och depå")
    parser.add_argument("output", type=Path, help="Ny JSON-fil för det avstämda månadsunderlaget")
    parser.add_argument("--previous", type=Path, help="Föregående låsta månadsunderlag vid rättelse")
    parser.add_argument("--correction", help="Motivering till rättelsen")
    args = parser.parse_args()
    try:
        record = json.loads(args.sources.read_text(encoding="utf-8"))
        body = record["body"]
        if canonical_hash(body) != record["checksum"]:
            raise ValueError("Källunderlagets kontrollsumma avviker.")
        previous = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous else None
        portfolio_uri = args.portfolio.resolve(strict=True).as_uri() + "?mode=ro"
        engine = create_engine("sqlite://", creator=lambda: sqlite3.connect(portfolio_uri, uri=True))
        try:
            with Session(engine) as session:
                portfolio = session.scalar(select(Portfolio).where(Portfolio.scenario_code == body["scenario"]))
                if portfolio is None:
                    raise ValueError("Portföljen finns inte i provkopian.")
                result = reconcile_month(
                    portfolio, date.fromisoformat(body["period"]),
                    funding=StandaloneFunding(body["funding_receipt"]), flows=read_flows(body["flows"]),
                    marks=read_marks(body["marks"]), opening=read_statement(body["opening"]),
                    closing=read_statement(body["closing"]), source_refs=body["sources"],
                    previous=previous, correction=args.correction,
                )
        finally:
            engine.dispose()
        payload = json.dumps(result, indent=2, ensure_ascii=False, default=str)
        with args.output.open("x", encoding="utf-8") as file:
            file.write(payload + "\n")
    except (OSError, KeyError, TypeError, ValueError, InvalidOperation, InvalidInputError, SQLAlchemyError) as exc:
        parser.exit(1, f"Kapitalmånadens avstämning stoppades: {exc}\n")
    print(f"Fristående kapitalmånad {body['period'][:7]} | {result['checksum']}")


if __name__ == "__main__":
    main()
