"""Sidochatten i aktuariens vyer (projekt 12 steg 4, B-062 G12).

Sidochatten är ett vanligt samtal i aktuariedialogen. Vyns kontext följer med frågan som etiketter
som går att ta bort; servern bygger om kontexten ur vyns nyckel (web.view_context) i stället för att
lita på webbläsarens text. Sidochatten visas bara för en inloggad roll som får använda
aktuariedialogen, och bara när dialogen är ansluten i vald datamiljö.
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import HTTPException, Request

from web.operator_auth import current_session
from web.view_context import ViewContext

ROOT = "/team/aktuarie/dialog"


def console_or_none(request: Request):
    """Aktuariedialogen om den är ansluten och hör till vald datamiljö, annars None."""
    value = getattr(request.app.state, "actuarial_dialogue", None)
    if value is None:
        return None
    config = request.app.state.settings
    if ((value.environment_id is not None and value.environment_id != config.database)
            or (value.dataset_ref is not None and value.dataset_ref != config.dataset_ref)):
        return None
    return value


def usable(request: Request) -> bool:
    session = current_session(request)
    return bool(session and session.user_id and session.role is not None and console_or_none(request) is not None
                and request.app.state.roles.allows(session.role, ROOT))


def panel(request: Request, view: ViewContext, *, ident: str | None = None, dialogue: dict | None = None) -> dict[str, Any] | None:
    """Det sidochattens mall behöver: vyns kontext, samtalet om det finns och en ny beställningsnyckel."""
    if not usable(request):
        return None
    return {"view": view, "machine": view.machine(), "ident": ident or uuid4().hex, "dialogue": dialogue,
            "submission_key": uuid4().hex, "root": ROOT}


def require(request: Request):
    console = console_or_none(request)
    if console is None:
        raise HTTPException(503, "Samtalen med aktuarien är inte anslutna i den här miljön")
    return console
