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
from capital.lakebase_status import SOURCE, STATUS_TOOL
from services import MemoryEventLog, OperationKind, ServiceLayer
from services.errors import AccessDeniedError

TEAM = "kapital"


@dataclass(frozen=True)
class CapitalStatusTool:
    run_id: str
    counts: dict[str, int]

    def invoke(self, team, agent, run_id, parent_id, skill, data):
        if (team, agent, run_id, parent_id, skill) != (TEAM, LEAD, self.run_id, None, STATUS_TOOL):
            raise AccessDeniedError("Driftstatus kräver kapitalagentens egen läskörning.",
                                    operation=skill, actor_id=agent or "")
        return CapitalToolResult(data={"source": SOURCE, "counts": self.counts})


def explain_status(counts: dict[str, int]) -> str | None:
    run_id = "run-" + uuid4().hex[:20]
    ecosystem = Ecosystem.load()
    service = ServiceLayer(events=MemoryEventLog())
    skills = SkillRegistry.build(ecosystem, service.registry)
    request = RunRequest(
        task_id=run_id, target_team=TEAM, only_skills=(STATUS_TOOL,),
        allowed_effects=frozenset({OperationKind.READ}), result_schema="CapitalDialogueAnswer",
        goal="Läs kapitalets driftstatus i Lakebase och förklara kort vad radantalen betyder.",
        constraints=(
            "Ange Lakebase som källa och skilj saknade uppgifter från verifierade radantal på noll.",
            "Underlaget består av radantal för portföljer, innehav och affärer. Radantalen mäter registrerade "
            "rader. Kassa, NAV och orderläge kräver ett godkänt periodunderlag.",
            "Beskriv bara funktioner som är tillgängliga i det här Lakebase-uppdraget.",
        ),
    )
    result = run_assignment(
        get_client(), ecosystem, skills, service, request,
        gateways=Gateways(capital=CapitalStatusTool(run_id, counts)), run_id=run_id,
        journal=MemoryJournal(run_id=run_id, team=TEAM, agent=LEAD),
    ).result
    answer = (result.output or {}).get("result", {})
    if result.status == RunStatus.COMPLETED and answer.get("status") == "answered":
        return answer["summary"]
    return None
