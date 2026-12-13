"""Kapitalförvaltningens orderförslag och operatörens beslut i lokal demo."""

from datetime import date, time, timedelta
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from capital.order_risk import FIRST_DAY, LAST_DAY, POLICY, known_at
from capital.orders import CapitalOrders, OrderCorrection, OrderDecision, OrderRequest
from capital.report_case import atlas_access
from services.errors import BlockedError, ConflictError, InvalidInputError, ServiceError
from utils.bank_calendar import next_bank_day
from web import capital_view_context
from web.handler import render, settings
from web.operator_auth import area_action, area_actor, operator_action
from web.operator_forms import HEADERS
from web.routes.auth import auth_form
from web.routes import capital_active_orders, capital_monitoring
from web.routes.capital import _error, workspace_path

router = APIRouter()
router.include_router(capital_active_orders.router)
router.include_router(capital_monitoring.router)
ROOT = "/team/kapital/order"
NAMES = {"TEST-RANTA": "Syntetisk räntefond", "TEST-GLOBAL": "Syntetisk global aktiefond",
         "TEST-SVERIGE": "Syntetisk svensk aktiefond"}
STATE = {"proposed": "Väntar på beslut", "approved": "Godkänd", "rejected": "Avslagen",
         "cancelled": "Återkallad", "executed": "Bokad", "corrected": "Rättad"}


def _book(request: Request) -> CapitalOrders:
    config = settings(request)
    if config.database != "demo":
        raise HTTPException(403, "Den diagnostiska orderjournalen kräver Demo.")
    return CapitalOrders(workspace_path(config.demo_path))


def _page(request: Request, actor_id: str, *, group_id=None, day=None, linked=None, replacement=None, error=None,
          status=200, values=None):
    service = _book(request)
    access = atlas_access(actor_id, "portfolio_manager")
    state = service.view(access, group_id, cutoff=known_at(day) if day else None)
    if linked:
        work = service.workspace.open(linked, access)
        review = work.business_event
        if not work.analysis or not review or review.kind != "review" or review.details.get("outcome") != "approved":
            raise BlockedError("Länkat rapportuppdrag behöver en godkänd analys och granskning.")
        if work.agent_position and work.agent_position.basis == work.analysis.checksum and not replacement:
            draft = work.agent_position.details
            order = draft.get("order")
            if order and work.proposal and all(work.proposal.details.get(key) == draft[key]
                                                for key in ("action", "reason", "follow_up", "follow_up_on")):
                values = values or order["request"]
    if replacement and service.view(access, replacement)["group"].status != "corrected":
        raise BlockedError("En ombokning kräver en journalförd rättelse.")
    current = service.view(access)["cutoff"]
    default_day = current.date() if current.time() <= time(17) else next_bank_day(current.date() + timedelta(days=1))
    view_key = "order"
    if group_id or day:
        view_key += ":" + (group_id or "lista")
    if day:
        view_key += ":" + day.isoformat()
    response = render(request, "capital_orders.html", state | {
        "operator_page": True, "root": ROOT, "policy": POLICY, "instruments": NAMES, "statuses": STATE,
        "linked": linked, "replacement": replacement, "day": day, "first_day": FIRST_DAY, "last_day": LAST_DAY, "default_day": default_day,
        "error": error, "values": values or {}, "rebalance_key": uuid4().hex, "manual_key": uuid4().hex,
        "side": capital_view_context.panel(request, actor_id, view_key),
    }, status_code=status, check_database=False)
    response.headers.update(HEADERS)
    return response


@router.get(ROOT)
def board(request: Request, dag: date | None = None, uppdrag: str | None = None, ersatter: str | None = None):
    actor = area_actor(request)
    if settings(request).capital_order_test:
        return RedirectResponse(capital_active_orders.ROOT, status_code=303, headers=HEADERS)
    if settings(request).database == "lakebase":
        target = "/team/kapital#periodens-affarer"
        if request.headers.get("HX-Request") == "true":
            return Response(status_code=204, headers=HEADERS | {"HX-Redirect": target})
        return RedirectResponse(target, status_code=303, headers=HEADERS)
    try:
        return _page(request, actor.id, day=dag, linked=uppdrag, replacement=ersatter)
    except ServiceError as exc:
        raise _error(exc) from None


@router.get(ROOT + "/{group_id}")
def detail(request: Request, group_id: str, dag: date | None = None):
    actor = area_actor(request)
    try:
        return _page(request, actor.id, group_id=group_id, day=dag)
    except ServiceError as exc:
        raise _error(exc) from None


@router.post(ROOT)
async def prepare(request: Request):
    form = await auth_form(request, {"csrf_token", "request_id", "day", "mode", "reason",
                                     "instrument", "side", "quantity", "work_id", "replaces", "risk_reducing"})
    actor = area_action(request, form)

    def submit():
        service = _book(request)
        basis = {key: form[key] for key in ("request_id", "day", "mode", "reason") if key in form}
        basis.update({key: form[key] for key in ("instrument", "side", "quantity", "work_id", "replaces") if form.get(key)})
        basis["risk_reducing"] = form.get("risk_reducing") == "true"
        try:
            event = service.propose(OrderRequest(**basis), atlas_access(actor.id, "portfolio_manager"))
        except ValidationError:
            return _page(request, actor.id, status=422, values=form,
                         error="Kontrollera affärsunderlag, datum, kvantitet och motivering.")
        except (BlockedError, ConflictError, InvalidInputError) as exc:
            return _page(request, actor.id, status=_error(exc).status_code, values=form, error=str(exc))
        except ServiceError as exc:
            raise _error(exc) from None
        return RedirectResponse(f"{ROOT}/{event.checksum}", status_code=303, headers=HEADERS)

    return await run_in_threadpool(submit)


@router.post(ROOT + "/{group_id}/{action}")
async def process(request: Request, group_id: str, action: str):
    fields = {
        "beslut": {"outcome", "note"}, "avslut": {"approval"}, "aterkalla": {"note"},
        "ratta": {"execution", "day", "reason"},
    }.get(action)
    if fields is None:
        raise HTTPException(404, "Orderåtgärden finns inte.")
    form = await auth_form(request, fields | {"csrf_token", "basis"})
    actor = operator_action(request, form)

    def submit():
        service = _book(request)
        access = atlas_access(actor.id, "operator")
        try:
            if form.get("basis") != group_id:
                raise ConflictError("Formuläret gäller en annan orderversion.")
            if action == "beslut":
                service.decide(OrderDecision(proposal_id=group_id, outcome=form.get("outcome"), note=form.get("note")),
                               access)
            elif action == "avslut":
                group = service.view(access, group_id)["group"]
                if len(group.events) < 2 or form.get("approval") != group.events[1].checksum:
                    raise ConflictError("Avslutet kräver kvittensen för exakt den granskade ordergruppen.")
                cutoff = known_at(date.fromisoformat(group.proposal["terms"]["execution_date"]))
                service.execute(group_id, cutoff, access)
            elif action == "aterkalla":
                service.cancel(group_id, form.get("note", ""), access)
            else:
                service.correct(group_id, OrderCorrection(execution_id=form.get("execution"), day=form.get("day"),
                                                          reason=form.get("reason")), access)
        except ValidationError:
            return _page(request, actor.id, group_id=group_id, status=422, values=form,
                         error="Kontrollera att datum och motivering är ifyllda.")
        except (BlockedError, ConflictError, InvalidInputError) as exc:
            return _page(request, actor.id, group_id=group_id, status=_error(exc).status_code,
                         values=form, error=str(exc))
        except ServiceError as exc:
            raise _error(exc) from None
        return RedirectResponse(f"{ROOT}/{group_id}", status_code=303, headers=HEADERS)

    return await run_in_threadpool(submit)
