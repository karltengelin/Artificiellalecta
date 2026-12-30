"""Operatörens dialogyta mot bolagsorkestratören (projekt 12 steg 2, B-062 G9–G11).

Ett samtal är ett bolagsuppdrag i Fråga bolagets lagring (G10): frågan startar uppdraget och en
följdfråga blir en ny precisering. Ingen ny tabell och ingen ny beslutsväg: beslutskortet anropar
samma granskning som uppdragssidan (G11). Uppdragssidan under /central/fragor finns kvar för
körspår, övertagande och domänkvitton.
"""

from __future__ import annotations

import logging
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from agents.company_capabilities import APPROVE_INTERPRETATION
from agents.gateways import GatewayError
from services import Actor
from services.errors import ServiceError
from web.handler import render
from web.operator_auth import current_session, operator_action, operator_actor
from web.operator_forms import HEADERS
from web.routes.auth import auth_form
from web.routes.company_missions import BASE as MISSION_BASE
from web.routes.company_missions import REVIEW_LABELS, STATUSES, TEAM_LABELS, _error

ROOT = "/samtal"
router = APIRouter()
log = logging.getLogger(__name__)

#: Högst så många delar körs i följd efter en fråga eller ett beslut. Uppdragets egen
#: körbudget (MAX_RUNS och rotbudgeten) gäller som förut; här stannar bara den automatiska följden.
AUTO_SEGMENTS = 8
#: Lägen där bolaget arbetar och sidan frågar efter nytt läge var tredje sekund (G10).
WORKING = {"queued", "running"}
CAPABILITIES = {"interpret_rule": "Regeltolkning", "estimate_premium_effect": "Premieeffekt",
                "analyze_capital_report": "Rapport och portfölj", "answer_actuarial_question": "Aktuariell fråga",
                "answer_open_task": "Öppet uppdrag"}

#: Förslagen på startsidan gäller det orkestratorn klarar i dag: regler, villkor och
#: regeländringar (DESIGNSTOPP §3 steg 2). Lägesfrågor och rapporter kommer med steg 3.
SUGGESTIONS = (
    ("Villkoren", "Vad gäller för fribrev enligt försäkringsvillkoren?"),
    ("Bolagets läge", "Hur ser beståndet och de inbetalda premierna ut den senaste månaden?"),
    ("Tolkningar", "Vilka tolkningar finns av reglerna om premiebefrielse?"),
    ("Regeländring", "Utred källan K-SIM-PARAM-2027 och visa premieeffekten om den behövs för beslutet."),
)


def pilot_or_none(request: Request):
    return getattr(request.app.state, "company_missions", None)


def workspace(request: Request):
    pilot = pilot_or_none(request)
    if pilot is None:
        raise HTTPException(404, "Samtalen med bolaget finns i Demo.")
    return pilot


def greeting(now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    return "God morgon" if 5 <= hour < 10 else "God kväll" if hour >= 18 or hour < 5 else "Hej"


def advance(pilot, ident: str, actor: Actor, segments: int = AUTO_SEGMENTS) -> None:
    """Kör köade delar i följd tills uppdraget väntar på något annat än en körning.

    Stannar vid beslut, domänsteg, avbrott och budgetstopp. Två samtidiga anrop krockar i
    uppdragets versionskontroll, och det som förlorar slutar utan att ändra något.
    """
    for _ in range(segments):
        try:
            row = pilot.store.get(ident, actor)
            state = row["state"]
            if state["status"] != "queued" or state["claim"]:
                return
            pilot.process(ident, actor, row["revision"])
        except (ServiceError, GatewayError):
            return
        except Exception:  # processen har redan sparat stoppet; bakgrunden får inte krascha webben
            log.exception("Samtalet %s stoppades i bakgrunden", ident)
            return


def turns(state: dict) -> list[dict]:
    """Samtalet som frågor och svar: varje precisering är en fråga, svaren hör till sin precisering."""
    items = list(state["assignments"].values())
    result = []
    for number, brief in enumerate(state["briefs"], start=1):
        result.append({
            "number": number,
            "question": brief["goal"],
            "answers": [m["answer"] for m in state["messages"] if m["brief"] == number],
            "assignments": [i for i in items if i["brief"] == number],
        })
    return result


def decision_card(state: dict) -> dict | None:
    """Beslutskortet (G11): samma granskning som uppdragssidan, med underlag och effekt."""
    if state["status"] != "waiting_review" or not state["reviews"]:
        return None
    review = state["reviews"][0]
    items = {item["id"]: item for item in state["assignments"].values()}
    basis = items.get(review["basis"])
    effect = items.get(review.get("effect")) if review.get("effect") else None
    output = ((basis or {}).get("result") or {}).get("output") or {}
    estimate = ((((effect or {}).get("result") or {}).get("output") or {}).get("evidence") or {}).get("estimate")
    return {
        "review": review,
        "label": REVIEW_LABELS.get(review["kind"], review["kind"]),
        "basis": basis,
        "summary": ((basis or {}).get("result") or {}).get("summary"),
        "sources": (output.get("evidence") or {}).get("sources", []),
        "estimate": estimate,
        "inline": review["kind"] == APPROVE_INTERPRETATION,
    }


def cost(state: dict) -> float:
    return sum((run["usage"] or {}).get("cost_usd", 0) for run in state["runs"] if run["status"] != "interrupted")


@router.get(ROOT)
def start_page(request: Request):
    pilot = pilot_or_none(request)
    session = current_session(request)
    operator = session.operator_id if session else None
    waiting = 0
    if pilot is not None and operator:
        waiting = sum(row["state"]["status"] == "waiting_review" for row in pilot.store.list(Actor.human(operator)))
    response = render(request, "company_dialogue.html", {
        "operator_page": True, "dialogue": None, "available": pilot is not None,
        "enabled": pilot is not None and pilot.ai is not None, "new_key": uuid4().hex,
        "greeting": greeting(), "suggestions": SUGGESTIONS, "waiting_missions": waiting,
    })
    response.headers.update(HEADERS)
    return response


@router.post(ROOT)
async def ask(request: Request, background: BackgroundTasks):
    form = await auth_form(request, {"csrf_token", "key", "goal"})
    actor = operator_action(request, form)
    pilot = workspace(request)
    try:
        row = await run_in_threadpool(pilot.start, form.get("key", ""), actor, form.get("goal", ""))
    except (ServiceError, GatewayError) as exc:
        raise _error(exc) from None
    background.add_task(advance, pilot, row["id"], actor)
    return RedirectResponse(f"{ROOT}/{row['id']}", status_code=303, headers=HEADERS)


@router.get(ROOT + "/{ident}")
def conversation(request: Request, ident: str):
    actor = operator_actor(request)
    pilot = workspace(request)
    try:
        row = pilot.store.get(ident, actor)
    except ServiceError as exc:
        raise _error(exc) from None
    state = row["state"]
    response = render(request, "company_dialogue.html", {
        "operator_page": True, "dialogue": row, "state": state, "turns": turns(state),
        "card": decision_card(state), "working": state["status"] in WORKING,
        "can_follow": pilot.ai is not None and not state["external"]
        and state["status"] not in {"running", "reconciliation_required", "taken_over", "queued"},
        "enabled": pilot.ai is not None, "follow_key": uuid4().hex, "known_cost": cost(state),
        "runs": len(state["runs"]), "statuses": STATUSES, "teams": TEAM_LABELS, "capabilities": CAPABILITIES,
        "review_labels": REVIEW_LABELS,
        "mission_url": f"{MISSION_BASE}/{ident}",
        "teams_used": [TEAM_LABELS.get(team, team) for team in dict.fromkeys(
            item["team"] for item in state["assignments"].values())],
    })
    response.headers.update(HEADERS)
    return response


def documents_of(state) -> list[dict]:
    """Dokumentkvitton som harness godtog i samtalets svar (B-062 G14)."""
    return [doc for message in state["messages"] if message["answer"].get("output")
            for doc in message["answer"]["output"]["evidence"].get("documents", ())]


@router.get(ROOT + "/{ident}/dokument/{run_id}/{name}")
def document(request: Request, ident: str, run_id: str, name: str):
    """Rapport eller presentation som PDF, flödesbild som SVG – ritad ur den sparade källan."""
    actor = operator_actor(request)
    pilot = workspace(request)
    try:
        state = pilot.store.get(ident, actor)["state"]
    except ServiceError as exc:
        raise _error(exc) from None
    receipt = next((d for d in documents_of(state) if d["run_id"] == run_id and d["name"] == name), None)
    if receipt is None:
        raise HTTPException(404, "Dokumentet finns inte i samtalet")
    try:
        saved, _ = pilot.gateways.documents.read(receipt["team"], run_id, name)
        if saved.sha256 != receipt["sha256"]:
            raise HTTPException(409, "Dokumentet har ändrats sedan svaret")
        content, media_type, filename = pilot.gateways.documents.render(receipt["team"], run_id, name)
    except GatewayError as exc:
        raise HTTPException(404 if exc.code == "not_found" else 409, str(exc)) from None
    disposition = "inline" if media_type == "image/svg+xml" else "attachment"
    return Response(content, media_type=media_type, headers={
        **HEADERS, "Content-Disposition": f'{disposition}; filename="{filename}"', "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff"})


@router.post(ROOT + "/{ident}")
async def follow_up(request: Request, ident: str, background: BackgroundTasks):
    form = await auth_form(request, {"csrf_token", "revision", "key", "goal"})
    actor = operator_action(request, form)
    pilot = workspace(request)
    try:
        revision = int(form.get("revision", ""))
    except ValueError:
        raise HTTPException(422, "Samtalets version saknas") from None
    try:
        await run_in_threadpool(pilot.follow_up, ident, actor, revision, form.get("key", ""), form.get("goal", ""))
    except (ServiceError, GatewayError) as exc:
        raise _error(exc) from None
    background.add_task(advance, pilot, ident, actor)
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)


@router.post(ROOT + "/{ident}/beslut")
async def decide(request: Request, ident: str, background: BackgroundTasks):
    """Beslutskortet: samma `review` som uppdragssidans granskning, med operatörens session och formulärskydd."""
    form = await auth_form(request, {"csrf_token", "revision", "seen", "verdict", "note"})
    actor = operator_action(request, form)
    pilot = workspace(request)
    try:
        revision = int(form.get("revision", ""))
    except ValueError:
        raise HTTPException(422, "Samtalets version saknas") from None
    try:
        await run_in_threadpool(pilot.review, ident, actor, revision, form.get("seen", ""),
                                form.get("verdict", ""), form)
    except (ServiceError, GatewayError) as exc:
        raise _error(exc) from None
    background.add_task(advance, pilot, ident, actor)
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)
