"""Certa: beredning, beslut och simulerat avslut i kapitalets Postgres-prov."""

from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from agents.capital_lakebase import answer_question
from agents.delegation import PERSONAL_NUMBER
from agents.errors import HarnessError
from ai import AIError

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from capital import active_orders
from capital.monitoring import ORDER_TOOL
from services.errors import AccessDeniedError, BlockedError, ConflictError, InvalidInputError, NotFoundError
from utils.checksums import canonical_hash
from web.capital_lakebase_chat import Turn
from web.handler import render, settings
from web.side_chat import LAKEBASE_CAPITAL
from web.view_context import ContextItem, ViewContext
from web.operator_auth import Role, area_action, area_actor, decision_action, may_decide, operator_action, signed_in_session
from web.operator_forms import HEADERS
from web.routes.auth import auth_form

router = APIRouter()
ROOT = "/team/kapital/orderprov"


def _target(request):
    config = settings(request)
    if not config.capital_order_test:
        raise HTTPException(404, "Kapitalets orderpilot finns i Certa Test.")
    return config.capital_order_test_url


def _order_dialogue(request, state, ident):
    dataset = settings(request).dataset_ref
    if ident is None:
        position = state["positions"]
        reading = {"date": state["day"].isoformat(), "nav_sek": str(position.nav_sek),
                   "free_cash_sek": str(position.free_cash_sek),
                   "holdings": [{"isin": item.isin, "name": item.name, "quantity": str(position.quantities[item.isin]),
                                 "value_sek": str(position.market_values_sek[item.isin])}
                                for item in state["opening"].model.instruments],
                   "tradable_shares": state["instruments"]}
        view = ViewContext("orderberedning", "Orderberedning", state["opening"].model.name, reading["date"],
                           ORDER_TOOL, (ContextItem("ordervillkor", "Portfölj och orderberedning",
                           f"Fri kassa {reading['free_cash_sek']} SEK. NAV {reading['nav_sek']} SEK."),))
        return view, (dataset, canonical_hash(reading), "orders"), reading
    order = next((order for order in state["orders"] if order.id == ident), None)
    if order is None:
        raise HTTPException(404, "Orderförslaget finns inte.")
    name = state["instruments"][order.proposal_basis["instrument"]]
    projection = order.proposal_basis["projection"]
    reading = projection | {"instrument": name, "quantity": str(order.quantity), "side": order.side,
                            "status": order.status, "price_limit": str(order.limit_price)}
    text = f"{name}, {int(order.quantity)} aktier."
    text += f" Fri kassa {projection['cash_before']} → {projection['cash_after']} SEK. Courtage {projection['cost']} SEK."
    view = ViewContext("order", "Simulerad order", name, projection["execution_day"], ORDER_TOOL,
                       (ContextItem("ordervillkor", "Ordervillkor och risk", text),))
    return view, (dataset, f"{order.id}:{order.proposal_hash}:{order.status}", "orders"), reading


def _page(request, *, error=None, status_code=200, ident=None, draft="", selected=None, preparing=False):
    target = _target(request)
    role = signed_in_session(request).role
    try:
        with active_orders.pilot_session(target) as session:
            state = active_orders.status(session)
    except (NotFoundError, BlockedError, InvalidInputError):
        raise HTTPException(503, "Den isolerade orderjournalen är inte tillgänglig.") from None
    side = None
    if ident or preparing:
        view, scope, _ = _order_dialogue(request, state, ident)
        turns = signed_in_session(request).capital_chat.history(scope)
        side = {
            "action": f"{ROOT}/{ident}/fraga" if ident else f"{ROOT}/fraga", "swap_target": "#capital-order-workspace",
            "period_checksum": scope[1], "submission_key": uuid4().hex, "view": view,
            "team": LAKEBASE_CAPITAL, "machine": view.machine(), "draft": draft,
            "selected": selected if selected is not None else ("ordervillkor",),
            "dialogue": {"turns": [
                {"instruction": turn.question, "result": {"summary": turn.answer},
                 "context": [{"label": label} for label in turn.labels]} for turn in turns
            ]} if turns else None,
        }
    response = render(request, "capital_active_orders.html", state | {
        "root": ROOT, "capital_page": "orders", "statuses": active_orders.STATUS,
        "policy": active_orders.POLICY, "can_propose": role in (Role.CAPITAL, Role.OPERATOR),
        "can_decide": may_decide(request, active_orders.APPROVE_ORDER), "can_book": role == Role.OPERATOR,
        "request_id": uuid4(), "error": error, "percent": lambda value: Decimal(value) * 100, "side": side,
        "selected_order": ident, "preparing_chat": preparing,
    }, status_code=status_code, check_database=False)
    response.headers.update(HEADERS)
    return response


@router.get(ROOT)
def board(request: Request, order: UUID | None = None, bereda: bool = False):
    area_actor(request)
    return _page(request, ident=order, preparing=bereda and order is None)


@router.post(ROOT)
async def prepare(request: Request):
    target = _target(request)
    form = await auth_form(request, {"csrf_token", "request_id", "day", "instrument", "side", "quantity", "reason"})
    actor = area_action(request, form)
    if signed_in_session(request).role not in (Role.CAPITAL, Role.OPERATOR):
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


@router.post(ROOT + "/fraga")
@router.post(ROOT + "/{ident}/fraga")
async def ask_order(request: Request, ident: UUID | None = None):
    target = _target(request)
    form = await auth_form(request, {"csrf_token", "message", "period_checksum", "submission_key", "ctx-ordervillkor"})
    area_action(request, form)
    question = form.get("message", "").strip()
    if not question or len(question) > 6000 or PERSONAL_NUMBER.search(question) or "@" in question:
        raise HTTPException(422, "Skriv en fråga på högst 6 000 tecken utan personnummer eller e-postadress.")
    try:
        submitted = UUID(hex=form["submission_key"]).hex
    except (ValueError, KeyError):
        raise HTTPException(422, "Frågereferensen saknas eller är ogiltig.") from None
    selected = ("ordervillkor",) if form.get("ctx-ordervillkor") == "1" else ()
    chat = signed_in_session(request).capital_chat

    def preview(data):
        with active_orders.pilot_session(target) as session:
            return active_orders.preview(session, **data.model_dump())

    def page(**context):
        return _page(request, ident=ident, preparing=ident is None, **context)

    def submit():
        with active_orders.pilot_session(target) as session:
            view, scope, reading = _order_dialogue(request, active_orders.status(session), ident)
        if form.get("period_checksum") != scope[1]:
            return page(draft=question, selected=selected, status_code=409,
                        error="Portfölj- eller orderunderlaget har ändrats. Granska det på nytt.")
        if not chat.lock.acquire(blocking=False):
            return page(draft=question, selected=selected, status_code=409,
                        error="Vänta på den pågående frågan.")
        try:
            turns = chat.history(scope)
            existing = next((turn for turn in turns if turn.key == submitted), None)
            if existing is not None and (existing.question != question or existing.context != selected):
                return page(status_code=409, error="Frågereferensen har redan använts.")
            if existing is None:
                history = "\n\n".join(f"Tidigare fråga: {turn.question}\nTidigare svar: {turn.answer}"
                                      for turn in turns[-6:])[-12000:]
                try:
                    context = view.selected(selected)
                    answer = answer_question(question, None, None, context=context, history=history, public_news=True,
                                             view_readings={ORDER_TOOL: reading} if selected else None,
                                             preview=preview if selected else None)
                except (AIError, HarnessError):
                    answer = None
                if not answer:
                    return page(draft=question, selected=selected, status_code=503,
                                 error="Agenten kunde inte besvara frågan just nu.")
                chat.remember(scope, Turn(submitted, question, selected, answer, request.url.path,
                                          tuple(item["label"] for item in context)))
        finally:
            chat.lock.release()
        return page(selected=selected)

    return await run_in_threadpool(submit)


@router.post(ROOT + "/{ident}/beslut")
async def decide(request: Request, ident: UUID):
    target = _target(request)
    form = await auth_form(request, {"csrf_token", "version", "action", "note"})
    action = form.get("action")
    if action not in {"approved", "rejected", "executed"}:
        raise HTTPException(422, "Välj en orderåtgärd.")
    actor = (operator_action(request, form) if action == "executed"
             else decision_action(request, form, active_orders.APPROVE_ORDER))
    role = signed_in_session(request).role

    def submit():
        try:
            with active_orders.pilot_session(target, write=True) as session:
                active_orders.decide(
                    session, ident=ident, version=form.get("version", ""), action=action,
                    note=form.get("note", ""), actor=actor.id, actor_role=role.value,
                )
        except AccessDeniedError as exc:
            raise HTTPException(403, str(exc)) from None
        except NotFoundError as exc:
            raise HTTPException(404, str(exc)) from None
        except (BlockedError, ConflictError, InvalidInputError) as exc:
            return _page(request, error=str(exc), status_code=409)
        return RedirectResponse(f"{ROOT}#order-{ident}", status_code=303, headers=HEADERS)

    return await run_in_threadpool(submit)
