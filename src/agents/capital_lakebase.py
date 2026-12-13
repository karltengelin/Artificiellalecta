"""Portföljförvaltningsagentens läsuppdrag över en avstämd statusbild."""

from dataclasses import dataclass
from uuid import uuid4

from agents.assignments import run_assignment
from agents.ecosystem import Ecosystem
from agents.gateways import Gateways
from agents.journal import MemoryJournal
from agents.run import RunRequest, RunStatus
from agents.skills import SkillRegistry
from ai import get_client
from capital.agent_tools import LEAD, CapitalToolResult
from capital.approved_period import PERIOD_TOOL, TRADE_READING_LIMIT, ApprovedPeriod
from capital.lakebase_status import SOURCE, STATUS_TOOL
from services import MemoryEventLog, OperationKind, ServiceLayer
from services.errors import AccessDeniedError

TEAM = "kapital"


@dataclass(frozen=True)
class CapitalReadTool:
    run_id: str
    readings: dict[str, dict]

    def invoke(self, team, agent, run_id, parent_id, skill, data):
        if (team, agent, run_id, parent_id) != (TEAM, LEAD, self.run_id, None) or skill not in self.readings:
            raise AccessDeniedError("Underlaget kräver kapitalagentens egen läskörning.",
                                    operation=skill, actor_id=agent or "")
        return CapitalToolResult(data=self.readings[skill])


def explain_status(counts: dict[str, int]) -> str | None:
    return _explain(
        {STATUS_TOOL: {"source": SOURCE, "counts": counts}},
        "Läs kapitalets driftstatus i Lakebase och förklara kort vad radantalen betyder.",
        ("Ange Lakebase som källa och skilj saknade uppgifter från verifierade radantal på noll.",
         "Radantalen mäter registrerade rader. Kassa, NAV och orderläge kräver ett godkänt periodunderlag.",
         "Beskriv bara funktioner som är tillgängliga i det här Lakebase-uppdraget."),
    )


def explain_period(period: ApprovedPeriod) -> str | None:
    return _explain(
        {PERIOD_TOOL: _period_reading(period, len(period.trades))},
        "Sammanfatta periodens avkastning, NAV-förändring, kassa och tillgångsvikter.",
        ("Ange perioden och använd enbart siffrorna i det godkända periodunderlaget.",
         "Skilj marknadsvärdeförändring från premier, pensionsbetalningar, skatt och handelskostnader.",
         "Vikterna gäller registrerade innehav på prisdagen. Gör inga antaganden om genomlysning, "
         "jämförelseindex, aktuella marknadsförhållanden eller matchning mot pensionsåtaganden."),
    )


def answer_question(question: str, counts: dict[str, int] | None, period: ApprovedPeriod | None,
                    *, context=(), history: str = "", view_readings=None) -> str | None:
    readings = dict(view_readings or {})
    if counts is not None:
        readings[STATUS_TOOL] = {"source": SOURCE, "counts": counts}
    if period is not None:
        trades = period.trades
        readings[PERIOD_TOOL] = _period_reading(period, len(trades)) | readings.get(PERIOD_TOOL, {}) | {
            "latest_trades": [
                {"instrument": trade.instrument, "side": "sälj" if trade.signed_quantity < 0 else "köp",
                 "date": trade.date.isoformat(), "settlement": trade.settlement.isoformat(),
                 "quantity": format(trade.quantity, "f"), "gross_sek": _amount(trade.gross_sek),
                 "price": format(trade.execution_price.price, "f"), "currency": trade.execution_price.currency,
                 "cost_sek": _amount(trade.cost)}
                for trade in trades[:TRADE_READING_LIMIT]
            ],
        }
    view = "\n\n".join(f"{item['label']}\n{item['text']}" for item in context)
    return _explain(
        readings, question,
        ("Använd de bifogade läsverktygen för att belägga svaret och ange underlag och period.",
         "Lakebases radantal är driftstatus. Portföljvärden kommer från det verifierade underlaget. "
         "En öppningsbild avser öppningen och innehåller varken periodavkastning eller periodens bokade affärer.",
         f"Listan latest_trades visar högst {TRADE_READING_LIMIT} affärer. Antalet booked_trades gäller hela perioden.",
         "Använd vald vykontext och tidigare repliker för att förstå hänvisningar i följdfrågan. "
         "Belägg uppgifter med läsverktygen. Tidigare repliker ger sammanhang.",
         "Säg vilken information som saknas när underlaget inte räcker. Uppskatta inte en ränteschock, "
         "duration eller matchning mot pensionsåtaganden från enbart fondvikter.",
         "Skilj fondandelarnas portföljvikt från enskilda bolags innehav i daterade fondrapporter. "
         "Källor som bara visas för människan är inte tillgängliga i den här körningen. "
         "Beskriv syntetiska värderingsscenarier som scenarioantaganden.",
         "Kapitalförvaltaren bereder och operatören beslutar. Uppdraget får enbart läsa underlagen."),
        background="\n\n".join(filter(None, (view, history))),
    )


def _period_reading(period: ApprovedPeriod, booked_trades: int) -> dict:
    month, analysis = period.month, period.analysis
    return {
        "source": "Avstämd öppningsbild ur kapitaljournalen" if period.opening else "Godkänt låst periodunderlag",
        "underlagstyp": "oppning" if period.opening else "periodstangning", "period": month.period.isoformat(),
        "cutoff": period.cutoff.date.isoformat(), "version": month.version,
        "opening_nav_sek": _amount(month.opening_nav_sek), "closing_nav_sek": _amount(month.closing_nav_sek),
        "free_cash_sek": _amount(period.cutoff.free_cash_sek),
        "settled_cash_sek": _amount(month.closing.cash_sek),
        "receivable_sek": _amount(month.closing.receivable_sek), "payable_sek": _amount(month.closing.payable_sek),
        "booked_trades": booked_trades,
        "return_pct": _amount(analysis.return_pct),
        "nav_movements_sek": {
            key: format(value, ".4f" if key == "rounding_sek" else ".2f")
            for key, value in analysis.movements.items()
        } if analysis.movements is not None else None,
        "price_date": analysis.price_date.isoformat() if analysis.price_date else None,
        "allocation": [{"asset_class": row.bucket, "value_sek": _amount(row.value_sek),
                        "weight_pct": _amount(row.weight_pct)} for row in analysis.allocation]
        if analysis.allocation is not None else None,
    }


def _amount(value):
    return format(value, ".2f") if value is not None else None


def _explain(readings, goal, constraints, *, background="") -> str | None:
    if not readings:
        return None
    run_id = "run-" + uuid4().hex[:20]
    ecosystem = Ecosystem.load()
    service = ServiceLayer(events=MemoryEventLog())
    skills = SkillRegistry.build(ecosystem, service.registry)
    request = RunRequest(
        task_id=run_id, target_team=TEAM, only_skills=tuple(readings),
        allowed_effects=frozenset({OperationKind.READ}), result_schema="CapitalDialogueAnswer",
        goal=goal, background=background, constraints=constraints,
    )
    result = run_assignment(
        get_client(), ecosystem, skills, service, request,
        gateways=Gateways(capital=CapitalReadTool(run_id, readings)), run_id=run_id,
        journal=MemoryJournal(run_id=run_id, team=TEAM, agent=LEAD),
    ).result
    answer = (result.output or {}).get("result", {})
    if result.status == RunStatus.COMPLETED and answer.get("status") == "answered":
        return answer["summary"]
    return None
