"""Gemensamt för sidorna: tjänstelagret, handläggarens kontext, CSRF och mallrendering.

Allt som rör data går genom `ServiceLayer`: läsoperationer med `read()`,
ändringar med `ServiceLayer.execute/approve/reject` i respektive sida. Aktören
är den inloggade användaren när plattformens inloggningskrav gäller.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from services import Actor, OperationContext, ServiceLayer
from web import presenters
from web.config import SWITCHABLE_DATABASES, WebSettings
from web.operator_auth import (
    Role,
    check_session_csrf,
    current_session,
    signed_in_session,
)

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"

templates = Jinja2Templates(directory=TEMPLATES_DIR)
templates.env.filters.update(
    sek=presenters.sek,
    number=presenters.number,
    iso_date=presenters.iso_date,
    month=presenters.month,
    pnr=presenters.personal_id,
    label=presenters.label,
    pretty_json=lambda value: json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True),
)
templates.env.globals["field_names"] = presenters.FIELD_NAMES


def static_version() -> str:
    """Kort innehållshash för CSS och JavaScript, så att ändringar hämtas direkt."""
    digest = hashlib.sha256()
    for path in sorted(p for p in STATIC_DIR.iterdir() if p.suffix in {".css", ".js", ".mjs"}):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:12]


templates.env.globals["static_version"] = static_version()


def service(request: Request) -> ServiceLayer:
    return request.app.state.service


def settings(request: Request) -> WebSettings:
    return request.app.state.settings


def handler_ctx(request: Request, reason: str | None = None, case_id: str | None = None) -> OperationContext:
    """Handläggaren som aktör – samma spår i händelseloggen som agenter och skript.

    case_id: ärendet ändringen görs i (Fas 5), så att den syns i ärendets historik.
    """
    config = settings(request)
    user_id = signed_in_session(request).user_id if config.portal_login else config.handler_id
    return OperationContext(actor=Actor.human(user_id), reason=reason, case_id=case_id)


def handler_approval_scope(request: Request) -> tuple[str, ...] | None:
    """Godkännandeoperationerna rollen får se och besluta om i kön (roles.yaml); None betyder alla."""
    if settings(request).portal_login:
        return request.app.state.roles.decision_scope(signed_in_session(request).role)
    return None


RECENT_CONVERSATIONS = 8


def recent_conversations(request: Request, session, dialog=None) -> tuple[dict[str, Any], ...]:
    """Rollens senaste samtal i menyn ur dialogytans egen lagring (B-062 G10).

    Operatörens samtal är bolagsorkestratörens uppdrag, aktuariens ligger i aktuariedialogens tabeller
    och handläggarens i den gemensamma samtalsmodellen (B-063 H7).
    """
    if dialog is not None and dialog.id == "aktuarie_samtal":
        return _actuarial_conversations(request, session)
    if dialog is not None and dialog.id == "forsakring_samtal":
        return _actuarial_conversations(request, session, "handler_dialogue")
    if dialog is not None and dialog.id == "kapital_samtal":
        return _actuarial_conversations(request, session, "capital_dialogue")
    pilot = getattr(request.app.state, "company_missions", None)
    if pilot is None or session is None or session.operator_id is None:
        return ()
    try:
        rows = pilot.store.list(Actor.human(session.operator_id))[:RECENT_CONVERSATIONS]
    except Exception:  # noqa: BLE001 – menyn ska visas även om uppdragslagret inte svarar
        return ()
    return tuple({"id": row["id"], "title": row["state"]["briefs"][0]["goal"],
                  "waiting": row["state"]["status"] == "waiting_review"} for row in rows)


def _actuarial_conversations(request: Request, session, state: str = "actuarial_dialogue") -> tuple[dict[str, Any], ...]:
    """Ett teams samtal i den valda datamiljön (aktuariens eller handläggarens); inga om dialogen hör till en
    annan miljö."""
    console = getattr(request.app.state, state, None)
    config = settings(request)
    if console is None or session is None or not session.user_id or (
            console.environment_id is not None and console.environment_id != config.database) or (
            console.dataset_ref is not None and console.dataset_ref != config.dataset_ref):
        return ()
    try:
        rows = console.listing(Actor.human(session.user_id))[:RECENT_CONVERSATIONS]
    except Exception:  # noqa: BLE001 – menyn ska visas även om dialogens lagring inte svarar
        return ()
    return tuple({"id": row["id"], "title": row["title"], "waiting": False} for row in rows)


def shell(request: Request, session) -> dict[str, Any]:
    """Skalets meny och konto ur rollkonfigurationen (B-062 G1–G3)."""
    roles = request.app.state.roles
    config = settings(request)
    role = session.role if session and session.user_id else None
    if config.portal_login and role is None:
        areas = ()
    else:
        role = role or Role.OPERATOR  # äldre start utan plattformsinloggning: allt syns, som tidigare
        areas = roles.areas_for(role)
    path = request.url.path
    # Äldre start utan inloggning: försäkringsytans sökning ligger på "/".
    menu_path = "/sok" if path == "/" and not config.portal_login else path
    current = roles.area_for(menu_path)
    area_user = session.user_id if session and session.user_id and role and roles.allows(role, path) else None
    dialog = roles.dialog_for(role)
    return {
        "menu_areas": areas,
        "menu_dialog": dialog,
        "recent_conversations": recent_conversations(request, session, dialog) if dialog else (),
        "menu_path": menu_path,
        "current_area": current,
        "web_role": roles.role(role) if role else None,
        "web_home": roles.start_for(role) if role else "/",
        "area_user": area_user,
        "area_csrf": session.csrf_token if area_user else None,
        "may_decide": lambda decision: bool(area_user) and roles.may_decide(role, decision),
    }


def read(request: Request, operation: str, data: dict[str, Any]) -> BaseModel:
    """En läsoperation (synkront – anropas från sidor som körs i trådpoolen)."""
    if operation in {"list_approval_requests", "count_approval_requests"}:
        scope = handler_approval_scope(request)
        if scope is not None:
            data = {**data, "operations": scope}
    return service(request).execute(operation, handler_ctx(request), data).output


async def read_async(request: Request, operation: str, data: dict[str, Any]) -> BaseModel:
    return await run_in_threadpool(read, request, operation, data)


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def check_csrf(request: Request, form: Any) -> None:
    """Skrivformulär använder den verifierade sessionens token i plattformen."""
    if settings(request).portal_login:
        signed_in_session(request)
        check_session_csrf(request, form)
        return
    token = form.get("csrf_token", "")
    if not secrets.compare_digest(str(token), request.app.state.csrf_token):
        raise HTTPException(status_code=403, detail="Ogiltig eller saknad formulärtoken – ladda om sidan")


def render(
    request: Request, template: str, context: dict[str, Any] | None = None, status_code: int = 200,
    *, push_url: str | None = None, check_database: bool = True,
):
    """push_url: adressen HTMX lägger i historiken – en sida som går att ladda om, inte formulärets POST-adress."""
    pending = pending_approvals(request) if check_database else None
    session = current_session(request)
    user_id = session.user_id if session else None
    session_csrf = session.csrf_token if user_id else None
    config = settings(request)
    base = {
        "settings": config,
        "csrf_token": session_csrf if config.portal_login else request.app.state.csrf_token,
        "rules": service(request).rules,
        "pending_approvals": pending,
        "database_available": not check_database or pending is not None,
        "environment_choices": SWITCHABLE_DATABASES,
        "operator_auth_enabled": request.app.state.operator_auth.enabled,
        "development_available": getattr(request.app.state, "change_requests", None) is not None,
        "web_user": user_id,
        "web_csrf": session_csrf,
        "handler_user": user_id if config.portal_login else config.handler_id,
        "operator_user": session.operator_id if session else None,
        "operator_csrf": session_csrf if session and session.operator_id else None,
        "page_referrer_policy": "same-origin" if user_id else "no-referrer",
        **shell(request, session),
    }
    response = templates.TemplateResponse(request, template, {**base, **(context or {})}, status_code=status_code)
    response.headers["Referrer-Policy"] = base["page_referrer_policy"]
    if push_url:
        response.headers["HX-Push-Url"] = push_url
    return response


def pending_approvals(request: Request) -> int | None:
    """Antal väntande förslag i menyn (count_approval_requests – inga personuppgifter, loggas inte)."""
    try:
        return read(request, "count_approval_requests", {}).pending
    except Exception:  # noqa: BLE001 – menyn ska visas även om databasen inte svarar
        return None


def render_error(
    request: Request, exc: Exception, template: str = "error.html", context: dict | None = None, *, write: bool = False
):
    error = presenters.describe_error(exc, service(request).rules, write=write)
    return render(request, template, {"error": error, **(context or {})}, status_code=error.status_code)
