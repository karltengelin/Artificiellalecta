"""Samtal med aktuarien: aktuariens startsida (projekt 12 steg 4, B-062 G9–G10).

Inga uppgiftsspecifika analysknappar eller modellval i formuläret. Samtalen ligger i aktuariedialogens
tabeller och listas under Senaste samtal i aktuariens meny.
"""

from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from services.errors import ServiceError
from web import side_chat, view_context
from web.operator_auth import area_action, area_actor, current_session
from web.operator_forms import HEADERS
from web.routes.actuary import page
from web.routes.auth import auth_form
from web.routes.company_dialogue import greeting

router = APIRouter()
ROOT = "/team/aktuarie/dialog"

#: Förslagen på startsidan gäller det aktuarien klarar med arbetsbänken och läsverktygen.
SUGGESTIONS = (
    ("Värderingen", "Förklara den senaste fastställda värderingen: FTA, kapital och vad som driver skillnaden."),
    ("Kapitalbufferten", "Hur ser den senaste kontrollen av kapitalbufferten E_min ut, och vad betyder bristen?"),
    ("Antagandena", "Undersök om dödlighetsantagandena är rimliga och visa underlag och osäkerhet."),
    ("Beståndet", "Hur har beståndet och premierna utvecklats det senaste året?"),
)


def workspace(request):
    if getattr(request.app.state, "actuarial_dialogue", None) is None:
        raise HTTPException(503, "Aktuariedialogen är inte ansluten. Aktivera WEB_ACTUARY_WORKSPACE och starta om webben.")
    value = side_chat.console_or_none(request)
    if value is None:
        raise HTTPException(503, "Aktuariedialogen stämmer inte med vald datamiljö")
    return value


def reader(request):
    """Samtalen läses med den inloggade rollens identitet, om rollen har aktuariens yta (B-062)."""
    return area_actor(request)


@router.get(ROOT)
def listing(request: Request):
    session = current_session(request)
    try:
        console = workspace(request)
    except HTTPException:  # startsidan visar en notis i stället för ett fel när dialogen saknas (G3)
        console = None
    items = console.listing(reader(request)) if console and session and session.user_id else []
    return page(request, "actuarial_dialogue.html", {"conversations": items, "dialogue": None,
        "available": console is not None, "greeting": greeting(), "suggestions": SUGGESTIONS,
        "conversation_id": uuid4().hex, "submission_key": uuid4().hex})


@router.get(ROOT + "/{ident}")
def detail(request: Request, ident: str):
    console, actor = workspace(request), reader(request)
    return page(request, "actuarial_dialogue.html", {"conversations": console.listing(actor),
        "dialogue": console.view(ident, actor), "conversation_id": ident, "submission_key": uuid4().hex})


@router.post(ROOT + "/{ident}")
async def submit(request: Request, ident: str, background: BackgroundTasks):
    form = await auth_form(request, {"csrf_token", "message", "submission_key"})
    actor = area_action(request, form)
    try:
        turn_id = await run_in_threadpool(workspace(request).submit, ident, form.get("message", ""),
            actor=actor, key=form.get("submission_key", ""))
    except (ValueError, ServiceError):
        raise HTTPException(409, "Meddelandet kunde inte beställas. Läs dialogen och kontrollera pågående arbete.") from None
    background.add_task(workspace(request).process, turn_id)
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)


@router.post(ROOT + "/{ident}/avbryt/{turn_id}")
async def interrupt(request: Request, ident: str, turn_id: str):
    form = await auth_form(request, {"csrf_token"})
    actor = area_action(request, form)
    await run_in_threadpool(workspace(request).interrupt, ident, turn_id, actor)
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)


@router.get(ROOT + "/{ident}/leverans/{delivery_id}/{filename}")
def delivery(request: Request, ident: str, delivery_id: str, filename: str):
    result = workspace(request).delivery(ident, delivery_id, reader(request))
    content = result["content"]
    headers = {**HEADERS, "X-Content-Type-Options": "nosniff"}
    if filename == "diagram.svg" and result["kind"] == "chart":
        headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return Response(content["svg"], media_type="image/svg+xml", headers=headers)
    if filename in {"rapport.md", "rapport.pdf"} and result["kind"] == "report":
        headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        if filename == "rapport.md":
            return Response(content["markdown"], media_type="text/markdown; charset=utf-8", headers=headers)
        from reporting import ReportMetadata, render_report
        from reporting.analysis_chart import analysis_drawing

        charts = {}
        for ref in content.get("charts", []):
            chart = workspace(request).delivery(ident, ref["id"], reader(request))
            if chart["checksum"] != ref["checksum"]:
                raise HTTPException(409, "Rapportens diagram har ändrats")
            charts[ref["id"]] = analysis_drawing(chart["content"]["svg"])

        return Response(render_report(content["markdown"], ReportMetadata(title=result["title"],
            eyebrow="AKTUARIELL ANALYS / UTKAST", header="Artificiellalecta", footer=result["checksum"]), charts=charts),
            media_type="application/pdf", headers=headers)
    if filename == "underlag.json" and result["kind"] in {"analysis", "data"}:
        import json

        headers["Content-Disposition"] = 'attachment; filename="underlag.json"'
        return Response(json.dumps(result, ensure_ascii=False), media_type="application/json", headers=headers)
    raise HTTPException(404, "Leveransformatet saknas")


# --- sidochatten i vyerna (B-062 G12) ------------------------------------------------------------------


def side_fragment(request: Request, ident: str, key: str):
    """Sidochattens del av sidan för ett samtal: tråden, och formuläret med vyns etiketter när ingen körning pågår."""
    console, actor = side_chat.require(request), reader(request)
    try:
        dialogue = console.view(ident, actor)
    except ServiceError:
        raise HTTPException(404, "Samtalet finns inte") from None
    view = view_context.rebuild(request, key)
    return page(request, "partials/side_chat.html",
                {"side": side_chat.panel(request, view, ident=ident, dialogue=dialogue)})


@router.get(ROOT + "/{ident}/vy")
def side_view(request: Request, ident: str, vy: str = ""):
    return side_fragment(request, ident, vy)


@router.post(ROOT + "/{ident}/vy")
async def side_submit(request: Request, ident: str, background: BackgroundTasks):
    form = await auth_form(request, {"csrf_token", "message", "submission_key", "vy",
                                     *(f"ctx-{item}" for item in view_context.CONTEXT_IDS)})
    actor = area_action(request, form)
    console = side_chat.require(request)
    key = form.get("vy", "")
    view = await run_in_threadpool(view_context.rebuild, request, key)
    context = view.selected([name[4:] for name, value in form.items() if name.startswith("ctx-") and value == "1"])
    try:
        turn_id = await run_in_threadpool(console.submit, ident, form.get("message", ""), actor=actor,
                                          key=form.get("submission_key", ""), context=context)
    except (ValueError, ServiceError):
        raise HTTPException(409, "Frågan kunde inte beställas. Läs samtalet och kontrollera pågående arbete.") from None
    background.add_task(console.process, turn_id)
    if request.headers.get("HX-Request") == "true":
        return await run_in_threadpool(side_fragment, request, ident, key)
    return RedirectResponse(f"{ROOT}/{ident}", status_code=303, headers=HEADERS)
