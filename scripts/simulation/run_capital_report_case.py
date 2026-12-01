"""Importera, läs och återspela Paket D:s lokala Atlas Copco-fall."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from pydantic import ValidationError

from capital.analysis import AnalysisReference, Assumptions, analyze, reopen
from capital.gateway import ENVIRONMENT, CapitalAccess, CapitalGateway, ReadRequest, Scope, SourceView
from services.errors import InvalidInputError, ServiceError
from services.paper_portfolio import value_portfolio
from simulation.paper_portfolio_month import demo_prices, opening_portfolio

FIXTURE = ROOT / "data/examples/capital_atlas_q3_2026.json"
SCOPE = Scope(case_id="atlas-copco-q3-2026", scenario="report-case-sek-diagnostic", portfolio="paper-fund-basket")
SCOPES = frozenset({(SCOPE.case_id, SCOPE.scenario, SCOPE.portfolio)})
SHARE = "SE0017486897"
COMPARISON = "TEST-SIXPRX-SEK"
DEFAULT_AS_OF = "2026-10-22T12:01:00+02:00"
DEFAULT_CLOSE = "2026-10-21"
FUND_TO_DEMO = {"SE0000739187": "TEST-RANTA", "SE0000862278": "TEST-GLOBAL", "SE0000739195": "TEST-SVERIGE"}


def _local_access(role: str) -> CapitalAccess:
    # Den betrodda lokala processen körs av filägaren. Webb och harness behöver sina egna identitetsadaptrar.
    return CapitalAccess("diagnostic-local-operator", "human", "kapital", ENVIRONMENT, role, SCOPES,
                         frozenset({"human"}))


def _request(args: argparse.Namespace) -> ReadRequest:
    return ReadRequest(scope=SCOPE, as_of=args.as_of, price_day=args.price_day, version_id=args.version)


def _values(view: SourceView) -> dict:
    return {
        "source_version": asdict(view.version),
        "quote_coverage_status": view.quote_coverage_status,
        "order_data_status": view.order_data_status,
        "price_issues": [asdict(issue) for issue in view.price_issues],
        "known_data": view.data.model_dump(mode="json", exclude={"sources"}) | {
            "sources": {
                key: source.model_dump(mode="json") | {"permitted": sorted(source.permitted)}
                for key, source in view.data.sources.items()
            },
        },
    }


def _probe(gateway: CapitalGateway) -> dict:
    raw = FIXTURE.read_bytes()
    owner, analyst = _local_access("source_owner"), _local_access("analyst")
    initial = gateway.publish(SCOPE, raw, owner)
    request = ReadRequest(scope=SCOPE, as_of=DEFAULT_AS_OF, price_day=DEFAULT_CLOSE)
    snapshot = gateway.read(request, analyst).data.snapshot
    quotes = demo_prices(request.price_day)
    valuation = value_portfolio(opening_portfolio(), quotes, snapshot.observed_at)
    if (
        snapshot.nav_sek != valuation.nav_sek or snapshot.cash_sek != valuation.free_cash_sek
        or snapshot.fund_values_sek != {fund: valuation.market_values_sek[key] for fund, key in FUND_TO_DEMO.items()}
    ):
        raise InvalidInputError("Portföljbilden i rapportfallet avviker från portföljmotorn.")
    assumptions = Assumptions(
        instrument=SHARE, comparison=COMPARISON, start_day=date(2026, 10, 16),
        base_eps_next_12m_sek="6.00", downside_eps_next_12m_sek="5.00",
        reason="Testantaganden för bas- och nedscenario inför analystestet.",
    )
    reference, result = analyze(gateway, request, assumptions, analyst)
    alternative, alternative_result = analyze(
        gateway, request,
        Assumptions(**(assumptions.model_dump() | {
            "base_eps_next_12m_sek": "6.50", "reason": "Känslighetsprov med högre syntetisk vinst per aktie.",
        })),
        analyst,
    )
    data = json.loads(raw)
    data.update(supersedes=initial.version_id, correction_reason="Rättelse av syntetisk stängningskurs 21 oktober.",
                effective_at="2026-10-22T20:30:00+02:00")
    for quote in data["quotes"]:
        if quote["instrument"] == SHARE and quote["observed_at"].startswith(DEFAULT_CLOSE):
            quote.update(value="183.00", available_at=data["effective_at"])
    corrected = gateway.publish(SCOPE, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode(), owner)
    after = ReadRequest(scope=SCOPE, as_of="2026-10-22T20:30:00+02:00", price_day=DEFAULT_CLOSE)
    corrected_reference, corrected_result = analyze(gateway, after, assumptions, analyst)
    later = ReadRequest(scope=SCOPE, as_of="2026-11-30T23:59:00+01:00", price_day=DEFAULT_CLOSE)
    exposures = gateway.read(later, analyst).data.exposures
    return {
        "status": "diagnostic",
        "initial_version": asdict(initial),
        "corrected_version": asdict(corrected),
        "pre_report_periods": [
            item.period_end for item in gateway.read(
                ReadRequest(scope=SCOPE, as_of="2026-10-22T11:59:00+02:00", price_day=DEFAULT_CLOSE),
                analyst,
            ).data.reports
        ],
        "analysis": result,
        "reference": reference.model_dump(mode="json"),
        "alternative_reference": alternative.model_dump(mode="json"),
        "alternative_base_pe": alternative_result["forward_pe_base"],
        "corrected_reference": corrected_reference.model_dump(mode="json"),
        "corrected_close_sek": corrected_result["close_sek"],
        "snapshot_reconciled": True,
        "original_reopened": reopen(gateway, reference, analyst) == result,
        "historical_fund_exposures_known_in_november": [item.model_dump(mode="json") for item in exposures],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Eget lokalt SQLite-arkiv.")
    modes = parser.add_subparsers(dest="action", required=True)
    modes.add_parser("probe", help="Kör rapportfallet med deklarerad syntetisk rättelse.")
    load = modes.add_parser("import", help="Frys ett lokalt manifest som en ny källversion.")
    load.add_argument("manifest", type=Path)
    inspect = modes.add_parser("inspect", help="Läs källor och kvalitetsutfall vid en vald tidpunkt.")
    calculate = modes.add_parser("analyze", help="Beräkna underlaget och skapa en återspelningsreferens.")
    for command in (inspect, calculate):
        command.add_argument("--as-of", default=DEFAULT_AS_OF, help="Kunskapstidpunkt i ISO-format med tidszon.")
        command.add_argument("--price-day", default=DEFAULT_CLOSE, help="Begärd kursdag i Stockholm.")
        command.add_argument("--version", help="Valfri låst källversions SHA-256.")
    calculate.add_argument("--comparison", default=COMPARISON, help="Id för jämförelsens totalavkastningsindex.")
    calculate.add_argument("--start-day", default="2026-10-16", help="Första kursdag i jämförelsen.")
    calculate.add_argument("--base-eps", required=True)
    calculate.add_argument("--downside-eps", required=True)
    calculate.add_argument("--reason", required=True)
    calculate.add_argument("--receipt", type=Path, help="Ny lokal fil för den låsta analysreferensen.")
    replay = modes.add_parser("reopen", help="Återöppna en låst analysreferens.")
    replay.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
        args.db.parent.mkdir(parents=True, exist_ok=True)
        gateway = CapitalGateway(args.db)
        analyst = _local_access("analyst")
        if args.action == "probe":
            result = _probe(gateway)
        elif args.action == "import":
            result = asdict(gateway.publish(SCOPE, args.manifest.read_bytes(), _local_access("source_owner")))
        elif args.action == "inspect":
            result = _values(gateway.read(_request(args), analyst))
        elif args.action == "analyze":
            assumptions = Assumptions(
                instrument=SHARE, comparison=args.comparison, start_day=args.start_day,
                base_eps_next_12m_sek=args.base_eps, downside_eps_next_12m_sek=args.downside_eps,
                reason=args.reason,
            )
            reference, analysis = analyze(gateway, _request(args), assumptions, analyst)
            if args.receipt:
                with args.receipt.open("x", encoding="utf-8") as file:
                    file.write(reference.model_dump_json(indent=2) + "\n")
            result = {"reference": reference.model_dump(mode="json"), "analysis": analysis}
        else:
            reference = AnalysisReference.model_validate_json(args.receipt.read_bytes())
            result = reopen(gateway, reference, analyst)
    except (OSError, sqlite3.Error, ServiceError, ValidationError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, default=str, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
