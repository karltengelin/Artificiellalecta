"""Kapitalets uppdragskvitto i bolagspiloten."""

from agents.capital_assignment import CapitalAssignment
from agents.delegation import CUMULATIVE
from agents.journal import JournalError, read_journal
from capital.gateway import ReadRequest
from capital.report_case import ATLAS_ASSUMPTIONS, atlas_access
from capital.workspace import CapitalWorkspace
from services.errors import BlockedError, ConflictError, NotFoundError


class CompanyCapital:
    """Länkar en bolagsbeställning till samma kapitaljournal som teamytan."""

    def __init__(self, path, service, ai_factory):
        self.path = path
        self.service = service
        self.ai_factory = ai_factory

    def workspace(self, actor):
        workspace = CapitalWorkspace(self.path)
        workspace.seed(atlas_access(actor.id, "source_owner"))
        return workspace

    def process(self, actor, item, claim, root_run, limits):
        assignment = CapitalAssignment(self.path, self.service, ai_factory=self.ai_factory)
        workspace = assignment.workspace
        reader = atlas_access(actor.id, "operator")
        request = ReadRequest.model_validate(item["inputs"]["request"])
        work = workspace.start(item["inputs"]["goal"], atlas_access(actor.id, "analyst"), request_id=item["id"])
        if work.agent_run is None:
            try:
                workspace.preview(request, ATLAS_ASSUMPTIONS, reader)
                assignment.claim(work.id, work.revision, reader, request=request, run_id=claim)
            except (BlockedError, ConflictError, NotFoundError) as exc:
                return {"status": "needs_information", "summary": str(exc)}, dict.fromkeys(CUMULATIVE.values(), 0)
            assignment.process(work.id, claim, reader, parent_run_id=item["ordered_by_run"],
                               root_run_id=root_run, limits=limits)
        work = workspace.open(work.id, reader)
        event = work.agent_run
        usage = self._usage(workspace.journal_dir, claim)
        if (event is None or event.details["run_id"] != claim
                or event.kind not in {"agent_finished", "agent_takeover"} or usage is None):
            return {"status": "reconciliation_required",
                    "summary": "Stäm av körspår och kapitaluppdrag före fortsatt arbete."}, usage
        if event.kind == "agent_takeover":
            return {"status": "needs_human", "summary": "Operatören har tagit över kapitaluppdraget."}, usage
        if event.details["state"] == "ready" and work.analysis and work.agent_position:
            return {"status": "completed", "summary": "Kapitalteamets beredning väntar på operatörens bedömning.",
                    "receipt": work.agent_position.checksum}, usage
        return {"status": event.details["state"], "summary": event.details["message"]}, usage

    @staticmethod
    def _usage(journal_dir, run):
        try:
            events, partial = read_journal(journal_dir / f"{run}.jsonl")
        except (JournalError, OSError):
            return None
        if partial or not events or events[-1]["type"] != "run_ended":
            return None
        ended = events[-1]
        return (ended.get("delegation") or {}).get("root_usage") or ended["root_usage"]

    def snapshot(self, actor, item):
        workspace = self.workspace(actor)
        access = atlas_access(actor.id, "operator")
        try:
            work = workspace.open(item["id"], access)
        except NotFoundError:
            return None
        request = ReadRequest.model_validate(item["inputs"]["request"])
        current = workspace.current_request(access)
        status = work.status(current.version_id)
        run = work.agent_run
        if run and run.kind == "agent_takeover" and work.business_event is None:
            status = "taken_over"
        if status == "agent_running" and item["status"] in {"interrupted", "reconciliation_required"}:
            status = "reconciliation_required"
        if current != request:
            status = "source_updated"
        try:
            analysis = work.analysis
            if analysis and ReadRequest.model_validate(analysis.details["reference"]["request"]) == request:
                _, reference, metrics = workspace.evidence(work.id, analysis.checksum, access)
            else:
                reference, metrics = workspace.preview(request, ATLAS_ASSUMPTIONS, access)
            view = workspace.gateway.read(request, access)
        except (BlockedError, NotFoundError) as exc:
            return {"status": status, "work_id": work.id, "request": request, "limitation": str(exc)}

        sources = {metrics["report"]["source"], metrics["prior_report"]["source"], *metrics["quote_source_origins"]}
        position = work.agent_position
        receipt = (item["result"] or {}).get("receipt")
        proposal = (position if position and analysis and position.checksum == receipt
                    and position.basis == analysis.checksum and status != "source_updated" else None)
        return {
            "status": status, "work_id": work.id, "request": request, "metrics": metrics,
            "analysis": reference.analysis_version, "sources": [view.data.sources[key].title for key in sorted(sources)],
            "proposal": proposal.details if proposal else None, "receipt": receipt,
        }
