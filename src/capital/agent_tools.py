"""Domänverktyg för en avgränsad körning i kapitalets rapportuppdrag."""

from dataclasses import replace
from datetime import date
from typing import Literal
from uuid import uuid4

from capital.analysis import AnalysisReference, analyze, model_market_values, pe_sensitivity
from capital.gateway import ReadRequest
from capital.orders import CapitalOrders, OrderRequest, _jsonable
from capital.report_case import ATLAS_ASSUMPTIONS, atlas_access, forecast_for
from capital.sources import Digest, Record
from capital.workspace import Narrative, Position, Thesis
from services.errors import AccessDeniedError, BlockedError

LEAD = "portfolio_manager_agent"
SPECIALIST = "equity_analyst_agent"
MARKET = "read_capital_market"
ANALYZE = "calculate_equity_analysis"
THESIS = "save_equity_draft"
PORTFOLIO = "read_capital_portfolio"
POSITION = "save_portfolio_draft"
DELEGATE = "delegate_to_specialist"
LEAD_TOOLS = (MARKET, PORTFOLIO, POSITION)
LEAD_SKILLS = (*LEAD_TOOLS, DELEGATE)
SPECIALIST_SKILLS = (MARKET, ANALYZE, THESIS)


class Empty(Record):
    pass


class EquityDraft(Thesis):
    analysis_version: Digest


class OrderIdea(Record):
    day: date
    mode: Literal["rebalance", "manual"]
    reason: Narrative
    instrument: str | None = None
    side: Literal["buy", "sell"] | None = None
    quantity: str | None = None


class PortfolioDraft(Position):
    analysis_id: Digest
    order: OrderIdea | None = None


class CapitalToolResult(Record):
    data: dict
    draft_ref: Digest | None = None


class CapitalAgentTools:
    def __init__(self, orders: CapitalOrders, work_id: str, owner: str, run_id: str, request: ReadRequest,
                 *, parent_run_id: str | None = None):
        self.orders = orders
        self.workspace = orders.workspace
        self.work_id = work_id
        self.owner = owner
        self.run_id = run_id
        self.request = request
        self.parent_run_id = parent_run_id
        self._calculations: dict[str, AnalysisReference] = {}
        self._portfolio_read: str | None = None

    def invoke(self, team: str, agent: str | None, run_id: str, parent_id: str | None, skill: str,
               data: Record) -> CapitalToolResult:
        is_lead = agent == LEAD and run_id == self.run_id and parent_id == self.parent_run_id and skill in LEAD_TOOLS
        is_child = agent == SPECIALIST and run_id != self.run_id and parent_id == self.run_id and skill in SPECIALIST_SKILLS
        if team != "kapital" or not (is_lead or is_child):
            raise AccessDeniedError("Verktyget kräver kapitaluppdragets egen köridentitet.",
                                    operation=skill, actor_id=agent or "")
        item = self.workspace.agent_item(self.work_id, self.owner, self.run_id)
        role = "portfolio_pod" if is_lead else "analyst_pod"
        access = replace(atlas_access(agent, role), actor_type="agent", uses=frozenset({"model"}))
        if skill == MARKET:
            return CapitalToolResult(data=self.workspace.gateway.model_coverage(self.request, access))
        if skill == ANALYZE:
            try:
                reference, result = analyze(self.workspace.gateway, self.request, ATLAS_ASSUMPTIONS, access, use="model")
            except AccessDeniedError:
                metrics = model_market_values(self.workspace.gateway, self.request, ATLAS_ASSUMPTIONS, access)
                return CapitalToolResult(data={
                    "status": "market_only", "source_version": self.request.version_id, "metrics": _jsonable(metrics),
                    "price_sensitivity": _jsonable(pe_sensitivity(metrics["close_sek"], ATLAS_ASSUMPTIONS)),
                    "reason": "Rapportanalysen kräver källor som får användas av modellen. Lämna needs_human.",
                })
            self._calculations[run_id] = reference
            view = self.workspace.gateway.read(reference.request, access, use="model")
            prior = forecast_for(date.fromisoformat(result["report"]["period_end"]), reference.request)
            numbers = {key: value for key, value in result.items()
                       if key not in {"snapshot", "historical_fund_exposures", "current_exposure_status"}}
            sources = {key: source.model_dump(mode="json") for key, source in view.data.sources.items()
                       if key in {result["report"]["source"], result["prior_report"]["source"],
                                  *result["quote_source_origins"]}}
            return CapitalToolResult(data={"reference": reference.model_dump(mode="json"), "metrics": _jsonable(numbers),
                                           "price_sensitivity": _jsonable(pe_sensitivity(result["close_sek"], reference.assumptions)),
                                           "sources": sources, "prior_forecast": prior.model_dump(mode="json") if prior else None})
        if skill == THESIS:
            reference = self._calculations.get(run_id)
            if reference is None or reference.analysis_version != data.analysis_version:
                raise BlockedError("Spara en tes först efter en beräkning på uppdragets låsta underlag.")
            thesis = Thesis.model_validate(data.model_dump(exclude={"analysis_version"}))
            event = self.workspace.save_agent_thesis(self.work_id, self.owner, self.run_id, run_id,
                                                    reference, thesis, access)
            return CapitalToolResult(data={"analysis_id": event.checksum}, draft_ref=event.checksum)
        if skill == PORTFOLIO:
            portfolio = self.orders.agent_portfolio(access)
            if item.analysis:
                reference = item.analysis.details["reference"]
                report_portfolio = self.workspace.gateway.model_portfolio(self.request, access, ATLAS_ASSUMPTIONS.instrument)
                portfolio["report_analysis"] = {"id": item.analysis.checksum, "reference": reference,
                                                "thesis": item.analysis.details["thesis"],
                                                **report_portfolio}
                self._portfolio_read = item.analysis.checksum
            return CapitalToolResult(data=portfolio)
        if self._portfolio_read != data.analysis_id:
            raise BlockedError("Läs portföljpåverkan efter specialistens analys innan du sparar ett ställningstagande.")
        position = Position.model_validate(data.model_dump(exclude={"analysis_id", "order"}))
        order = None
        if data.order:
            if position.action != "watch":
                raise BlockedError("Använd bevaka om ett orderutkast ska lämnas för vidare granskning.")
            draft = OrderRequest(request_id=uuid4().hex, **data.order.model_dump())
            order = self.orders.preview_agent_order(draft, access)
        event = self.workspace.save_agent_position(self.work_id, self.owner, self.run_id, data.analysis_id,
                                                   position, order, access)
        return CapitalToolResult(data={"position_id": event.checksum, "order": order}, draft_ref=event.checksum)
