"""Behörighet vid plattformens webbgräns (B-062 G5 och G7) och miljönotisen (G3).

Vad varje roll når står i `web/roles.yaml`. Samma konfiguration bygger sidomenyn, så
en sida som inte syns i rollens meny nekas också av servern.
"""

from fastapi import HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response

from web.operator_auth import Role, signed_in_session
from web.roles import Roles

PUBLIC_PATHS = {"/", "/logga-in", "/logga-ut", "/_instance"}
PRIVATE = {"Cache-Control": "no-store", "Referrer-Policy": "same-origin"}
ENVIRONMENT_NAMES = {"demo": "Demo", "svc_test": "Förhandsmiljö", "lakebase": "Lakebase"}


def roles(request: Request) -> Roles:
    return request.app.state.roles


def home_for(request: Request, role: Role | None) -> str:
    return roles(request).start_for(role)


def _notice(request: Request, context: dict, status_code: int) -> Response:
    # handler läser rollerna; importeras här för att undvika en importcirkel
    from web.handler import render

    response = render(request, "notice.html", context, status_code=status_code, check_database=False)
    response.headers.update(PRIVATE)
    return response


def denied(request: Request, role: Role) -> Response:
    """En annan rolls sida: bolagets felsida med väg tillbaka, inte en textsida (G7)."""
    start = home_for(request, role)
    return _notice(request, {
        "notice_title": "Sidan hör till en annan roll",
        "notice_text": "Du är inloggad som " + roles(request).role(role).label.lower()
        + ". Sidan ingår inte i dina arbetsytor.",
        "notice_href": start, "notice_action": "Till din startsida",
    }, 403)


def unavailable(request: Request, status_code: int, detail: str) -> Response | None:
    """En sida som inte finns i vald miljö: menyn är densamma och sidan säger varför (G3).

    Rutten avgör fortfarande själv att funktionen saknas (och svarar med sin statuskod);
    här visas svaret som en notis i skalet. None om adressen inte är miljöbegränsad.
    """
    database = request.app.state.settings.database
    path = request.url.path
    area = roles(request).area_for(path)
    if area is None or not area.missing_in(database, path):
        return None
    page = area.current_page(path)
    label, environments = (
        (page.label, page.environments) if page is not None and page.environments is not None
        else (area.label, area.environments or ())
    )
    where = " och ".join(ENVIRONMENT_NAMES.get(item, item) for item in environments)
    return _notice(request, {
        "notice_title": f"{label} finns inte i {ENVIRONMENT_NAMES.get(database, database)}",
        "notice_text": f"{detail} {label} finns i {where}. Byt datakälla under miljön i menyn för att använda den.",
        "notice_href": None, "notice_action": None,
    }, status_code)


async def authorize(request: Request, call_next):
    path = request.url.path
    if path in PUBLIC_PATHS or path.startswith("/static/"):
        return await call_next(request)

    config = request.app.state.settings
    if config.portal_login:
        try:
            session = signed_in_session(request)
        except HTTPException as exc:
            if exc.status_code == 401 and request.method in {"GET", "HEAD"}:
                if request.headers.get("HX-Request"):
                    return Response(headers={**PRIVATE, "HX-Redirect": "/logga-in"})
                return RedirectResponse("/logga-in", status_code=303, headers=PRIVATE)
            return PlainTextResponse(exc.detail, status_code=exc.status_code, headers=PRIVATE)
        if not roles(request).allows(session.role, path):
            if request.method in {"GET", "HEAD"}:
                return denied(request, session.role)
            return PlainTextResponse("Åtgärden hör till en annan roll.", status_code=403, headers=PRIVATE)

    response = await call_next(request)
    if config.portal_login:
        response.headers.update(PRIVATE)
    return response
