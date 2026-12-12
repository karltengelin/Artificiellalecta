"""Skrivskyddad kapitalöversikt i Certa."""

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from agents.capital_lakebase import explain_status
from agents.errors import HarnessError
from ai import AIError
from capital.approved_period import ApprovedPeriodUnavailable, load_approved_period
from capital.lakebase_status import SOURCE, CapitalStatusUnavailable, read_status
from web.handler import render, settings
from web.operator_auth import area_action
from web.operator_forms import HEADERS
from web.routes.auth import auth_form

LABELS = {"portfolios": "Portföljer", "portfolio_holdings": "Innehav", "trades": "Affärer"}


def _render(request, *, counts=None, answer=None, notice=None, status_code=200):
    config = settings(request)
    path, checksum, decision = config.capital_period_file, config.capital_period_checksum, config.capital_period_decision
    period = None
    period_notice = "Godkänt periodunderlag saknas."
    if path or checksum or decision:
        period_notice = "Det godkända periodunderlaget kunde inte verifieras."
        if path and checksum and decision:
            try:
                period = load_approved_period(path, checksum, decision)
            except ApprovedPeriodUnavailable:
                pass
    response = render(request, "capital_lakebase.html", {
        "counts": counts, "answer": answer, "notice": notice, "source": SOURCE, "labels": LABELS,
        "approved_period": period, "period_notice": period_notice,
    }, status_code=status_code, check_database=False)
    response.headers.update(HEADERS)
    return response


def _read(request):
    url = settings(request).capital_read_database_url
    if not url:
        raise CapitalStatusUnavailable
    return read_status(url)


def _unavailable(request):
    return _render(request, status_code=503, notice="Lakebases driftstatus är tillfälligt otillgänglig.")


def overview(request: Request):
    try:
        counts = _read(request)
    except CapitalStatusUnavailable:
        return _unavailable(request)
    return _render(request, counts=counts)


async def explain(request: Request):
    if settings(request).database != "lakebase":
        raise HTTPException(405, "Den här läsvägen gäller kapitalets driftstatus i Lakebase.")
    form = await auth_form(request, {"csrf_token"}, max_bytes=4096)
    area_action(request, form)
    try:
        counts = await run_in_threadpool(_read, request)
    except CapitalStatusUnavailable:
        return await run_in_threadpool(_unavailable, request)
    try:
        answer = await run_in_threadpool(explain_status, counts)
    except (AIError, HarnessError):
        answer = None
    if not answer:
        return await run_in_threadpool(_render, request, counts=counts, status_code=503,
                                       notice="Agenten kunde inte förklara driftstatusen just nu.")
    return await run_in_threadpool(_render, request, counts=counts, answer=answer)
