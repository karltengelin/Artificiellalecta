"""Kapitalförvaltningens rapportanalys och bevakning i lokal demo."""

from decimal import Decimal
from sqlite3 import Error as SQLiteError
from typing import Annotated
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from agents.capital_assignment import CapitalAssignment
from agents.journal import JournalError, read_journal
from agents.trace import run_trace
from capital.analysis import Assumptions, pe_sensitivity
from capital.gateway import ReadRequest
from capital.report_case import (
    ATLAS_ASSUMPTIONS, ATLAS_QUESTION, ATLAS_SCOPE, ATLAS_SHARE, TEST_GUIDELINE, PriorForecast, atlas_access, forecast_for, workspace_path,
)
from capital.sources import Record
from capital.watch import CapitalWatch
from capital.workspace import CapitalWorkspace, Position, Review, Thesis
from services.errors import AccessDeniedError, BlockedError, ConflictError, InvalidInputError, NotFoundError, ServiceError
from web import capital_view_context
from web.handler import render, service, settings
from web.operator_auth import area_action, area_actor, check_origin, current_session, operator_action, operator_actor
from web.operator_forms import HEADERS
from web.routes.auth import auth_form
from web.routes import capital_lakebase

router = APIRouter()
ROOT = "/team/kapital"
MAX_MANIFEST = 512 * 1024
STATUS = {
    "preparing": "Påbörjat", "analysis_saved": "Analys sparad", "awaiting_review": "Väntar på granskning",
    "approved": "Godkänt", "returned": "Återremitterat", "source_updated": "Ny källversion",
    "agent_running": "Agentberedning startad", "agent_waiting": "Väntar på operatören",
}
ANALYSIS_FIELDS = {
    "as_of", "price_day", "start_day", "base_eps_next_12m_sek", "downside_eps_next_12m_sek",
    "reason", "comparison", "observation", "thesis", "counterargument", "trigger",
}
EPS = Annotated[Decimal, Field(max_digits=10, decimal_places=4)]


class ScenarioEPS(Record):
    base_eps_next_12m_sek: EPS
    downside_eps_next_12m_sek: EPS


def _workspace(request: Request, actor_id: str) -> CapitalWorkspace:
    config = settings(request)
    if config.database != "demo":
        raise HTTPException(403, "Kapitalets diagnostiska arbetsyta kräver Demo.")
    workspace = CapitalWorkspace(workspace_path(config.demo_path))
    workspace.seed(atlas_access(actor_id, "source_owner"))
    return workspace


def central_status(request: Request) -> dict | None:
    config = settings(request)
    session = current_session(request)
    path = workspace_path(config.demo_path)
    if config.database != "demo" or not session or not session.operator_id or not path.is_file():
        return None
    access = atlas_access(session.operator_id, "operator")
    try:
        workspace = CapitalWorkspace(path)
        view = workspace.gateway.read(workspace.current_request(access), access)
        pending = sum(item.status(view.version.version_id) == "awaiting_review"
                      for item in workspace.listing(access))
        watch = CapitalWatch(workspace).overview(access)
        return {"pending": pending, "coverage": not view.price_issues, "watch": watch["run"], "paused": watch["paused"]}
    except (OSError, ServiceError, SQLiteError):
        return {"pending": 0, "coverage": False}


def _safe_link(reference: str) -> str | None:
    try:
        link = urlsplit(reference)
        if link.scheme == "https" and link.hostname and not link.username and not link.password:
            return reference
    except ValueError:
        pass
    return None


def _error(exc: ServiceError) -> HTTPException:
    if isinstance(exc, AccessDeniedError):
        return HTTPException(403, "Kapitalåtgärden kräver behörighet i det diagnostiska rapportfallet.")
    if isinstance(exc, NotFoundError):
        return HTTPException(404, str(exc))
    if isinstance(exc, (BlockedError, ConflictError)):
        return HTTPException(409, str(exc))
    return HTTPException(422, str(exc))


def _version_context(workspace, work_id, analysis_id, reader):
    event, reference, metrics = workspace.evidence(work_id, analysis_id, reader)
    view = workspace.gateway.read(reference.request, reader)
    return {"event": event, "reference": reference, "metrics": metrics,
            "view": view, "source_links": {key: _safe_link(source.reference) for key, source in view.data.sources.items()}}


def _traces(workspace, root_id):
    def read(run_id):
        try:
            events, partial = read_journal(workspace.journal_dir / f"{run_id}.jsonl")
        except (JournalError, OSError):
            return [], None
        trace = run_trace(run_id, events, corrupt=partial)
        return events, trace

    events, root = read(root_id)
    if root is None:
        return (), None
    children = [read(event["child_run_id"])[1] for event in events if event["type"] == "delegation_started"]
    ended = next((event for event in reversed(events) if event["type"] == "run_ended"), {})
    usage = (ended.get("delegation") or {}).get("root_usage") or ended.get("root_usage") or {}
    return (root, *(child for child in children if child)), usage.get("cost_usd")


def _page(request: Request, actor_id: str, *, work_id=None, version=None, compare=None, error=None,
          status=200, form_values=None, position_values=None):
    workspace = _workspace(request, actor_id)
    reader = atlas_access(actor_id, "portfolio_manager")
    latest = workspace.current_request(reader)
    current = workspace.gateway.read(latest, reader)
    comparisons = {key: value.label for key, value in current.data.instruments.items()
                   if value.price_kind == "total_return_index"}
    preview_assumptions = ATLAS_ASSUMPTIONS.model_copy(update={
        "comparison": next(iter(comparisons), ATLAS_ASSUMPTIONS.comparison)
        if ATLAS_ASSUMPTIONS.comparison not in comparisons else ATLAS_ASSUMPTIONS.comparison,
    })
    item = workspace.open(work_id, reader) if work_id else None
    alternatives = tuple(event for event in reversed(item.events) if event.kind == "analysis") if item else ()
    selected = None
    comparison = None
    agent_position = item.agent_position if item else None
    agent_start = next((event for event in item.events if event.kind == "agent_started"), None) if item else None
    traces, root_cost = _traces(workspace, agent_start.details["run_id"]) if agent_start else ((), None)
    if agent_position and item.analysis and agent_position.basis == item.analysis.checksum:
        position_values = agent_position.details | (position_values or {})
    if item and (version or item.analysis):
        selected = _version_context(workspace, item.id, version or item.analysis.checksum, reader)
        if compare and compare != selected["event"].checksum:
            comparison = _version_context(workspace, item.id, compare, reader)
    metrics = None
    report_view = current
    preview_error = None
    if selected:
        metrics = selected["metrics"]
        report_view = selected["view"]
    else:
        if agent_start:
            report_view = workspace.gateway.read(ReadRequest.model_validate(agent_start.details["request"]), reader)
        try:
            _, metrics = workspace.preview(report_view.request, preview_assumptions, reader)
        except (BlockedError, InvalidInputError) as exc:
            preview_error = str(exc)
    reports = sorted((entry for entry in report_view.data.reports if entry.instrument == ATLAS_SHARE),
                     key=lambda entry: entry.period_end, reverse=True)
    if selected:
        stored_forecast = selected["event"].details.get("prior_forecast")
        forecast = PriorForecast.model_validate(stored_forecast) if stored_forecast else None
    else:
        forecast = forecast_for(reports[0].period_end, report_view.request) if reports else None
    editor = preview_assumptions.model_dump(mode="json") | {
        "as_of": latest.as_of.isoformat(), "price_day": latest.price_day.isoformat(), "reason": "",
    }
    if item and item.analysis:
        previous = item.analysis.details
        editor.update(previous["reference"]["assumptions"])
        if editor["comparison"] not in comparisons:
            editor["comparison"] = preview_assumptions.comparison
        editor.update(previous["thesis"])
        if previous["reference"]["request"]["version_id"] == latest.version_id:
            editor.update({key: previous["reference"]["request"][key] for key in ("as_of", "price_day")})
    editor.update(form_values or {})
    listing = workspace.listing(reader) if item is None else ()
    view_key = f"rapportanalys:{item.id}:{selected['event'].checksum}" if selected else "rapportanalys"
    assumptions = selected["reference"].assumptions if selected else preview_assumptions
    sensitivity = pe_sensitivity(metrics["close_sek"], assumptions) if metrics else ()
    response = render(request, "capital_workspace.html", {
        "operator_page": True, "root": ROOT, "latest": latest, "reports": reports, "metrics": metrics,
        "forecast": forecast, "preview_error": preview_error, "preview_inputs": preview_assumptions,
        "forecast_change": (selected["reference"].assumptions if selected else preview_assumptions).base_eps_next_12m_sek
        - forecast.eps_sek if forecast else None, "test_guideline": TEST_GUIDELINE,
        "item": item, "listing": listing, "report_request_id": uuid4().hex, "question_request_id": uuid4().hex,
        "price_sensitivity": sensitivity,
        "selected": selected, "comparison": comparison, "alternatives": alternatives, "editor": editor,
        "report_view": report_view, "current": current, "question": ATLAS_QUESTION, "statuses": STATUS,
        "comparisons": comparisons, "error_message": error, "position_values": position_values or {},
        "source_links": {key: _safe_link(source.reference) for key, source in report_view.data.sources.items()},
        "agent_start": agent_start, "agent_position": agent_position, "traces": traces, "root_cost": root_cost,
        "side": capital_view_context.panel(request, actor_id, view_key),
    }, status_code=status, check_database=False)
    response.headers.update(HEADERS)
    return response


@router.get(ROOT)
def board(request: Request):
    actor = area_actor(request)
    if settings(request).database == "lakebase":
        return capital_lakebase.overview(request)
    try:
        return _page(request, actor.id)
    except ServiceError as exc:
        raise _error(exc) from None


@router.api_route(ROOT + "/innehav", methods=["GET", "POST"])
async def holdings(request: Request, fond: str | None = None):
    return await capital_lakebase.detail(request, "holdings", fond)


@router.get(ROOT + "/bolag")
async def companies(request: Request):
    return await capital_lakebase.detail(request, "companies", None)


@router.api_route(ROOT + "/bolag/{instrument}", methods=["GET", "POST"])
async def company(request: Request, instrument: str):
    return await capital_lakebase.detail(request, "companies", instrument)


@router.get(ROOT + "/bevakning")
def watch_page(request: Request):
    actor = area_actor(request)
    watch = CapitalWatch(_workspace(request, actor.id))
    response = render(request, "capital_watch.html", {
        "operator_page": True, "root": ROOT, "overview": watch.overview(atlas_access(actor.id, "portfolio_manager")),
        "side": capital_view_context.panel(request, actor.id, "bevakning"),
    }, check_database=False)
    response.headers.update(HEADERS)
    return response


@router.post(ROOT + "/bevakning/{action}")
async def watch_action(request: Request, action: str):
    fields = {"pausa": set(), "ateruppta": set(), "folj-upp": {"plan", "event_id"}}
    if action not in fields:
        raise HTTPException(404, "Åtgärden finns inte.")
    form = await auth_form(request, {"csrf_token", *fields[action]})
    actor = operator_action(request, form)

    def update():
        watch = CapitalWatch(_workspace(request, actor.id))
        access = atlas_access(actor.id, "operator")
        try:
            if action == "folj-upp":
                watch.complete(access, form.get("plan", ""), form.get("event_id", ""))
            else:
                watch.pause(access, paused=action == "pausa")
        except ServiceError as exc:
            raise _error(exc) from None
        return RedirectResponse(ROOT + "/bevakning", status_code=303, headers=HEADERS)

    return await run_in_threadpool(update)


@router.get(ROOT + "/uppdrag/{work_id}")
def detail(request: Request, work_id: str, analys: str | None = None, jamfor: str | None = None):
    actor = area_actor(request)
    try:
        return _page(request, actor.id, work_id=work_id, version=analys, compare=jamfor)
    except ServiceError as exc:
        raise _error(exc) from None


@router.post(ROOT + "/uppdrag")
async def start(request: Request):
    form = await auth_form(request, {"csrf_token", "question", "request_id"})
    actor = area_action(request, form)

    def start_work():
        try:
            item = _workspace(request, actor.id).start(
                form.get("question", ATLAS_QUESTION), atlas_access(actor.id, "analyst"),
                request_id=form.get("request_id", ""),
            )
        except (InvalidInputError, ConflictError) as exc:
            return _page(request, actor.id, error=str(exc), status=_error(exc).status_code, form_values=form)
        return RedirectResponse(f"{ROOT}/uppdrag/{item.id}", status_code=303, headers=HEADERS)

    return await run_in_threadpool(start_work)


def _save_analysis(workspace, work_id, form, actor_id):
    review_request = ReadRequest(scope=ATLAS_SCOPE, **{key: form.get(key) for key in ("as_of", "price_day", "version_id")})
    earnings = ScenarioEPS(**{field: form.get(field) for field in ScenarioEPS.model_fields})
    assumptions = Assumptions(instrument=ATLAS_SHARE, **earnings.model_dump(),
                              **{key: form.get(key) for key in ("comparison", "start_day", "reason")})
    thesis = Thesis(**{key: form.get(key) for key in Thesis.model_fields})
    workspace.save_analysis(work_id, form.get("revision", ""), review_request, assumptions, thesis,
                            atlas_access(actor_id, "analyst"))


@router.post(ROOT + "/uppdrag/{work_id}/agent")
async def start_agent(request: Request, work_id: str, background: BackgroundTasks):
    form = await auth_form(request, {"csrf_token", "revision"})
    actor = operator_action(request, form)
    _workspace(request, actor.id)
    access = atlas_access(actor.id, "operator")
    try:
        assignment = CapitalAssignment(workspace_path(settings(request).demo_path), service(request))
        run_id = await run_in_threadpool(assignment.claim, work_id, form.get("revision", ""), access)
    except ServiceError as exc:
        raise _error(exc) from None
    background.add_task(assignment.process, work_id, run_id, access)
    return RedirectResponse(f"{ROOT}/uppdrag/{work_id}#agentarbete", status_code=303, headers=HEADERS)


@router.post(ROOT + "/uppdrag/{work_id}/{action}")
async def change(request: Request, work_id: str, action: str):
    fields = {
        "analys": ANALYSIS_FIELDS | {"version_id"},
        "forslag": {"basis", "action", "reason", "follow_up", "follow_up_on"},
        "granskning": {"basis", "outcome", "note"},
        "ta-over": set(),
    }.get(action)
    if fields is None:
        raise HTTPException(404, "Kapitalåtgärden finns inte.")
    form = await auth_form(request, fields | {"csrf_token", "revision"})
    actor = area_action(request, form) if action == "analys" else operator_action(request, form)

    def update_work():
        workspace = _workspace(request, actor.id)
        try:
            if action == "analys":
                _save_analysis(workspace, work_id, form, actor.id)
            elif action == "forslag":
                workspace.propose(work_id, form.get("revision", ""), form.get("basis", ""),
                                  Position(**{key: form.get(key) for key in Position.model_fields}),
                                  atlas_access(actor.id, "portfolio_manager"))
            elif action == "granskning":
                workspace.review(work_id, form.get("revision", ""), form.get("basis", ""),
                                 Review(**{key: form.get(key) for key in Review.model_fields}),
                                 atlas_access(actor.id, "operator"))
            else:
                workspace.takeover(work_id, form.get("revision", ""), atlas_access(actor.id, "operator"))
        except ValidationError:
            return _page(request, actor.id, work_id=work_id, form_values=form if action != "forslag" else None,
                         position_values=form if action == "forslag" else None, status=422,
                         error="Kontrollera att alla obligatoriska fält, datum, tal och motiveringar är ifyllda.")
        except (ConflictError, InvalidInputError, BlockedError) as exc:
            return _page(request, actor.id, work_id=work_id, form_values=form if action != "forslag" else None,
                         position_values=form if action == "forslag" else None, error=str(exc), status=_error(exc).status_code)
        except ServiceError as exc:
            raise _error(exc) from None
        return RedirectResponse(f"{ROOT}/uppdrag/{work_id}#" + ("analys" if action in {"analys", "ta-over"} else "portfolj"),
                                status_code=303, headers=HEADERS)

    return await run_in_threadpool(update_work)


class ManifestTooLarge(MultiPartException):
    pass


@router.post(ROOT + "/kallpaket")
async def import_package(request: Request):
    actor = operator_actor(request)
    if settings(request).database != "demo":
        raise HTTPException(403, "Kapitalets diagnostiska arbetsyta kräver Demo.")
    check_origin(request)
    if request.headers.get("content-type", "").split(";", 1)[0].strip() != "multipart/form-data":
        raise HTTPException(415, "Använd uppladdningsformuläret för källpaket.")

    async def limited_stream():
        total = 0
        async for chunk in request.stream():
            total += len(chunk)
            if total > MAX_MANIFEST + 8192:
                raise ManifestTooLarge("Källpaketet är för stort.")
            yield chunk

    try:
        form = await MultiPartParser(request.headers, limited_stream(), max_files=1, max_fields=1,
                                     max_part_size=256).parse()
    except ManifestTooLarge:
        raise HTTPException(413, "Källpaketet är för stort.") from None
    except MultiPartException:
        raise HTTPException(400, "Källpaketets formulär kunde inte läsas.") from None
    try:
        if sorted(key for key, _ in form.multi_items()) != ["csrf_token", "manifest"]:
            raise HTTPException(400, "Formuläret kräver ett källpaket och en formulärtoken.")
        operator_action(request, form)
        file = form["manifest"]
        if not isinstance(file, UploadFile) or not file.filename:
            raise HTTPException(422, "Välj en JSON-fil för källpaketet.")
        raw = await file.read(MAX_MANIFEST + 1)
        if len(raw) > MAX_MANIFEST:
            raise HTTPException(413, "Källpaketet är för stort.")
    finally:
        await form.close()

    def publish():
        try:
            _workspace(request, actor.id).publish(raw, atlas_access(actor.id, "source_owner"))
        except ServiceError as exc:
            raise _error(exc) from None
        return RedirectResponse(f"{ROOT}#kallor", status_code=303, headers=HEADERS)

    return await run_in_threadpool(publish)
