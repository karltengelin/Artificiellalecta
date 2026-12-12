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
from capital.approved_period import PERIOD_TOOL, ApprovedPeriod
from capital.lakebase_status import SOURCE, STATUS_TOOL
from services import MemoryEventLog, OperationKind, ServiceLayer
from services.errors import AccessDeniedError

TEAM = "kapital"


@dataclass(frozen=True)
class CapitalReadTool:
    run_id: str
    skill: str
    reading: dict

    def invoke(self, team, agent, run_id, parent_id, skill, data):
        if (team, agent, run_id, parent_id, skill) != (TEAM, LEAD, self.run_id, None, self.skill):
            raise AccessDeniedError("Underlaget kräver kapitalagentens egen läskörning.",
                                    operation=skill, actor_id=agent or "")
        return CapitalToolResult(data=self.reading)


def explain_status(counts: dict[str, int]) -> str | None:
    return _explain(
        STATUS_TOOL, {"source": SOURCE, "counts": counts},
        "Läs kapitalets driftstatus i Lakebase och förklara kort vad radantalen betyder.",
        ("Ange Lakebase som källa och skilj saknade uppgifter från verifierade radantal på noll.",
         "Radantalen mäter registrerade rader. Kassa, NAV och orderläge kräver ett godkänt periodunderlag.",
         "Beskriv bara funktioner som är tillgängliga i det här Lakebase-uppdraget."),
    )


def explain_period(period: ApprovedPeriod) -> str | None:
    month, analysis = period.month, period.analysis
    reading = {
        "source": "Godkänt låst periodunderlag", "period": month.period.isoformat(),
        "cutoff": period.cutoff.date.isoformat(), "version": month.version,
        "opening_nav_sek": _amount(month.opening_nav_sek), "closing_nav_sek": _amount(month.closing_nav_sek),
        "free_cash_sek": _amount(period.cutoff.free_cash_sek),
        "settled_cash_sek": _amount(month.closing.cash_sek),
        "receivable_sek": _amount(month.closing.receivable_sek), "payable_sek": _amount(month.closing.payable_sek),
        "booked_trades": len(period.trades), "return_pct": _amount(analysis.return_pct),
        "nav_movements_sek": {key: _amount(value) for key, value in analysis.movements.items()}
        if analysis.movements is not None else None,
        "price_date": analysis.price_date.isoformat() if analysis.price_date else None,
        "allocation": [{"asset_class": row.bucket, "value_sek": _amount(row.value_sek),
                        "weight_pct": _amount(row.weight_pct)} for row in analysis.allocation]
        if analysis.allocation is not None else None,
    }
    return _explain(
        PERIOD_TOOL, reading, "Sammanfatta periodens avkastning, NAV-förändring, kassa och tillgångsvikter.",
        ("Ange perioden och använd enbart siffrorna i det godkända periodunderlaget.",
         "Skilj marknadsvärdeförändring från premier, pensionsbetalningar, skatt och handelskostnader.",
         "Vikterna gäller registrerade innehav på prisdagen. Gör inga antaganden om genomlysning, "
         "jämförelseindex, aktuella marknadsförhållanden eller matchning mot pensionsåtaganden."),
    )


def _amount(value):
    return format(value, ".2f") if value is not None else None


def _explain(skill, reading, goal, constraints) -> str | None:
    run_id = "run-" + uuid4().hex[:20]
    ecosystem = Ecosystem.load()
    service = ServiceLayer(events=MemoryEventLog())
    skills = SkillRegistry.build(ecosystem, service.registry)
    request = RunRequest(
        task_id=run_id, target_team=TEAM, only_skills=(skill,),
        allowed_effects=frozenset({OperationKind.READ}), result_schema="CapitalDialogueAnswer",
        goal=goal, constraints=constraints,
    )
    result = run_assignment(
        get_client(), ecosystem, skills, service, request,
        gateways=Gateways(capital=CapitalReadTool(run_id, skill, reading)), run_id=run_id,
        journal=MemoryJournal(run_id=run_id, team=TEAM, agent=LEAD),
    ).result
    answer = (result.output or {}).get("result", {})
    if result.status == RunStatus.COMPLETED and answer.get("status") == "answered":
        return answer["summary"]
    return None
