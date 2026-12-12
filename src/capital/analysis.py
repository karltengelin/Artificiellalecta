"""Reproducerbar kontrollberäkning till kapitalets första rapportfall."""

from __future__ import annotations

from datetime import UTC, date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from pydantic import Field

from capital.gateway import CapitalAccess, CapitalGateway, MarketObservations, ReadRequest, SourceView, market_day
from capital.sources import Digest, Key, Quote, Record, Text, Use
from services.errors import BlockedError, InvalidInputError
from utils.checksums import canonical_hash

METHOD = "capital-report-diagnostic-v1"
RETURN_PRECISION = Decimal("0.00000001")


class Assumptions(Record):
    instrument: Key
    comparison: Key
    start_day: date
    base_eps_next_12m_sek: Decimal
    downside_eps_next_12m_sek: Decimal
    reason: Text = Field(max_length=1000)


class AnalysisReference(Record):
    method: str
    request: ReadRequest
    assumptions: Assumptions
    analysis_version: Digest


def _quotes(quotes: tuple[Quote, ...], instrument: str, start: date, end: date) -> dict[date, Quote]:
    prices = {
        market_day(quote.observed_at): quote for quote in quotes
        if quote.instrument == instrument and start <= market_day(quote.observed_at) <= end
    }
    if start not in prices or end not in prices:
        raise BlockedError(f"Start- eller slutkurs saknas vid vald kunskapstidpunkt för {instrument}.")
    return dict(sorted(prices.items()))


def _share_returns(market: MarketObservations, instrument: str, prices: dict[date, Quote]) -> dict[str, Decimal]:
    start, *_, end = prices
    if not any(
        item.instrument == instrument and item.starts_on <= start and end <= item.ends_on
        for item in market.event_coverage
    ):
        raise BlockedError("Perioden saknar verifierad händelsetäckning i det valda underlaget.")
    by_day: dict[date, dict[str, Decimal]] = {}
    for event in market.events:
        day = market_day(event.observed_at)
        if event.instrument == instrument and start < day <= end:
            if day not in prices or event.observed_at > prices[day].observed_at:
                raise BlockedError("Bolagshändelsen saknar en giltig stängningskurs samma dag.")
            by_day.setdefault(day, {})[event.kind] = event.amount
    gross_factor = net_factor = Decimal(1)
    previous = prices[start].value
    for day, quote in list(prices.items())[1:]:
        events = by_day.get(day, {})
        cash = events.get("dividend", 0)
        cost = events.get("cost", 0)
        before_cash = quote.value * events.get("split", 1)
        if before_cash + cash <= cost:
            raise BlockedError("Kostnaden förbrukar värdet för perioden.")
        gross_factor *= (before_cash + cash) / previous
        net_factor *= (before_cash + cash - cost) / previous
        previous = quote.value
    return {
        "gross_return": (gross_factor - 1).quantize(RETURN_PRECISION),
        "net_return": (net_factor - 1).quantize(RETURN_PRECISION),
    }


def _price_to_earnings(price: Decimal, eps: Decimal) -> Decimal | None:
    if eps <= Decimal("0.01"):
        return None
    return (price / eps).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def pe_sensitivity(price: Decimal, assumptions: Assumptions) -> list[dict]:
    """P/E vid tre prisnivåer med oförändrade vinstprognoser."""
    rows = []
    for change in (-10, 0, 10):
        factor = 1 + Decimal(change) / 100
        level = (price * factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        rows.append({"change_pct": change, "price_sek": level,
                     "base_pe": _price_to_earnings(level, assumptions.base_eps_next_12m_sek),
                     "downside_pe": _price_to_earnings(level, assumptions.downside_eps_next_12m_sek)})
    return rows


def _market_values(market: MarketObservations, request: ReadRequest, assumptions: Assumptions) -> dict:
    start, end = assumptions.start_day, request.price_day
    if start >= end:
        raise InvalidInputError("Avkastningsperioden kräver skilda start- och slutdagar.")
    prices = _quotes(market.quotes, assumptions.instrument, start, end)
    index = _quotes(market.quotes, assumptions.comparison, start, end)
    if any(quote.price_kind != "unadjusted_close" for quote in prices.values()) or any(
        quote.price_kind != "total_return_index" for quote in index.values()
    ):
        raise BlockedError("Kursserierna saknar den prisdefinition som beräkningen kräver.")
    close = prices[end]
    benchmark = (index[end].value / index[start].value - 1).quantize(RETURN_PRECISION)
    returns = _share_returns(market, assumptions.instrument, prices)
    return {
        "close_sek": close.value, "close_source": close.source,
        "forward_pe_base": _price_to_earnings(close.value, assumptions.base_eps_next_12m_sek),
        "forward_pe_downside": _price_to_earnings(close.value, assumptions.downside_eps_next_12m_sek),
        "comparison_return": benchmark, "excess_net_return": returns["net_return"] - benchmark, **returns,
    }


def model_market_values(
    gateway: CapitalGateway, request: ReadRequest, assumptions: Assumptions, access: CapitalAccess,
) -> dict:
    """Beräkna tillåtna kursmått även när rapporten bara får läsas av operatören."""
    market = gateway.model_market(request, access, (assumptions.instrument, assumptions.comparison),
                                  assumptions.start_day)
    with localcontext(prec=36, rounding=ROUND_HALF_UP):
        return _market_values(market, request, assumptions)


def _calculate(view: SourceView, assumptions: Assumptions) -> dict:
    data = view.data
    instrument = assumptions.instrument
    comparison = assumptions.comparison
    start, end = assumptions.start_day, view.request.price_day
    if instrument not in data.instruments or data.instruments[instrument].price_kind != "unadjusted_close":
        raise InvalidInputError("Analysen kräver en identifierad aktie med ojusterad stängningskurs.")
    if comparison not in data.instruments or data.instruments[comparison].price_kind != "total_return_index":
        raise InvalidInputError("Jämförelsen kräver ett totalavkastningsindex i SEK.")

    reports = sorted(
        (report for report in data.reports if report.instrument == instrument),
        key=lambda report: (report.period_end, report.available_at),
    )
    if not reports:
        raise BlockedError("Bolagsrapporten är ännu otillgänglig vid vald kunskapstidpunkt.")
    latest = reports[-1]
    prior = next((report for report in reversed(reports) if report.period_end < latest.period_end), None)
    if prior is None:
        raise BlockedError("Föregående kvartalsrapport saknas.")
    market = MarketObservations(data.quotes, data.events, data.event_coverage)
    values = _market_values(market, view.request, assumptions)
    exposure = sorted(
        (row for row in data.exposures if row.instrument == instrument and row.fund in data.snapshot.fund_values_sek),
        key=lambda row: (row.fund, row.observed_at),
    )
    quote_sources = {quote.source: data.sources[quote.source].origin for quote in data.quotes
                     if quote.instrument in {instrument, comparison} and start <= market_day(quote.observed_at) <= end}
    return {
        "report": latest.model_dump(mode="json"),
        "prior_report": prior.model_dump(mode="json"),
        "operating_profit_change_msek": latest.operating_profit_msek - latest.prior_year_operating_profit_msek,
        "operating_cash_flow_change_msek": latest.operating_cash_flow_msek - latest.prior_year_operating_cash_flow_msek,
        **values,
        "quote_source_origins": quote_sources,
        "snapshot": data.snapshot.model_dump(mode="json"),
        "historical_fund_exposures": [row.model_dump(mode="json") for row in exposure],
        "current_exposure_status": "unverified",
        "placement_mandate": False,
    }


def analyze(
    gateway: CapitalGateway, request: ReadRequest, assumptions: Assumptions, access: CapitalAccess,
    *, use: Use = "human",
) -> tuple[AnalysisReference, dict]:
    view = gateway.read(request, access, use=use)
    pinned = request.model_copy(update={
        "version_id": view.version.version_id, "as_of": request.as_of.astimezone(UTC),
    })
    with localcontext(prec=36, rounding=ROUND_HALF_UP):
        result = _calculate(view, assumptions)
    basis = {
        "method": METHOD, "request": pinned.model_dump(mode="json"), "assumptions": assumptions.model_dump(mode="json"),
    }
    return AnalysisReference(**basis, analysis_version=canonical_hash(basis | {"result": result})), result


def reopen(
    gateway: CapitalGateway, reference: AnalysisReference, access: CapitalAccess, *, use: Use = "human",
) -> dict:
    if reference.method != METHOD or reference.request.version_id is None:
        raise InvalidInputError("Referensen kräver en stödd metod och en låst källversion.")
    replayed, result = analyze(gateway, reference.request, reference.assumptions, access, use=use)
    if replayed.analysis_version != reference.analysis_version:
        raise InvalidInputError("Analysens kontrollsumma stämmer inte.")
    return result
