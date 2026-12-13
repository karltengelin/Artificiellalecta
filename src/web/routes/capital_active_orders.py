"""Certa: beredning, beslut och simulerat avslut i kapitalets Postgres-prov."""

from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from capital import active_orders
from services.errors import AccessDeniedError, BlockedError, ConflictError, InvalidInputError, NotFoundError
from web.handler import render, settings
from web.operator_auth import Role, area_action, area_actor, operator_action, signed_in_session
from web.operator_forms import HEADERS
from web.routes.auth import auth_form

router = APIRouter()
ROOT = "/team/kapital/orderprov"


def _target(request):
    config = settings(request)
    if not config.capital_order_test:
        raise HTTPException(404, "Kapitalets orderpilot finns i Certa Test.")
    return config.capital_order_test_url


def _page(request, *, error=None, status_code=200):
    target = _target(request)
    role = signed_in_session(request).role
    try:
        with active_orders.pilot_session(target) as session:
            state = active_orders.status(session)
    except (NotFoundError, BlockedError, InvalidInputError):
        raise HTTPException(503, "Den isolerade orderjournalen är inte tillgänglig.") from None
    response = render(request, "capital_active_orders.html", state | {
        "root": ROOT, "capital_page": "orders", "statuses": active_orders.STATUS,
        "policy": active_orders.POLICY, "can_propose": role == Role.CAPITAL, "can_decide": role == Role.OPERATOR,
        "request_id": uuid4(), "error": error, "percent": lambda value: Decimal(value) * 100,
    }, status_code=status_code, check_database=False)
    response.headers.update(HEADERS)
    return response


@router.get(ROOT)
def board(request: Request):
    area_actor(request)
    return _page(request)


@router.post(ROOT)
async def prepare(request: Request):
    target = _target(request)
    form = await auth_form(request, {"csrf_token", "request_id", "day", "instrument", "side", "quantity", "reason"})
    actor = area_action(request, form)
    if signed_in_session(request).role != Role.CAPITAL:
        raise HTTPException(403, "Portföljförvaltaren bereder ordern.")

    def submit():
        try:
            with active_orders.pilot_session(target, write=True) as session:
                trade = active_orders.propose(
                    session, ident=UUID(form["request_id"]), day=date.fromisoformat(form["day"]),
                    instrument=form["instrument"], side=form["side"], quantity=int(form["quantity"]),
                    reason=form["reason"], actor=actor.id,
                )
                ident = trade.id
        except (KeyError, ValueError):
            return _page(request, error="Kontrollera datum, antal och formulärreferens.", status_code=422)
        except (BlockedError, ConflictError, InvalidInputError) as exc:
            return _page(request, error=str(exc), status_code=409)
        return RedirectResponse(f"{ROOT}#order-{ident}", status_code=303, headers=HEADERS)

    return await run_in_threadpool(submit)


@router.post(ROOT + "/{ident}/beslut")
async def decide(request: Request, ident: UUID):
    target = _target(request)
    form = await auth_form(request, {"csrf_token", "version", "action", "note"})
    actor = operator_action(request, form)

    def submit():
        if form.get("action") not in {"approved", "rejected", "executed"}:
            raise HTTPException(422, "Välj en orderåtgärd.")
        try:
            with active_orders.pilot_session(target, write=True) as session:
                active_orders.decide(
                    session, ident=ident, version=form.get("version", ""), action=form["action"],
                    note=form.get("note", ""), actor=actor.id,
                )
        except AccessDeniedError as exc:
            raise HTTPException(403, str(exc)) from None
        except NotFoundError as exc:
            raise HTTPException(404, str(exc)) from None
        except (BlockedError, ConflictError, InvalidInputError) as exc:
            return _page(request, error=str(exc), status_code=409)
        return RedirectResponse(f"{ROOT}#order-{ident}", status_code=303, headers=HEADERS)

    return await run_in_threadpool(submit)
