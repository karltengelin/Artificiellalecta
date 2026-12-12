"""Det avgränsade diagnostiska rapportfallet från Paket D."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from capital.analysis import Assumptions
from capital.gateway import ENVIRONMENT, CapitalAccess, CapitalGateway, ReadRequest, Scope, SourceView, market_day
from capital.sources import Record

ATLAS_SCOPE = Scope(case_id="atlas-copco-q3-2026", scenario="report-case-sek-diagnostic", portfolio="paper-fund-basket")
ATLAS_FIXTURE = Path(__file__).resolve().parents[2] / "data/examples/capital_atlas_q3_2026.json"
ATLAS_SHARE = "SE0017486897"
ATLAS_COMPARISON = "TEST-SIXPRX-SEK"
ATLAS_QUESTION = "Vad ändrar kvartalsrapporten i synen på vår exponering, och vad bör vi bevaka?"
ATLAS_REQUEST = ReadRequest(scope=ATLAS_SCOPE, as_of="2026-10-22T12:01:00+02:00", price_day="2026-10-21")
ATLAS_ASSUMPTIONS = Assumptions(
    instrument=ATLAS_SHARE, comparison=ATLAS_COMPARISON, start_day=date(2026, 10, 16),
    base_eps_next_12m_sek=Decimal("6.00"), downside_eps_next_12m_sek=Decimal("5.00"),
    reason="Syntetiska scenarioantaganden för det diagnostiska rapportprovet.",
)
TEST_GUIDELINE = "SD-KAP-001 v0.1"


def workspace_path(demo_path: Path) -> Path:
    return demo_path.with_name(demo_path.stem + ".capital.db")


class PriorForecast(Record):
    known_on: date
    from_day: date
    to_day: date
    eps_sek: Decimal


# Fryst illustrativ prognos med samma vinstperiod som Q3-fallets framåtblickande scenario.
ATLAS_PRIOR_FORECAST = PriorForecast(known_on=date(2026, 10, 21), from_day=date(2026, 10, 1),
                                     to_day=date(2027, 9, 30), eps_sek=Decimal("5.80"))


def atlas_access(actor_id: str, role: str) -> CapitalAccess:
    return CapitalAccess(actor_id, "human", "kapital", ENVIRONMENT, role,
                         frozenset({(ATLAS_SCOPE.case_id, ATLAS_SCOPE.scenario, ATLAS_SCOPE.portfolio)}),
                         frozenset({"human"}))


def read_atlas_reference(actor_id: str, as_of: datetime) -> SourceView:
    request = ATLAS_REQUEST.model_copy(update={"as_of": as_of})
    return CapitalGateway.read_reference(request, ATLAS_FIXTURE.read_bytes(), atlas_access(actor_id, "portfolio_manager"))


def forecast_for(period_end: date, request: ReadRequest) -> PriorForecast | None:
    if period_end == date(2026, 9, 30) and market_day(request.as_of) >= ATLAS_PRIOR_FORECAST.known_on:
        return ATLAS_PRIOR_FORECAST
    return None
