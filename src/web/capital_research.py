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


def _registered_exposures(registry, *, known_on, fund=None, instrument=None):
    if registry is None:
        return ()
    model = registry.model
    funds = {item.isin: item.name for item in model.funds}
    names = {item.isin: item.name for item in model.companies}
    rows = (row for row in model.exposures if row.verified_on <= known_on
            and (fund is None or row.fund_isin == fund) and (instrument is None or row.instrument_isin == instrument))
    return tuple({
        "fund": funds[row.fund_isin], "fund_id": row.fund_isin, "instrument": names[row.instrument_isin],
        "company_url": COMPANIES + "/" + row.instrument_isin, "as_of": row.as_of,
        "available_on": row.verified_on, "weight_pct": row.weight_pct, "source": row.source_title,
        "link": _safe_link(row.source_url), "locator": row.locator,
    } for row in sorted(rows, key=lambda row: (row.as_of, row.fund_isin, row.instrument_isin), reverse=True))


def holdings(actor_id, period, fund, *, registry=None, registry_required=False):
    positions = period.analysis.positions if period else None
    focused = next((row for row in positions or () if row.instrument == fund), None)
    if fund is not None and focused is None:
        raise HTTPException(404, "Innehavet finns inte i det verifierade periodunderlaget.")
    as_of = datetime.now(UTC)
    if period:
        as_of = min(as_of, datetime.combine(period.cutoff.date, time.max, tzinfo=STOCKHOLM))
    reference = _reference(actor_id, as_of) if positions and not registry_required else None
    rows = [
        {"position": row, "label": SYNTHETIC_NAMES.get(row.instrument, row.instrument),
         "url": HOLDINGS + "?" + urlencode({"fond": row.instrument})}
        for row in positions or ()
    ]
    if registry:
        names = {item.isin: item.name for item in (*registry.model.funds, *registry.model.companies)}
        for row in rows:
            row["label"] = names.get(row["position"].instrument, row["label"])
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
    exposures = ()
    if focused:
        exposures = (_registered_exposures(registry, known_on=market_day(as_of), fund=fund)
                     if registry_required else _exposure_rows(reference, fund=fund))
    view = ViewContext("innehav", "Portföljens innehav", period.month.portfolio if period else "Portfölj",
                       period.cutoff.date.isoformat() if period else "ej verifierad", PERIOD_TOOL, tuple(items))
    return Page("holdings", HOLDINGS + "?" + urlencode({"fond": fund}) if focused else HOLDINGS, view, {
        "holdings": rows, "positions_available": positions is not None, "cash": cash,
        "fund": next((row for row in rows if row["position"] == focused), None),
        "exposures": exposures,
        "position_reading_limit": POSITION_READING_LIMIT,
    }, readings)


def company(actor_id, period, instrument, *, registry=None, registry_required=False):
    if not registry_required:
        return _atlas_company(actor_id, period, instrument)
    now = market_day(datetime.now(UTC))
    companies = registry.model.companies if registry else ()
    selected = next((company for company in companies if company.isin == instrument), None)
    if instrument is not None and selected is None:
        raise HTTPException(404, "Bolaget finns inte i det registrerade kapitalunderlaget.")
    exposures = _registered_exposures(registry, known_on=now)
    dated = {row["company_url"] for row in exposures}
    direct = {row.instrument for row in (period.analysis.positions or ())} if period else set()
    # Det gamla diagnostiska rapportfallet kan läsas för just B-aktien.
    atlas = _atlas_company(actor_id, period, ATLAS_SHARE) if selected and selected.isin == ATLAS_SHARE else None
    entries = []
    for item in sorted(companies, key=lambda row: row.name.casefold()):
        url = COMPANIES + "/" + item.isin
        status = "Portföljkoppling ej verifierad"
        if item.isin in direct:
            status = "Verifierat direkt innehav"
        elif url in dated:
            status = "Daterad fondrad"
        entries.append({"name": item.name, "url": url, "selected": item == selected,
                        "summary": item.purpose, "link_status": status})
    info = atlas.data if atlas else {}
    view = atlas.view if atlas else ViewContext("bolag", "Bolagsregister", "Modellportfölj", now.isoformat(), MARKET, ())
    return Page("companies", COMPANIES + "/" + instrument if selected else COMPANIES, view, info | {
        "company_rows": entries, "company_open": selected is not None, "company_name": selected.name if selected else None,
        "company_meta": f"ISIN {selected.isin}" if selected else None,
        "company_purpose": selected.purpose if selected else None,
        "exposures": tuple(row for row in exposures if row["company_url"] == COMPANIES + "/" + instrument)
                     if selected else (),
        "case_version": registry.version if registry else "",
    }, atlas.readings if atlas else {})


def _atlas_company(actor_id, period, instrument):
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
        "company_open": instrument is not None, "company_name": asset.label if asset else None,
        "company_meta": f"{asset.issuer} · {asset.currency}" if asset else None,
        "company_purpose": None,
        "company_rows": [{"name": "Atlas Copco B", "url": COMPANY, "selected": instrument is not None,
                          "summary": case.data.sources[report.source].title if report else "Rapportunderlag saknas",
                          "link_status": "Verifierat direkt innehav" if (period and any(
                              row.instrument == ATLAS_SHARE for row in period.analysis.positions or ()
                          )) else "Aktuell exponering ej verifierad"}] if asset else [],
        "report": report, "report_source": case.data.sources[report.source] if report else None,
        "report_link": _safe_link(case.data.sources[report.source].reference) if report else None,
        "price_date": case.request.price_day if quote else None, "valuation": valuation,
        "exposures": _exposure_rows(case, instrument=ATLAS_SHARE),
        "case_version": case.version.version_id if case else "",
    }, readings)
