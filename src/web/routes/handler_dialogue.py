"""Samtal med handläggaragenten: handläggarens startsida (projekt 12 steg 5, B-063).

Samtalen ligger i den gemensamma samtalsmodellen (H7) och listas under Senaste samtal i handläggarens
meny. Sidochatten i försäkringsvyerna är ett samtal här, med vyns kontext som etiketter (H3, G12).
"""

from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from agents.case_workspace import STATUS_LABELS
from services.errors import ServiceError
from web import side_chat, view_context
from web.handler import render
from web.operator_auth import area_action, area_actor, current_session
from web.operator_forms import HEADERS
from web.routes.auth import auth_form
from web.routes.company_dialogue import greeting

router = APIRouter()
TEAM = "forsakring"
ROOT = side_chat.TEAMS[TEAM].root

#: Förslagen på startsidan gäller det agenten klarar med listor, regler och ärendeuppdrag (B-063 H1, H5, H8).
SUGGESTIONS = (
    ("Dagens ärenden", "Vilka ärenden är öppna och vilka bör jag börja med?"),
    ("Handlägg löneunderlagen", "Handlägg de öppna löneunderlagsärendena enligt ärendepolicyn."),
    ("Förfallna fakturor", "Vilka fakturor har förfallit och vilka arbetsgivare gäller det?"),
    ("Regler", "Vad gäller för fribrev enligt produktreglerna?"),
)


def page(request, template, context, *, status_code=200):
    response = render(request, template, {"handler_dialogue_page": True, "work_labels": STATUS_LABELS, **context},
                      status_code=status_code)
    response.headers.update(HEADERS)
    return response


def workspace(request):
    value = side_chat.console_or_none(request, TEAM)
    if value is None:
        raise HTTPException(503, side_chat.TEAMS[TEAM].unavailable)
    return value


@router.get(ROOT)
def listing(request: Request):
    session = current_session(request)
    console = side_chat.console_or_none(request, TEAM)  # startsidan visar en notis när samtalen saknas (G3)
    items = console.listing(area_actor(request)) if console and session and session.user_id else []
    return page(request, "handler_dialogue.html", {"conversations": items, "dialogue": None,
        "available": console is not None, "greeting": greeting(), "suggestions": SUGGESTIONS,
        "conversation_id": uuid4().hex, "submission_key": uuid4().hex})


@router.get(ROOT + "/{ident}")
def detail(request: Request, ident: str):
    console, actor = workspace(request), area_actor(request)
    try:
        dialogue = console.view(ident, actor)
    except ServiceError:
        raise HTTPException(404, "Samtalet finns inte") from None
    return page(request, "handler_dialogue.html", {"conversations": console.listing(actor), "dialogue": dialogue,
                                                    "conversation_id": ident, "submission_key": uuid4().hex})


@router.post(ROOT + "/{ident}")
async def submit(request: Request, ident: str, background: BackgroundTasks):
    form = await auth_form(request, {"csrf_token", "message", "submission_key", "subject"})
    actor = area_action(request, form)
    console = workspace(request)
    try:
        turn_id = await run_in_threadpool(console.submit, ident, form.get("message", ""), actor=actor,
                                          key=form.get("submission_key", ""), subject=form.get("subject") or None)
    except (ValueError, ServiceError):
        raise HTTPException(409, "Meddelandet kunde inte beställas. Läs samtalet och kontrollera pågående arbete.") from None
    background.add_task(console.process, turn_id)
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)


@router.post(ROOT + "/{ident}/avbryt/{turn_id}")
async def interrupt(request: Request, ident: str, turn_id: str):
    form = await auth_form(request, {"csrf_token"})
    actor = area_action(request, form)
    try:
        await run_in_threadpool(workspace(request).interrupt, ident, turn_id, actor)
    except ServiceError:
        raise HTTPException(404, "Samtalet finns inte") from None
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)


# --- sidochatten i försäkringsvyerna (B-063 H3, B-062 G12) ---------------------------------------------


def side_fragment(request: Request, ident: str, key: str):
    console, actor = workspace(request), area_actor(request)
    try:
        dialogue = console.view(ident, actor)
    except ServiceError:
        raise HTTPException(404, "Samtalet finns inte") from None
    view = view_context.rebuild_handler(request, key)
    return page(request, "partials/side_chat.html",
                {"side": side_chat.panel(request, view, ident=ident, dialogue=dialogue, team=TEAM)})


@router.get(ROOT + "/{ident}/vy")
def side_view(request: Request, ident: str, vy: str = ""):
    return side_fragment(request, ident, vy)


@router.post(ROOT + "/{ident}/vy")
async def side_submit(request: Request, ident: str, background: BackgroundTasks):
    form = await auth_form(request, {"csrf_token", "message", "submission_key", "vy",
                                     *(f"ctx-{item}" for item in view_context.HANDLER_CONTEXT_IDS)})
    actor = area_action(request, form)
    console = workspace(request)
    key = form.get("vy", "")
    view = await run_in_threadpool(view_context.rebuild_handler, request, key)
    context = view.selected([name[4:] for name, value in form.items() if name.startswith("ctx-") and value == "1"])
    try:
        # Personens vy ger lässcope för just den personen och inga skrivverktyg (H3).
        turn_id = await run_in_threadpool(console.submit, ident, form.get("message", ""), actor=actor,
                                          key=form.get("submission_key", ""), context=context, subject=view.subject,
                                          allow_work=view.subject is None)
    except (ValueError, ServiceError):
        raise HTTPException(409, "Frågan kunde inte beställas. Läs samtalet och kontrollera pågående arbete.") from None
    background.add_task(console.process, turn_id)
    if request.headers.get("HX-Request") == "true":
        return await run_in_threadpool(side_fragment, request, ident, key)
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)
