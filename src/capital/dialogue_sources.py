"""Läsunderlag för kapitalteamets samtal i Demo."""

import re
from collections import Counter
from dataclasses import replace
from datetime import date

from capital.agent_tools import LEAD, MARKET, PORTFOLIO, CapitalToolResult
from capital.order_risk import FIRST_DAY, LAST_DAY, known_at
from capital.orders import CapitalOrders
from capital.report_case import atlas_access
from capital.watch import CapitalWatch
from services.errors import AccessDeniedError, InvalidInputError

WATCH = "read_capital_watch"
READS = (MARKET, WATCH, PORTFOLIO)
DEFAULT_VIEWS = {MARKET: "rapportanalys", WATCH: "bevakning", PORTFOLIO: "order"}
_REPORT = re.compile(r"rapportanalys(?::([0-9a-f]{32}):([0-9a-f]{64}))?")
_ORDER = re.compile(r"order(?::(lista|[0-9a-f]{64}))?(?::(\d{4}-\d{2}-\d{2}))?")


class CapitalDialogueSources:
    def __init__(self, path):
        self.path = path

    def read(self, owner, view):
        report = _REPORT.fullmatch(view)
        order = _ORDER.fullmatch(view)
        if not (report or order or view == "bevakning"):
            raise InvalidInputError("Kapitalvyn finns inte.")

        orders = CapitalOrders(self.path)
        workspace = orders.workspace
        model = replace(atlas_access(LEAD, "portfolio_pod"), actor_type="agent", uses=frozenset({"model"}))
        reader = atlas_access(owner, "portfolio_manager")
        if report:
            if report[1]:
                _, reference, _ = workspace.evidence(report[1], report[2], reader)
                request = reference.request
            else:
                workspace.seed(atlas_access(owner, "source_owner"))
                request = workspace.current_request(reader)
            coverage = workspace.gateway.model_coverage(request, model)
            return MARKET, coverage | {"model_source_count": len(coverage["model_sources"])}
        if order:
            day = date.fromisoformat(order[2]) if order[2] else None
            if day and not FIRST_DAY <= day <= LAST_DAY:
                raise InvalidInputError("Provdag utanför orderportföljens period.")
            group_id = None if order[1] == "lista" else order[1]
            portfolio = orders.agent_portfolio(model, group_id=group_id, cutoff=known_at(day) if day else None)
            return PORTFOLIO, portfolio | {"as_of": portfolio["cutoff"][:10]}

        overview = CapitalWatch(workspace).overview(reader)
        run = overview["run"]
        return WATCH, {
            "paused": overview["paused"],
            "through": run["requested_through"] if run else None,
            "coverage": dict(Counter(source["state"] for source in run["coverage"].values())) if run else {},
            "archived_events": len(overview["events"]),
            "pending_events": sum(not event["handled_at"] for event in overview["events"]),
        }


class CapitalDialogueTools:
    def __init__(self, sources, owner, run_id, reading):
        self.sources, self.owner, self.run_id = sources, owner, run_id
        self.readings = {reading[0]: reading[1]} if reading else {}

    def invoke(self, team, agent, run_id, parent_id, skill, data):
        if (team, agent, run_id, parent_id) != ("kapital", LEAD, self.run_id, None) or skill not in READS:
            raise AccessDeniedError("Verktyget kräver kapitaldialogens egen läskörning.",
                                    operation=skill, actor_id=agent or "")
        if skill not in self.readings:
            _, snapshot = self.sources.read(self.owner, DEFAULT_VIEWS[skill])
            self.readings[skill] = snapshot
        return CapitalToolResult(data=self.readings[skill])
