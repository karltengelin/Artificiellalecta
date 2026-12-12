"""Skrivskyddad kapitalöversikt i Certa."""

from uuid import uuid4

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from agents.capital_lakebase import answer_question, explain_period, explain_status
from agents.delegation import PERSONAL_NUMBER
from agents.errors import HarnessError
from ai import AIError
from capital.approved_period import TRADE_READING_LIMIT, ApprovedPeriodUnavailable, load_approved_period
from capital.lakebase_status import SOURCE, CapitalStatusUnavailable, read_status
from web import capital_question_suggestions, capital_view_context, side_chat
from web.capital_lakebase_chat import Turn
from web.handler import render, settings
from web.operator_auth import area_action, area_actor, signed_in_session
from web.operator_forms import HEADERS
from web.routes.auth import auth_form

LABELS = {"portfolios": "Portföljer", "portfolio_holdings": "Innehav", "trades": "Affärer"}
ASK = "/team/kapital/samtal/fraga"
CONTEXT_FIELDS = {f"ctx-{key}": key for key in capital_view_context.LAKEBASE_LABELS}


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


def _scope(request, period):
    return settings(request).dataset_ref, period.checksum if period else ""


def _render(request, *, counts=None, answer=None, period_answer=None, question=None, question_answer=None,
            notice=None, status_code=200, period_result=None, selected=None):
    period, period_notice = _read_period(request) if period_result is None else period_result
    view = capital_view_context.lakebase(period)
    scope = _scope(request, period)
    turns = signed_in_session(request).capital_chat.history(scope)
    selected = (turns[-1].context if turns else ()) if selected is None else selected
    suggestions = capital_question_suggestions.lakebase(request, area_actor(request).id, counts, period)
    chat = {
        "team": side_chat.LAKEBASE_CAPITAL,
        "action": ASK,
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
             "context": view.selected(turn.context)} for turn in turns
        ]} if turns else None,
    } if counts is not None or period else None
    response = render(request, "capital_lakebase.html", {
        "counts": counts, "answer": answer, "notice": notice, "source": SOURCE, "labels": LABELS,
        "approved_period": period, "period_notice": period_notice, "period_answer": period_answer,
        "question": question, "question_answer": question_answer, "suggestions": suggestions,
        "capital_chat": chat, "bridge": capital_view_context.lakebase_bridge(period),
        "trades": period.trades if period else (), "trade_reading_limit": TRADE_READING_LIMIT,
    }, status_code=status_code, check_database=False)
    response.headers.update(HEADERS)
    return response


def _read(request):
    url = settings(request).capital_read_database_url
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


def _ask(request, form, question):
    period_result = _read_period(request)
    period, _ = period_result
    scope = _scope(request, period)
    view = capital_view_context.lakebase(period)
    chosen = tuple(key for field, key in CONTEXT_FIELDS.items() if form.get(field) == "1")
    if (form.get("period_checksum", scope[1]) != scope[1] or
            (chosen and ("period_checksum" not in form or set(chosen) - {item.id for item in view.items}))):
        return _render(request, counts=_counts_or_none(request), period_result=period_result, question=question,
                       notice="Periodunderlaget har ändrats. Välj kontext igen.", status_code=409)
    counts = _counts_or_none(request)
    if period is None and counts is None:
        return _render(request, period_result=period_result, status_code=503)

    chat = signed_in_session(request).capital_chat
    key = form.get("submission_key", "") or uuid4().hex
    if not chat.lock.acquire(blocking=False):
        return _render(request, counts=counts, period_result=period_result, question=question, selected=chosen,
                       notice="Vänta på svaret innan du skickar nästa fråga.", status_code=409)
    try:
        history = chat.history(scope)
        existing = next((turn for turn in history if turn.key == key), None)
        if existing and (existing.question != question or existing.context != chosen):
            return _render(request, counts=counts, period_result=period_result, question=question, selected=chosen,
                           notice="Frågan har redan skickats. Försök igen med formuläret nedan.", status_code=409)
        if existing:
            answer = existing.answer
        else:
            previous = "\n\n".join(f"Tidigare fråga: {turn.question}\nTidigare svar: {turn.answer}"
                                   for turn in history[-6:])[-12000:]
            try:
                answer = answer_question(question, counts, period, context=view.selected(chosen), history=previous)
            except (AIError, HarnessError):
                answer = None
            if answer:
                chat.remember(scope, Turn(key, question, chosen, answer))
    finally:
        chat.lock.release()
    return _render(request, counts=counts, period_result=period_result, question=question, question_answer=answer,
                   selected=chosen, notice=None if answer else "Agenten kunde inte besvara frågan just nu.",
                   status_code=200 if answer else 503)


async def ask(request: Request):
    if settings(request).database != "lakebase":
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
    return await run_in_threadpool(_ask, request, form, question)


async def explain(request: Request):
    if settings(request).database != "lakebase":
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
    if settings(request).database != "lakebase":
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
