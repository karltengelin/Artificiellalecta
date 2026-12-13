"""Sidochatten i teamens vyer (projekt 12 steg 4–5, B-062 G12, B-063).

Sidochatten är ett vanligt samtal i teamets dialog. Vyns kontext följer med frågan som etiketter
som går att ta bort; servern bygger om kontexten ur vyns nyckel (web.view_context) i stället för att
lita på webbläsarens text. Sidochatten visas bara för en inloggad roll som får använda teamets
dialog, och bara när dialogen är ansluten i vald datamiljö.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, Request

from web.operator_auth import current_session
from web.view_context import ViewContext


@dataclass(frozen=True)
class Team:
    root: str
    state: str  # app.state-attributet med teamets dialog
    who: str
    open_label: str
    hint: str
    note: str
    working: str
    unavailable: str


TEAMS = {
    "aktuarie": Team(
        root="/team/aktuarie/dialog", state="actuarial_dialogue", who="Aktuarien", open_label="Fråga aktuarien om vyn",
        hint="Fråga om det du ser. Aktuarien får vyns innehåll som underlag och läser talen själv innan svaret.",
        note="Aktuarien ser vyns innehåll, inte mer än din roll.", working="Aktuarien läser underlaget …",
        unavailable="Samtalen med aktuarien är inte anslutna i den här miljön"),
    "forsakring": Team(
        root="/forsakring/samtal", state="handler_dialogue", who="Handläggaragenten",
        open_label="Fråga handläggaragenten om vyn",
        hint="Fråga om det du ser. Agenten får vyns innehåll som underlag och läser uppgifterna själv innan svaret.",
        note="Agenten läser bara det du valt och ändrar ingenting här.", working="Agenten läser underlaget …",
        unavailable="Samtalen med handläggaragenten är inte anslutna i den här miljön"),
    "kapital": Team(
        root="/team/kapital/samtal", state="capital_dialogue", who="Kapitalförvaltningens agent",
        open_label="Fråga portföljförvaltningsagenten om vyn",
        hint="Fråga om vyn. Du väljer om vyns etikett ska följa med frågan.",
        note="Agenten läser kapitalunderlag för Demo.", working="Portföljförvaltningsagenten läser underlaget …",
        unavailable="Kapitalförvaltarens samtal är tillgängliga i lokal Demo."),
}
LAKEBASE_CAPITAL = Team(
    root=TEAMS["kapital"].root, state="", who="Portföljförvaltningsagenten",
    open_label="Visa samtalet", hint="Fråga om kapitalöversikten eller välj ett avsnitt som kontext.",
    note="Kapitalförvaltaren och operatören fattar besluten.",
    working="Portföljförvaltningsagenten läser underlaget …", unavailable="Kapitalunderlaget är otillgängligt.",
)

#: Aktuariedialogens adress (steg 4); behålls för äldre anrop
ROOT = TEAMS["aktuarie"].root


def console_or_none(request: Request, team: str = "aktuarie"):
    """Teamets dialog om den är ansluten och hör till vald datamiljö, annars None."""
    value = getattr(request.app.state, TEAMS[team].state, None)
    if value is None:
        return None
    config = request.app.state.settings
    if ((value.environment_id is not None and value.environment_id != config.database)
            or (value.dataset_ref is not None and value.dataset_ref != config.dataset_ref)):
        return None
    return value


def usable(request: Request, team: str = "aktuarie") -> bool:
    session = current_session(request)
    return bool(session and session.user_id and session.role is not None
                and console_or_none(request, team) is not None
                and request.app.state.roles.allows(session.role, TEAMS[team].root))


def panel(request: Request, view: ViewContext, *, ident: str | None = None, dialogue: dict | None = None,
          team: str = "aktuarie") -> dict[str, Any] | None:
    """Det sidochattens mall behöver: vyns kontext, samtalet om det finns och en ny beställningsnyckel."""
    if not usable(request, team):
        return None
    config = TEAMS[team]
    return {"view": view, "machine": view.machine(), "ident": ident or uuid4().hex, "dialogue": dialogue,
            "submission_key": uuid4().hex, "root": config.root, "team": config, "team_id": team}


def require(request: Request, team: str = "aktuarie"):
    console = console_or_none(request, team)
    if console is None:
        raise HTTPException(503, TEAMS[team].unavailable)
    return console
