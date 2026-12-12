"""Startsida, historik och sidochatt för kapitalförvaltaren i Demo."""

from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from services.errors import InvalidInputError, NotFoundError, ServiceError
from web import capital_view_context, side_chat
from web.handler import render, settings
from web.operator_auth import area_action, area_actor
from web.operator_forms import HEADERS
from web.routes import capital_lakebase
from web.routes.auth import auth_form
from web.routes.company_dialogue import greeting

router = APIRouter()
TEAM = capital_view_context.TEAM
ROOT = side_chat.TEAMS[TEAM].root
CONTEXT_FIELD = "ctx-" + capital_view_context.CONTEXT_ID
SUGGESTIONS = (
    ("Källtäckning", "Vilka källor kan du använda för rapportanalysen?"),
    ("Morgonbevakning", "Hur ser källtäckningen ut och hur många händelser väntar på uppföljning?"),
    ("Portföljen", "Vad är portföljvärdet och hur mycket fri kassa finns i den simulerade portföljen?"),
)


def _console(request, *, required=True):
    if settings(request).database != "demo":
        raise HTTPException(403, side_chat.TEAMS[TEAM].unavailable)
    if required:
        return side_chat.require(request, TEAM)
    return side_chat.console_or_none(request, TEAM)


def _page(request, template, **context):
    response = render(request, template, context, check_database=False)
    response.headers.update(HEADERS)
    return response


def _dialogue_page(request, console, actor, dialogue=None):
    return _page(request, "capital_dialogue.html", root=ROOT, dialogue=dialogue, available=console is not None,
                 greeting=greeting(), suggestions=SUGGESTIONS, conversations=console.listing(actor) if console else (),
                 conversation_id=dialogue["id"] if dialogue else uuid4().hex, submission_key=uuid4().hex)


@router.get(ROOT)
def listing(request: Request):
    actor = area_actor(request)
    if settings(request).database == "lakebase":
        return capital_lakebase.overview(request)
    return _dialogue_page(request, _console(request, required=False), actor)


@router.post(ROOT)
async def explain_lakebase_status(request: Request):
    return await capital_lakebase.explain(request)


@router.post(ROOT + "/periodanalys")
async def explain_lakebase_period(request: Request):
    return await capital_lakebase.explain_approved_period(request)


def _view(console, ident, actor):
    try:
        return console.view(ident, actor)
    except NotFoundError as exc:
        raise HTTPException(404, "Samtalet finns inte.") from exc


@router.get(ROOT + "/{ident}")
def detail(request: Request, ident: str):
    actor, console = area_actor(request), _console(request)
    return _dialogue_page(request, console, actor, _view(console, ident, actor))


def _view_source(console, actor, key):
    try:
        reading = console.sources.read(actor.id, key)
        return capital_view_context.describe(key, reading), reading
    except NotFoundError as exc:
        raise HTTPException(404, "Underlaget finns inte.") from exc
    except (ValueError, ServiceError) as exc:
        raise HTTPException(400, "Kapitalvyn kunde inte läsas.") from exc


def _side(request, ident, view, dialogue):
    return _page(request, "partials/side_chat.html",
                 side=side_chat.panel(request, view, ident=ident, dialogue=dialogue, team=TEAM))


@router.get(ROOT + "/{ident}/vy")
def side_view(request: Request, ident: str, vy: str = ""):
    actor, console = area_actor(request), _console(request)
    dialogue = _view(console, ident, actor)
    view, _ = _view_source(console, actor, vy)
    return _side(request, ident, view, dialogue)


async def _submit(request, ident, background, *, side=False):
    allowed = {"csrf_token", "message", "submission_key"}
    form = await auth_form(request, allowed | ({"vy", CONTEXT_FIELD} if side else set()), max_bytes=65536)
    actor, console = area_action(request, form), _console(request)
    view, context, reading = None, None, None
    if side:
        view, snapshot = await run_in_threadpool(_view_source, console, actor, form.get("vy", ""))
        if form.get(CONTEXT_FIELD) == "1":
            context, reading = view.selected([capital_view_context.CONTEXT_ID]), snapshot
    try:
        turn_id = await run_in_threadpool(console.submit, ident, form.get("message", ""), actor=actor,
            key=form.get("submission_key", ""), view_key=view.key if view else None, context=context, reading=reading)
    except NotFoundError as exc:
        raise HTTPException(404, "Samtalet finns inte.") from exc
    except InvalidInputError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ServiceError as exc:
        raise HTTPException(409, str(exc)) from exc
    background.add_task(console.process, turn_id)
    if side and request.headers.get("HX-Request") == "true":
        dialogue = await run_in_threadpool(_view, console, ident, actor)
        return _side(request, ident, view, dialogue)
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)


@router.post(ROOT + "/{ident}")
async def submit(request: Request, ident: str, background: BackgroundTasks):
    return await _submit(request, ident, background)


@router.post(ROOT + "/{ident}/vy")
async def side_submit(request: Request, ident: str, background: BackgroundTasks):
    return await _submit(request, ident, background, side=True)


@router.post(ROOT + "/{ident}/avbryt/{turn_id}")
async def interrupt(request: Request, ident: str, turn_id: str):
    form = await auth_form(request, {"csrf_token"})
    actor, console = area_action(request, form), _console(request)
    try:
        await run_in_threadpool(console.interrupt, ident, turn_id, actor)
    except NotFoundError as exc:
        raise HTTPException(404, "Samtalet finns inte.") from exc
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)
