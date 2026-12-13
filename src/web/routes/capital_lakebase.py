"""Skrivskyddad kapitalöversikt i Certa."""

from uuid import uuid4

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from agents.capital_lakebase import answer_question, explain_period, explain_status
from agents.delegation import PERSONAL_NUMBER
from agents.errors import HarnessError
from ai import AIError
from capital.active_orders import pilot_session
from capital.model_portfolio import ACTIVE_SCENARIO, read_opening
from capital.approved_period import TRADE_READING_LIMIT, ApprovedPeriodUnavailable, from_opening, load_approved_period
from capital.lakebase_model_portfolio import read_model
from capital.lakebase_status import SOURCE, CapitalStatusUnavailable, read_status
from services.errors import ServiceError
from web import capital_question_suggestions, capital_research, capital_view_context, side_chat
from web.capital_lakebase_chat import Turn
from web.handler import render, settings
from web.operator_auth import area_action, area_actor, signed_in_session
from web.operator_forms import HEADERS
from web.routes.auth import auth_form

LABELS = {"portfolios": "Portföljer", "portfolio_holdings": "Innehav", "trades": "Affärer"}
ASK = "/team/kapital/samtal/fraga"
CONTEXT_FIELDS = {f"ctx-{key}": key for key in (
    *capital_view_context.LAKEBASE_LABELS, capital_research.HOLDINGS_CONTEXT, capital_research.FUND_CONTEXT,
    capital_research.VALUATION_CONTEXT,
)}


def active(request):
    config = settings(request)
    return config.database == "lakebase" or config.capital_order_test


def _scenario(config):
    return ACTIVE_SCENARIO if config.capital_order_test else config.capital_model_scenario


def _model(request):
    if not hasattr(request.state, "capital_opening"):
        config = settings(request)
        request.state.capital_opening = None
        if config.capital_order_test:
            try:
                with pilot_session(config.capital_order_test_url) as session:
                    request.state.capital_opening = read_opening(session, ACTIVE_SCENARIO)
            except (ServiceError, TypeError, ValueError, KeyError, ArithmeticError):
                pass
        elif config.capital_model_scenario and config.capital_read_database_url:
            try:
                request.state.capital_opening = read_model(config.capital_read_database_url, config.capital_model_scenario)
            except CapitalStatusUnavailable:
                pass
    return request.state.capital_opening


def _read_period(request):
    config = settings(request)
    opening = _model(request)
    scenario = _scenario(config)
    path, checksum, decision = config.capital_period_file, config.capital_period_checksum, config.capital_period_decision
    if path and checksum and decision:
        try:
            period = load_approved_period(path, checksum, decision)
            if (not scenario or
                    (period.month.portfolio == scenario
                     and (not opening or period.cutoff.date >= opening.model.snapshot.observed_at.date()))):
                return period, None
        except ApprovedPeriodUnavailable:
            pass
    if opening:
        return from_opening(opening), None
    if scenario:
        return None, "Modellportföljens öppningsbild kunde inte verifieras."
    if path or checksum or decision:
        return None, "Det godkända periodunderlaget kunde inte verifieras."
    return None, "Godkänt periodunderlag saknas."


def _scope(request, period, page):
    dataset = settings(request).dataset_ref
    if page and page.kind == "companies":
        return dataset, page.data["case_version"], "company"
    return dataset, period.checksum if period else "", "portfolio"


def _render(request, *, counts=None, answer=None, period_answer=None, question=None, question_answer=None,
            notice=None, status_code=200, period_result=None, selected=None, page=None):
    period, period_notice = _read_period(request) if period_result is None else period_result
    view = page.view if page else capital_view_context.lakebase(period)
    path = page.path if page else ASK
    scope = _scope(request, period, page)
    turns = signed_in_session(request).capital_chat.history(scope)
    if selected is None:
        selected = turns[-1].context if turns and turns[-1].path == path else ()
    actor_id = area_actor(request).id
    suggestions = (capital_question_suggestions.lakebase_detail(request, actor_id, page) if page else
                   capital_question_suggestions.lakebase(request, actor_id, counts, period))
    available = bool(page.readings) if page else counts is not None or period is not None
    chat = {
        "team": side_chat.LAKEBASE_CAPITAL,
        "action": path,
        "swap_target": "#capital-lakebase-workspace",
        "period_checksum": scope[1],
        "submission_key": uuid4().hex,
        "view": view,
        "machine": view.machine(),
        "selected": selected,
        "draft": question if question and not question_answer else "",
        "suggestions": suggestions,
        "dialogue": {"turns": [
            {"instruction": turn.question, "result": {"summary": turn.answer},
             "context": [{"label": label} for label in turn.labels]} for turn in turns
        ]} if turns else None,
    } if available else None
    template = "capital_lakebase_research.html" if page else "capital_lakebase.html"
    response = render(request, template, {
        "counts": counts, "answer": answer, "notice": notice, "source": SOURCE, "labels": LABELS,
        "approved_period": period, "period_notice": period_notice, "period_answer": period_answer,
        "question": question, "question_answer": question_answer, "suggestions": suggestions,
        "capital_chat": chat, "bridge": capital_view_context.lakebase_bridge(period) if not page else None,
        "capital_page": page.kind if page else "overview", **(page.data if page else {}),
        "trades": period.trades if period and not page else (), "trade_reading_limit": TRADE_READING_LIMIT,
    }, status_code=status_code, check_database=False)
    response.headers.update(HEADERS)
    return response


def _read(request):
    config = settings(request)
    if config.capital_order_test:
        raise CapitalStatusUnavailable
    url = config.capital_read_database_url
    if not url:
        raise CapitalStatusUnavailable
    return read_status(url)


def _counts_or_none(request):
    try:
        return _read(request)
    except CapitalStatusUnavailable:
        return None


def overview(request: Request):
    counts, period_result = _counts_or_none(request), _read_period(request)
    return _render(request, counts=counts, period_result=period_result,
                   status_code=503 if counts is None and period_result[0] is None else 200)


def _detail(request, kind, ident, period):
    actor = area_actor(request)
    presentation = capital_research.holdings if kind == "holdings" else capital_research.company
    config = settings(request)
    opening = _model(request)
    return presentation(actor.id, period, ident, registry=opening,
                        registry_required=bool(_scenario(config)))


async def detail(request: Request, kind: str, ident: str | None):
    if not active(request):
        raise HTTPException(404, "Vyn är en del av kapitalytan i Lakebase.")
    if request.method == "POST":
        return await ask(request, kind, ident)
    return await run_in_threadpool(_show_detail, request, kind, ident)


def _show_detail(request, kind, ident):
    period_result = _read_period(request)
    page = _detail(request, kind, ident, period_result[0])
    return _render(request, period_result=period_result, page=page)


def _ask(request, form, question, kind, ident):
    period_result = _read_period(request)
    period, _ = period_result
    page = _detail(request, kind, ident, period) if kind else None
    scope = _scope(request, period, page)
    view = page.view if page else capital_view_context.lakebase(period)
    path = page.path if page else ASK
    counts = None if page else _counts_or_none(request)
    chosen = tuple(key for field, key in CONTEXT_FIELDS.items() if form.get(field) == "1")
    if (form.get("period_checksum", scope[1]) != scope[1] or
            (chosen and ("period_checksum" not in form or set(chosen) - {item.id for item in view.items}))):
        return _render(request, counts=counts, period_result=period_result, question=question, page=page,
                       notice="Vyns underlag har ändrats. Välj kontext igen.", status_code=409)
    if (page and not page.readings) or (not page and period is None and counts is None):
        return _render(request, period_result=period_result, page=page, status_code=503)

    chat = signed_in_session(request).capital_chat
    key = form.get("submission_key", "") or uuid4().hex
    if not chat.lock.acquire(blocking=False):
        return _render(request, counts=counts, period_result=period_result, question=question, selected=chosen, page=page,
                       notice="Vänta på svaret innan du skickar nästa fråga.", status_code=409)
    try:
        history = chat.history(scope)
        existing = next((turn for turn in history if turn.key == key), None)
        if existing and (existing.question != question or existing.context != chosen or existing.path != path):
            return _render(request, counts=counts, period_result=period_result, question=question, selected=chosen, page=page,
                           notice="Frågan har redan skickats. Försök igen med formuläret nedan.", status_code=409)
        if existing:
            answer = existing.answer
        else:
            previous = "\n\n".join(f"Tidigare fråga: {turn.question}\nTidigare svar: {turn.answer}"
                                   for turn in history[-6:])[-12000:]
            try:
                selected_context = view.selected(chosen)
                if settings(request).capital_order_test:
                    answer = answer_question(question, counts, None if kind == "companies" else period,
                                             context=selected_context, history=previous, public_news=True,
                                             view_readings=page.readings if page else None)
                else:
                    answer = answer_question(question, counts, None if kind == "companies" else period,
                                             context=selected_context, history=previous,
                                             view_readings=page.readings if page else None)
            except (AIError, HarnessError):
                answer = None
            if answer:
                chat.remember(scope, Turn(key, question, chosen, answer, path,
                                          tuple(item["label"] for item in selected_context)))
    finally:
        chat.lock.release()
    return _render(request, counts=counts, period_result=period_result, question=question, question_answer=answer,
                   selected=chosen, page=page, notice=None if answer else "Agenten kunde inte besvara frågan just nu.",
                   status_code=200 if answer else 503)


async def ask(request: Request, kind: str | None = None, ident: str | None = None):
    if not active(request):
        raise HTTPException(405, "Den här frågevägen gäller kapitalöversikten i Lakebase.")
    form = await auth_form(request, {"csrf_token", "message", "submission_key", "period_checksum", *CONTEXT_FIELDS},
                           max_bytes=65536)
    area_action(request, form)
    question = form.get("message", "").strip()
    if not question or len(question) > 6000:
        raise HTTPException(422, "Skriv en fråga på högst 6000 tecken.")
    if PERSONAL_NUMBER.search(question) or "@" in question:
        raise HTTPException(422, "Kapitaldialogen tar inte emot personnummer eller e-postadresser.")
    if any(form[field] != "1" for field in CONTEXT_FIELDS.keys() & form.keys()):
        raise HTTPException(400, "Ogiltig vykontext.")
    submission_key = form.get("submission_key")
    if submission_key is not None and (
        len(submission_key) != 32 or any(ch not in "0123456789abcdef" for ch in submission_key)
    ):
        raise HTTPException(400, "Ogiltig frågereferens.")
    return await run_in_threadpool(_ask, request, form, question, kind, ident)


async def explain(request: Request):
    if not active(request):
        raise HTTPException(405, "Den här läsvägen gäller kapitalets driftstatus i Lakebase.")
    form = await auth_form(request, {"csrf_token"}, max_bytes=4096)
    area_action(request, form)
    counts = await run_in_threadpool(_counts_or_none, request)
    if counts is None:
        return await run_in_threadpool(_render, request, status_code=503)
    try:
        answer = await run_in_threadpool(explain_status, counts)
    except (AIError, HarnessError):
        answer = None
    if not answer:
        return await run_in_threadpool(_render, request, counts=counts, status_code=503,
                                       notice="Agenten kunde inte förklara driftstatusen just nu.")
    return await run_in_threadpool(_render, request, counts=counts, answer=answer)


async def explain_approved_period(request: Request):
    if not active(request):
        raise HTTPException(405, "Den här läsvägen gäller kapitalets godkända periodunderlag i Lakebase-läget.")
    form = await auth_form(request, {"csrf_token"}, max_bytes=4096)
    area_action(request, form)
    period_result = await run_in_threadpool(_read_period, request)
    period, _ = period_result
    counts = await run_in_threadpool(_counts_or_none, request)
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
