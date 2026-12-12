"""Skrivskyddad kapitalöversikt i Certa."""

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from agents.capital_lakebase import explain_period, explain_status
from agents.errors import HarnessError
from ai import AIError
from capital.approved_period import ApprovedPeriodUnavailable, load_approved_period
from capital.lakebase_status import SOURCE, CapitalStatusUnavailable, read_status
from web.handler import render, settings
from web.operator_auth import area_action
from web.operator_forms import HEADERS
from web.routes.auth import auth_form

LABELS = {"portfolios": "Portföljer", "portfolio_holdings": "Innehav", "trades": "Affärer"}


def _read_period(request):
    config = settings(request)
    path, checksum, decision = config.capital_period_file, config.capital_period_checksum, config.capital_period_decision
    if not (path or checksum or decision):
        return None, "Godkänt periodunderlag saknas."
    if path and checksum and decision:
        try:
            return load_approved_period(path, checksum, decision), None
        except ApprovedPeriodUnavailable:
            pass
    return None, "Det godkända periodunderlaget kunde inte verifieras."


def _render(request, *, counts=None, answer=None, period_answer=None, notice=None, status_code=200, period_result=None):
    period, period_notice = _read_period(request) if period_result is None else period_result
    response = render(request, "capital_lakebase.html", {
        "counts": counts, "answer": answer, "notice": notice, "source": SOURCE, "labels": LABELS,
        "approved_period": period, "period_notice": period_notice, "period_answer": period_answer,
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


async def explain_approved_period(request: Request):
    if settings(request).database != "lakebase":
        raise HTTPException(405, "Den här läsvägen gäller kapitalets godkända periodunderlag i Lakebase-läget.")
    form = await auth_form(request, {"csrf_token"}, max_bytes=4096)
    area_action(request, form)
    period_result = await run_in_threadpool(_read_period, request)
    period, _ = period_result
    try:
        counts = await run_in_threadpool(_read, request)
    except CapitalStatusUnavailable:
        counts = None
    if period is None:
        return await run_in_threadpool(_render, request, counts=counts, period_result=period_result, status_code=503)
    try:
        answer = await run_in_threadpool(explain_period, period)
    except (AIError, HarnessError):
        answer = None
    if not answer:
        return await run_in_threadpool(_render, request, counts=counts, period_result=period_result, status_code=503,
                                       notice="Agenten kunde inte förklara periodens siffror just nu.")
    return await run_in_threadpool(_render, request, counts=counts, period_result=period_result, period_answer=answer)
