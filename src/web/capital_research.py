"""Läsmodeller för kapitalets innehav och referensbolag i Certa."""

from dataclasses import dataclass
from datetime import UTC, datetime, time
from urllib.parse import urlencode, urlsplit

from fastapi import HTTPException

from capital.agent_tools import MARKET
from capital.analysis import pe_sensitivity
from capital.approved_period import PERIOD_TOOL
from capital.gateway import STOCKHOLM, market_day
from capital.report_case import ATLAS_ASSUMPTIONS, ATLAS_SHARE, read_atlas_reference
from services.errors import ServiceError
from web.presenters import number, sek
from web.view_context import ContextItem, ViewContext

ROOT = "/team/kapital"
HOLDINGS = ROOT + "/innehav"
COMPANIES = ROOT + "/bolag"
COMPANY = COMPANIES + "/" + ATLAS_SHARE
HOLDINGS_CONTEXT = "portfoljinnehav"
FUND_CONTEXT = "fondinnehav"
VALUATION_CONTEXT = "bolagsvardering"
SYNTHETIC_NAMES = {"TEST-RANTA": "Räntefond i SEK", "TEST-GLOBAL": "Global aktiefond",
                   "TEST-SVERIGE": "Svensk aktiefond"}
POSITION_READING_LIMIT = 20


@dataclass(frozen=True)
class Page:
    kind: str
    path: str
    view: ViewContext
    data: dict
    readings: dict


def _safe_link(reference):
    try:
        parts = urlsplit(reference)
        if parts.scheme == "https" and parts.hostname and not (parts.username or parts.password):
            return reference
    except ValueError:
        pass
    return None


def _reference(actor_id, as_of):
    try:
        return read_atlas_reference(actor_id, as_of)
    except (OSError, ServiceError):
        return None


def _exposure_rows(case, *, fund=None, instrument=None):
    if case is None:
        return ()
    rows = (row for row in case.data.exposures if (fund is None or row.fund == fund)
            and (instrument is None or row.instrument == instrument))
    return tuple({
        "fund": case.data.instruments[row.fund].label, "fund_id": row.fund,
        "instrument": case.data.instruments[row.instrument].label,
        "company_url": COMPANY if row.instrument == ATLAS_SHARE else None,
        "as_of": market_day(row.observed_at), "available_on": market_day(row.available_at), "weight_pct": (row.weight * 100).normalize(),
        "source": case.data.sources[row.source].title, "link": _safe_link(case.data.sources[row.source].reference),
    } for row in sorted(rows, key=lambda row: row.observed_at, reverse=True))


def _position_data(row):
    return {"instrument": row.instrument, "asset_class": row.bucket, "quantity": format(row.quantity, "f"),
            "price_sek": format(row.price_sek, "f"), "value_sek": format(row.value_sek, "f"),
            "weight_pct": format(row.weight_pct, "f")}


def _position_text(row):
    return (f"{row.instrument}: {number(row.quantity)} andelar, värde {sek(row.value_sek)}, "
            f"{number(row.weight_pct)} % av NAV.")


def holdings(actor_id, period, fund):
    positions = period.analysis.positions if period else None
    focused = next((row for row in positions or () if row.instrument == fund), None)
    if fund is not None and focused is None:
        raise HTTPException(404, "Innehavet finns inte i det verifierade periodunderlaget.")
    as_of = datetime.now(UTC)
    if period:
        as_of = min(as_of, datetime.combine(period.cutoff.date, time.max, tzinfo=STOCKHOLM))
    reference = _reference(actor_id, as_of) if positions else None
    rows = [
        {"position": row, "label": SYNTHETIC_NAMES.get(row.instrument, row.instrument),
         "url": HOLDINGS + "?" + urlencode({"fond": row.instrument})}
        for row in positions or ()
    ]
    if reference:
        for row in rows:
            instrument = reference.data.instruments.get(row["position"].instrument)
            if instrument:
                row["label"] = instrument.label
    items, readings, cash = [], {}, None
    if positions is not None:
        cash = next(row for row in period.analysis.allocation if row.bucket == "cash")
        subset = positions[:POSITION_READING_LIMIT]
        items.append(ContextItem(HOLDINGS_CONTEXT, "Portföljens innehav",
            "\n".join([f"{len(positions)} positioner. Nettokassa {sek(cash.value_sek)}.",
                       *(_position_text(row) for row in subset)])))
        details = {"price_date": period.analysis.price_date.isoformat(), "position_count": len(positions),
                   "positions": [_position_data(row) for row in subset]}
        if focused:
            items.append(ContextItem(FUND_CONTEXT, "Valt innehav", _position_text(focused)))
            details["selected_position"] = _position_data(focused)
        readings[PERIOD_TOOL] = details
    view = ViewContext("innehav", "Portföljens innehav", period.month.portfolio if period else "Portfölj",
                       period.cutoff.date.isoformat() if period else "ej verifierad", PERIOD_TOOL, tuple(items))
    return Page("holdings", HOLDINGS + "?" + urlencode({"fond": fund}) if focused else HOLDINGS, view, {
        "holdings": rows, "positions_available": positions is not None, "cash": cash,
        "fund": next((row for row in rows if row["position"] == focused), None),
        "exposures": _exposure_rows(reference, fund=fund) if focused else (),
        "position_reading_limit": POSITION_READING_LIMIT,
    }, readings)


def company(actor_id, period, instrument):
    if instrument is not None and instrument != ATLAS_SHARE:
        raise HTTPException(404, "Bolaget finns inte i rapportfallet.")
    case = _reference(actor_id, datetime.now(UTC))
    asset = case.data.instruments.get(ATLAS_SHARE) if case else None
    reports = sorted((row for row in case.data.reports if row.instrument == ATLAS_SHARE),
                     key=lambda row: row.period_end, reverse=True) if asset else []
    report = reports[0] if reports else None
    quote = next((row for row in case.data.quotes if row.instrument == ATLAS_SHARE
                  and market_day(row.observed_at) == case.request.price_day), None) if asset else None
    # Kursen och antagandena i övningsfallet har egen modellrätt. Rapport- och fondrader stannar i människovyn.
    valuation = None
    if quote and case.data.sources[quote.source].origin == "synthetic":
        prices = pe_sensitivity(quote.value, ATLAS_ASSUMPTIONS)
        valuation = prices[1] | {"base_eps_sek": ATLAS_ASSUMPTIONS.base_eps_next_12m_sek,
                                "downside_eps_sek": ATLAS_ASSUMPTIONS.downside_eps_next_12m_sek}
    readings, items = {}, ()
    if instrument and valuation and "model" in case.data.sources[quote.source].permitted:
        market = {name: format(value, "f") for name, value in valuation.items() if name != "change_pct"}
        market.update(price_day=case.request.price_day.isoformat(), valuation_kind="syntetiskt rapportfall")
        readings[MARKET] = market
        items = (ContextItem(VALUATION_CONTEXT, "Värderingsscenarier",
                  f"Kurs {sek(valuation['price_sek'])}. Basscenario: vinst per aktie {sek(valuation['base_eps_sek'])}, "
                  f"P/E {number(valuation['base_pe'])}. Nedscenario: vinst per aktie "
                  f"{sek(valuation['downside_eps_sek'])}, P/E {number(valuation['downside_pe'])}."),)
    view = ViewContext("bolagsakt" if instrument else "bolag", "Bolagsakt" if instrument else "Bevakade bolag",
                       "Diagnostiskt rapportfall", case.request.price_day.isoformat() if case else "ej verifierad",
                       MARKET, items)
    return Page("companies", COMPANY if instrument else COMPANIES, view, {
        "asset": asset, "company_open": instrument is not None, "atlas_url": COMPANY,
        "report": report, "report_source": case.data.sources[report.source] if report else None,
        "report_link": _safe_link(case.data.sources[report.source].reference) if report else None,
        "price_date": case.request.price_day if quote else None, "valuation": valuation,
        "exposures": _exposure_rows(case, instrument=ATLAS_SHARE),
        "case_version": case.version.version_id if case else "",
        "direct": next((row for row in period.analysis.positions or () if row.instrument == ATLAS_SHARE), None)
                  if period else None,
    }, readings)
