"""Bygg sidochattens etikett ur kapitaldialogens modellgodkända läsunderlag."""

from decimal import Decimal

from capital.agent_tools import MARKET, PORTFOLIO
from web import capital_question_suggestions, side_chat
from web.presenters import sek
from web.view_context import ContextItem, ViewContext

TEAM = "kapital"
CONTEXT_ID = "kapitalunderlag"


def describe(key, reading):
    skill, data = reading
    if skill == MARKET:
        title, subject = "Rapportanalys", "Rapportfallet i Demo"
        period = data["price_day"]
        label = "Källversion och kurstäckning"
        text = (f"Källversion {data['source_version']}. Kursdag {period}. "
                f"{data['model_source_count']} modellgodkända källor. {data['restricted_count']} begränsade källor.")
    elif skill == PORTFOLIO:
        title, subject = "Order och likvid", "Simulerad fondportfölj"
        period = data["as_of"]
        group = data.get("order_group")
        label = "Portfölj och ordergrupp" if group else "Portfölj och provdag"
        value = data["value"]
        text = (f"NAV {sek(Decimal(value['nav_sek']))}. Fri kassa {sek(Decimal(value['free_cash_sek']))}. "
                f"Köpreservation {sek(Decimal(value['reserved_cash_sek']))}.")
        if group:
            text += (f" Ordergruppen har {group['order_lines']} rader. Affärsdag {group['execution_day']}. "
                     f"Likviddag {group['settlement_day']}.")
    else:
        title, subject = "Morgonbevakning", "Kontots bevakning i Demo"
        period = data["through"] or "ingen sparad körning"
        label = "Källtäckning och uppföljning"
        text = (f"{data['archived_events']} händelser och {data['pending_events']} kvar att följa upp. "
                f"Bevakningen är {'pausad' if data['paused'] else 'aktiv'}.") if data["through"] else "Ingen sparad körning."
    return ViewContext(key, title, subject, period, skill, (ContextItem(CONTEXT_ID, label, text),))


def panel(request, actor_id, key):
    if not side_chat.usable(request, TEAM):
        return None
    console = side_chat.require(request, TEAM)
    return chat(request, actor_id, describe(key, console.sources.read(actor_id, key)))


def chat(request, actor_id, view, *, ident=None, dialogue=None):
    panel = side_chat.panel(request, view, ident=ident, dialogue=dialogue, team=TEAM)
    if panel is not None:
        panel["suggestions"] = capital_question_suggestions.demo(request, actor_id, view.key)
    return panel
