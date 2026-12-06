"""Bygger kapitalets två körningar från samma varaktiga beställning."""

import logging
from collections.abc import Callable
from pathlib import Path

from agents.assignments import run_assignment
from agents.delegation import DelegationRuntime, PERSONAL_NUMBER
from agents.ecosystem import Ecosystem, Limits
from agents.gateways import Gateways
from agents.run import RunRequest, RunStatus
from agents.skills import SkillRegistry
from ai import AIClient, get_client
from capital.agent_tools import LEAD_SKILLS, SPECIALIST, SPECIALIST_SKILLS, CapitalAgentTools
from capital.gateway import CapitalAccess, ReadRequest
from capital.orders import CapitalOrders
from services import ServiceLayer
from services.errors import InvalidInputError

log = logging.getLogger(__name__)
CAPITAL_RUN_LIMITS = Limits(max_cost_usd=0.65, max_wall_seconds=180)


class CapitalAssignment:
    def __init__(self, path: Path, service: ServiceLayer, *, ai_factory: Callable[[], AIClient] = get_client):
        self.orders = CapitalOrders(path)
        self.workspace = self.orders.workspace
        self.service = service
        self.ai_factory = ai_factory

    def claim(
        self, work_id: str, expected: str, access: CapitalAccess, *,
        request: ReadRequest | None = None, run_id: str | None = None,
    ) -> str:
        item = self.workspace.open(work_id, access)
        if PERSONAL_NUMBER.search(item.question) or "@" in item.question:
            raise InvalidInputError("Ange en bolagsfråga utan personnummer eller e-postadress.")
        return self.workspace.claim_agent(
            work_id, expected, access, request=request, run_id=run_id,
        ).details["run_id"]

    def process(
        self, work_id: str, run_id: str, access: CapitalAccess, *,
        parent_run_id: str | None = None, root_run_id: str | None = None, limits: Limits | None = None,
    ) -> None:
        item = self.workspace.start_agent_worker(work_id, access, run_id)
        if item is None:
            return
        try:
            source_request = ReadRequest.model_validate(item.agent_run.details["request"])
            ai = self.ai_factory()
            ecosystem = Ecosystem.load()
            skills = SkillRegistry.build(ecosystem, self.service.registry)
            tools = CapitalAgentTools(
                self.orders, work_id, access.actor_id, run_id, source_request, parent_run_id=parent_run_id,
            )
            gateways = Gateways(capital=tools)
            request = RunRequest(
                task_id=work_id, target_team="kapital", goal=item.question, specialist_target=SPECIALIST,
                references=(source_request.version_id,), only_skills=LEAD_SKILLS, result_schema="CapitalDraftAnswer",
                parent_run_id=parent_run_id, root_run_id=root_run_id, depth=int(parent_run_id is not None),
                limits=limits or Limits(),
                constraints=("Uppdragets källor är låsta. Lämna resultatet som utkast för operatören.",),
            )
            specialist = RunRequest(
                task_id=work_id, target_team="kapital", agent=SPECIALIST, only_skills=SPECIALIST_SKILLS,
                goal="Jämför rapporterna i det låsta uppdraget och lämna en granskbar tes för portföljteamledaren.",
                references=(source_request.version_id,), result_schema="CapitalDraftAnswer",
            )
            runtime = DelegationRuntime(
                ai, ecosystem, skills, self.service, gateways=gateways, journal_dir=self.workspace.journal_dir,
                specialist_request=specialist, root_limits=CAPITAL_RUN_LIMITS.narrowed(limits or Limits()),
            )
            result = run_assignment(ai, ecosystem, skills, self.service, request, gateways=gateways,
                                    run_id=run_id, journal_dir=self.workspace.journal_dir, delegation=runtime).result
            output = result.output or {}
            ready = (result.status == RunStatus.COMPLETED and output.get("result", {}).get("status") == "prepared"
                     and output.get("evidence", {}).get("capital_draft"))
            state = "ready" if ready else result.status.value if result.status != RunStatus.COMPLETED else "needs_human"
            message = result.summary if result.status != RunStatus.COMPLETED or ready else (
                "Körningen saknar en verifierad utkastkvittens. Operatören kan ta över beredningen."
            )
        except Exception as exc:  # En redan reserverad körning får aldrig startas om automatiskt.
            log.warning("Kapitaluppdrag %s avbröts (%s)", work_id, type(exc).__name__)
            state = "reconciliation_required"
            message = "Körningen avbröts. Läs körspåret och ta över för att fortsätta."
        self.workspace.finish_agent(work_id, access, run_id, state=state, message=message)
