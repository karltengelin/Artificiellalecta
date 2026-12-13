"""Bygg sidochattens etikett ur kapitaldialogens modellgodkända läsunderlag."""

from decimal import Decimal

from capital.agent_tools import MARKET, PORTFOLIO
from web import capital_question_suggestions, side_chat
from capital.approved_period import PERIOD_TOOL, TRADE_READING_LIMIT
from web.presenters import number, sek
from web.view_context import ContextItem, ViewContext

TEAM = "kapital"
CONTEXT_ID = "kapitalunderlag"
LAKEBASE_LABELS = {"vardeforandring": "Värdeförändringen", "periodens-affarer": "Periodens bokade affärer"}
NAV_COMPONENTS = (
    ("premium", "Premieöverföringar", 2),
    ("price_effect_sek", "Marknadens priseffekt", 2),
    ("execution_effect_sek", "Effekt av avslutspris", 2),
    ("pension", "Pensionsutbetalningar", 2),
    ("tax", "Skattebetalningar", 2),
    ("direct_cost_sek", "Direkta handelskostnader", 2),
    ("rounding_sek", "Avrundning", 4),
)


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


def lakebase(period):
    key, title = "kapitaloversikt", "Kapitalöversikt"
    if period is None:
        return ViewContext(key, title, "Portfölj", "ej verifierad", PERIOD_TOOL, ())
    month = period.month
    items = []
    movements = period.analysis.movements
    if movements is not None:
        lines = [f"Ingående NAV {sek(month.opening_nav_sek)}. Utgående NAV {sek(month.closing_nav_sek)}."]
        lines.extend(f"{label} {sek(movements[name], decimals)}." for name, label, decimals in NAV_COMPONENTS)
        items.append(ContextItem("vardeforandring", LAKEBASE_LABELS["vardeforandring"], "\n".join(lines)))

    trades = period.trades
    lines = [f"{len(trades)} bokade affärer i perioden."]
    if len(trades) > TRADE_READING_LIMIT:
        lines.append(f"Läsverktyget visar de {TRADE_READING_LIMIT} senaste.")
    for trade in trades[:TRADE_READING_LIMIT]:
        side = "Sälj" if trade.signed_quantity < 0 else "Köp"
        lines.append(f"{trade.instrument} · {side} {number(trade.quantity)} andelar · affärsdag {trade.date} · "
                     f"likviddag {trade.settlement} · bruttobelopp {sek(trade.gross_sek)}.")
    if not period.opening:
        items.append(ContextItem("periodens-affarer", LAKEBASE_LABELS["periodens-affarer"], "\n".join(lines)))
    return ViewContext(key, title, f"{month.portfolio}, version {month.version}", period.cutoff.date.isoformat() if period.opening else month.period.isoformat()[:7],
                       PERIOD_TOOL, tuple(items))


def lakebase_bridge(period):
    movements = period.analysis.movements if period else None
    if movements is None:
        return None
    negative = min(0, *movements.values())
    positive = max(0, *movements.values())
    scale = Decimal(84) / (positive - negative) if positive != negative else Decimal(0)
    zero = Decimal(8) - negative * scale if scale else Decimal(50)
    return {
        "zero": format(zero, ".5f"),
        "rows": [
            {"label": label, "decimals": decimals, "value": movements[name],
             "left": format(zero + min(0, movements[name]) * scale, ".5f"),
             "width": format(abs(movements[name]) * scale, ".5f")}
            for name, label, decimals in NAV_COMPONENTS
        ],
    }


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
