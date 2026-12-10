"""Beständig orderjournal för en avgränsad syntetisk paper trading-portfölj."""

from __future__ import annotations

import json
from contextlib import closing
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from capital.gateway import ENVIRONMENT, CapitalAccess, CapitalGateway
from capital.order_risk import (
    CASH_FLOOR, CASH_NEED, FIRST_DAY, LAST_DAY, POLICY, SCENARIO, OrderMarket, at, check_transition, known_at,
    risk_report, validate_day,
)
from capital.report_case import ATLAS_SCOPE
from capital.sources import Digest, Record
from capital.workspace import CapitalWorkspace
from models import Trade
from services.errors import AccessDeniedError, BlockedError, ConflictError, InvalidInputError, NotFoundError
from services.paper_portfolio import (
    OrderIntent, PortfolioValue, Rebalance, execute_rebalance, propose_orders, propose_rebalance, settlement_date,
    value_portfolio,
)
from utils.bank_calendar import is_bank_day
from utils.checksums import canonical_hash

D = Decimal
Note = Annotated[str, Field(min_length=1, max_length=1500)]
Role = Literal["operator", "portfolio_manager"]


class OrderRequest(Record):
    request_id: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
    day: date
    mode: Literal["rebalance", "manual"]
    reason: Note
    instrument: str | None = None
    side: Literal["buy", "sell"] | None = None
    quantity: Annotated[Decimal, Field(gt=0, max_digits=11, decimal_places=4)] | None = None
    work_id: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")] | None = None
    replaces: Digest | None = None
    risk_reducing: bool = False

    def intents(self) -> tuple[OrderIntent, ...] | None:
        values = (self.instrument, self.side, self.quantity)
        if self.mode == "rebalance" and all(value is None for value in values):
            return None
        if self.mode == "manual" and all(value is not None for value in values):
            return (OrderIntent(*values),)
        raise InvalidInputError("Ange instrument, sida och antal för en manuell order.")


class OrderDecision(Record):
    proposal_id: Digest
    outcome: Literal["approved", "rejected"]
    note: Note


class OrderCorrection(Record):
    execution_id: Digest
    day: date
    reason: Note


@dataclass(frozen=True)
class OrderEvent:
    checksum: str
    kind: str
    actor_id: str
    role: str
    recorded_at: str
    effective_at: str
    previous: str | None
    contents: dict


@dataclass(frozen=True)
class OrderGroup:
    events: tuple[OrderEvent, ...]

    @property
    def id(self) -> str:
        return self.events[0].checksum

    @property
    def proposal(self) -> dict:
        return self.events[0].contents

    @property
    def status(self) -> str:
        event = self.events[-1]
        return event.contents["outcome"] if event.kind == "decision" else event.kind


def _jsonable(value):
    return json.loads(json.dumps(value, default=str, ensure_ascii=False))


class CapitalOrders:
    """En simulerad portfölj per Demo-arkiv. Order, kontroll och effekt sparas atomärt."""

    def __init__(self, path: Path, market: OrderMarket | None = None):
        self.workspace = CapitalWorkspace(path)
        self.market = market or OrderMarket()
        with self.workspace._write() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS capital_order_events (
                    seq INTEGER PRIMARY KEY, group_id TEXT NOT NULL, kind TEXT NOT NULL,
                    checksum TEXT UNIQUE NOT NULL, payload TEXT NOT NULL, UNIQUE(group_id, kind)
                )
            """)

    @staticmethod
    def _authorize(access: CapitalAccess, role: Role | None = None) -> None:
        CapitalGateway._authorize(access, ATLAS_SCOPE, "read", "human")
        if access.environment != ENVIRONMENT or access.role not in {"operator", "portfolio_manager"} or (
            role is not None and access.role != role
        ):
            raise AccessDeniedError("Orderåtgärden kräver rätt kapitalroll i Demo.",
                                    operation="capital_orders", actor_id=access.actor_id)

    @staticmethod
    def _groups(db) -> dict[str, OrderGroup]:
        history: dict[str, list[OrderEvent]] = {}
        for row in db.execute("SELECT group_id, kind, checksum, payload FROM capital_order_events ORDER BY seq"):
            group_id = row["group_id"]
            events = history.setdefault(group_id, [])
            payload = json.loads(row["payload"])
            if (
                canonical_hash(payload) != row["checksum"] or payload["kind"] != row["kind"]
                or payload["previous"] != (events[-1].checksum if events else None)
                or (not events and (payload["kind"] != "proposed" or group_id != row["checksum"]))
            ):
                raise InvalidInputError("Orderjournalens kontrollsumma eller versionskedja stämmer inte.")
            events.append(OrderEvent(checksum=row["checksum"], **payload))
        return {key: OrderGroup(tuple(events)) for key, events in history.items()}

    @staticmethod
    def _get(groups: dict, group_id: str) -> OrderGroup:
        if group_id not in groups:
            raise NotFoundError("Ordergruppen finns inte.")
        return groups[group_id]

    @staticmethod
    def _record(db, group: OrderGroup | None, access: CapitalAccess, kind: str, when: datetime, contents: dict):
        payload = _jsonable({
            "kind": kind, "actor_id": access.actor_id, "role": access.role, "recorded_at": datetime.now(UTC).isoformat(),
            "effective_at": when.isoformat(), "previous": group.events[-1].checksum if group else None,
            "contents": contents,
        })
        digest = canonical_hash(payload)
        db.execute("INSERT INTO capital_order_events (group_id, kind, checksum, payload) VALUES (?, ?, ?, ?)",
                   (group.id if group else digest, kind, digest, json.dumps(payload, ensure_ascii=False)))
        return OrderEvent(checksum=digest, **payload)

    @staticmethod
    def _active(groups: dict[str, OrderGroup]) -> OrderGroup | None:
        return next((group for group in groups.values() if group.status in {"proposed", "approved"}), None)

    @staticmethod
    def _bookings(groups: dict[str, OrderGroup]) -> list[tuple[OrderEvent, OrderEvent | None]]:
        return [
            (execution, group.events[-1] if group.status == "corrected" else None)
            for group in groups.values() for execution in group.events if execution.kind == "executed"
        ]

    def _portfolio(self, groups: dict[str, OrderGroup]):
        portfolio = self.market.portfolio()
        holdings = {holding.instrument_key: holding for holding in portfolio.holdings}
        for event, correction in self._bookings(groups):
            for line in event.contents["trades"]:
                holdings[line["instrument"]].trades.append(Trade(
                    side=line["side"], status="executed", quantity=D(line["quantity"]),
                    max_cash_sek=D(line["max_cash_sek"]) if line["max_cash_sek"] is not None else None,
                    executed_at=datetime.fromisoformat(line["executed_at"]),
                    approved_at=datetime.fromisoformat(line["approved_at"]),
                    gross_sek=D(line["gross_sek"]), cost_sek=D(line["cost_sek"]),
                    valid_until=datetime.fromisoformat(line["valid_until"]),
                    rejected_at=datetime.fromisoformat(correction.effective_at) if correction else None,
                    execution_basis={
                        "settlement_date": line["settlement_date"], "recorded_at": event.effective_at,
                    },
                ))
        return portfolio

    @staticmethod
    def _clock_floor(groups: dict[str, OrderGroup]) -> datetime:
        return max((datetime.fromisoformat(event.effective_at) for group in groups.values()
                    for event in group.events),
                   default=known_at(FIRST_DAY))

    def _position(self, groups, when: datetime) -> PortfolioValue:
        day = when.date()
        validate_day(day)
        price_day = day
        if when < known_at(day):
            price_day -= timedelta(days=1)
            while not is_bank_day(price_day):
                price_day -= timedelta(days=1)
        portfolio = self._portfolio(groups)
        value = value_portfolio(portfolio, self.market.quotes(price_day, when), when, price_date=price_day, known_at=when)
        for group in groups.values():
            if len(group.events) < 2 or group.events[1].contents.get("outcome") != "approved":
                continue
            approved = datetime.fromisoformat(group.events[1].effective_at)
            until = datetime.fromisoformat(group.proposal["terms"]["valid_until"])
            closed = len(group.events) > 2 and datetime.fromisoformat(group.events[2].effective_at) <= when
            if approved <= when <= until and not closed:
                reserve = sum((D(line["max_cash_sek"] or "0") for line in group.proposal["terms"]["orders"]), D(0))
                value = replace(value, free_cash_sek=value.free_cash_sek - reserve,
                                reserved_cash_sek=value.reserved_cash_sek + reserve)
        return value

    def view(self, access: CapitalAccess, group_id: str | None = None, *, cutoff: datetime | None = None) -> dict:
        self._authorize(access)
        return self._view(group_id, cutoff=cutoff)

    def _view(self, group_id: str | None = None, *, cutoff: datetime | None = None) -> dict:
        with closing(self.workspace.gateway._connect()) as db, db:
            db.execute("BEGIN")
            groups = self._groups(db)
            group = self._get(groups, group_id) if group_id else None
            if cutoff is None:
                cutoff = self._clock_floor(groups)
                if group:
                    cutoff = datetime.fromisoformat(group.events[-1].effective_at)
            if cutoff.tzinfo is None or cutoff.utcoffset() is None:
                raise InvalidInputError("Portföljens kunskapstid måste ha tidszon.")
            cutoff = cutoff.astimezone(UTC)
            value = self._position(groups, cutoff)
            try:
                risk = risk_report(value, self.market)
                risk_error = None
            except BlockedError as exc:
                risk, risk_error = None, str(exc)
            return {"groups": tuple(reversed(groups.values())), "group": group, "value": value,
                    "risk": risk, "risk_error": risk_error, "cutoff": cutoff}

    def _analysis_link(self, db, work_id: str | None, access: CapitalAccess) -> dict | None:
        if work_id is None:
            return None
        work = self.workspace._get(db, work_id, access.actor_id)
        review = work.business_event
        if not work.analysis or not review or review.kind != "review" or review.details.get("outcome") != "approved":
            raise BlockedError("Länkat rapportuppdrag behöver en godkänd analys och granskning.")
        version = work.analysis.details["reference"]["request"]["version_id"]
        source = self.workspace.gateway._latest(db, ATLAS_SCOPE)
        if source is None or source["id"] != version:
            raise BlockedError("Länkat rapportuppdrag behöver granskas på nytt efter källrättelsen.")
        return {"work_id": work_id, "analysis": work.analysis.checksum, "source": version,
                "review": review.checksum}

    def _make_terms(self, portfolio, request: OrderRequest) -> Rebalance:
        validate_day(request.day)
        moment = known_at(request.day)
        prices = self.market.quotes(request.day, moment)
        intents = request.intents()
        terms = propose_rebalance(portfolio, prices, moment) if intents is None else propose_orders(
            portfolio, prices, moment, intents,
        )
        if terms.execution_date > LAST_DAY or settlement_date(portfolio, terms.execution_date) > LAST_DAY:
            raise BlockedError("Både affärsdag och likviddag måste rymmas i provkalendern.")
        if not terms.orders:
            raise BlockedError("Målvikterna ger ingen ombalansering vid den valda kursen.")
        return terms

    @staticmethod
    def _booking_cash(terms: Rebalance) -> None:
        cash_reserved = sum((order.max_cash_sek or D(0) for order in terms.orders), D(0))
        cash_required = max(CASH_NEED, CASH_FLOOR * terms.before.nav_sek)
        if cash_reserved and terms.before.free_cash_sek - cash_reserved < cash_required:
            raise BlockedError(
                "Fri kassa räcker inte för köpreservation och kassagolv. Vänta tills försäljningslikviden är avvecklad."
            )

    def _simulate(self, portfolio, request, terms, seen_at, approved_at, approver, *, projected=False):
        close = at(terms.execution_date, time(16, 30))
        decision_prices = self.market.quotes(request.day, terms.decision_at)
        if projected:
            quotes = {key: replace(quote, observed_at=close, available_at=seen_at) for key, quote in decision_prices.items()}
        else:
            quotes = self.market.quotes(terms.execution_date, seen_at)
        before = value_portfolio(portfolio, quotes, close, known_at=seen_at)
        risk_before = risk_report(before, self.market)
        fills = execute_rebalance(
            portfolio, decision_prices, quotes, decision_at=terms.decision_at, approved_at=approved_at,
            execution_at=close, approved_checksum=terms.checksum, operator=approver, execution_priced_at=seen_at,
            intents=request.intents(), allow_reducing_breach=request.risk_reducing,
        )
        after = value_portfolio(portfolio, quotes, close, known_at=seen_at)
        risk_after = risk_report(after, self.market)
        check_transition(risk_before, risk_after, allow_reduction=request.risk_reducing)
        return fills, {"before": asdict(before), "after": asdict(after),
                       "risk_before": risk_before, "risk_after": risk_after,
                       "direct_cost_sek": sum((trade.cost_sek for trade in fills), D(0))}

    def agent_portfolio(self, access: CapitalAccess, *, group_id: str | None = None,
                        cutoff: datetime | None = None) -> dict:
        self._authorize_agent(access)
        state = self._view(group_id, cutoff=cutoff)
        group = state["group"]
        order = {}
        if group:
            terms = group.proposal["terms"]
            order["order_group"] = {
                "status": group.status, "decision_day": group.proposal["request"]["day"],
                "execution_day": terms["execution_date"], "settlement_day": group.proposal["settlement_date"],
                "order_lines": len(terms["orders"]),
            }
        return _jsonable({"scenario": SCENARIO, "cutoff": state["cutoff"], "value": asdict(state["value"]),
                          "risk": state["risk"], "risk_error": state["risk_error"], "first_day": FIRST_DAY,
                          "last_day": LAST_DAY, "policy": POLICY, "market_version": self.market.market_version,
                          "policy_version": self.market.policy_version,
                          "instruments": sorted(self.market.risk_input), "placement_mandate": False, **order})

    @staticmethod
    def _authorize_agent(access: CapitalAccess) -> None:
        CapitalGateway._authorize(access, ATLAS_SCOPE, "read", "model")
        if access.role != "portfolio_pod":
            raise AccessDeniedError("Förhandsvisningen kräver portföljteamledarens mandat.",
                                    operation="capital_order_preview", actor_id=access.actor_id)

    def preview_agent_order(self, request: OrderRequest, access: CapitalAccess) -> dict:
        self._authorize_agent(access)
        if request.work_id or request.replaces or request.risk_reducing:
            raise InvalidInputError("Ange en ny provorder inom det ordinarie mandatet.")
        with closing(self.workspace.gateway._connect()) as db, db:
            db.execute("BEGIN")
            groups = self._groups(db)
            if self._active(groups):
                raise ConflictError("Avgör den öppna ordergruppen innan ett nytt förslag bereds.")
            terms, projection, settlement_day = self._preview(groups, request)
        return _jsonable({
            "scenario": SCENARIO, "market_version": self.market.market_version,
            "policy_version": self.market.policy_version, "terms": asdict(terms), "projection": projection,
            "settlement_date": settlement_day,
            "request": request.model_dump(mode="json", exclude={"request_id", "work_id", "replaces", "risk_reducing"}),
        })

    def _preview(self, groups: dict[str, OrderGroup], request: OrderRequest) -> tuple[Rebalance, dict, date]:
        if known_at(request.day) < self._clock_floor(groups):
            raise ConflictError("Orderförslaget ligger före den senast bokförda händelsen.")
        portfolio = self._portfolio(groups)
        terms = self._make_terms(portfolio, request)
        self._booking_cash(terms)
        ready = known_at(terms.execution_date)
        _, projection = self._simulate(portfolio, request, terms, ready,
                                       at(terms.execution_date, time(12)), "projected", projected=True)
        return terms, projection, settlement_date(portfolio, terms.execution_date)

    def propose(self, request: OrderRequest, access: CapitalAccess) -> OrderEvent:
        self._authorize(access, "portfolio_manager")
        command = request.model_dump(mode="json")
        command_sum = canonical_hash({"request": command, "actor": access.actor_id})
        with self.workspace._write() as db:
            groups = self._groups(db)
            for group in groups.values():
                if group.proposal["request"]["request_id"] == request.request_id:
                    if group.proposal["request_checksum"] != command_sum:
                        raise ConflictError("Beställningsnyckeln är redan bunden till en annan ordergrupp.")
                    return group.events[0]
            if self._active(groups):
                raise ConflictError("Avgör den öppna ordergruppen innan ett nytt förslag sparas.")
            replacement = None
            if request.replaces:
                corrected = self._get(groups, request.replaces)
                if corrected.status != "corrected":
                    raise BlockedError("En ombokning kräver en journalförd rättelse av föregående ordergrupp.")
                if any(group.proposal["request"].get("replaces") == request.replaces
                       and group.status not in {"rejected", "cancelled"} for group in groups.values()):
                    raise ConflictError("Rättelsen har redan ett ersättande förslag.")
                replacement = {"proposal": corrected.id, "correction": corrected.events[-1].checksum}
            analysis = self._analysis_link(db, request.work_id, access)
            terms, projection, settlement_day = self._preview(groups, request)
            return self._record(db, None, access, "proposed", terms.decision_at, {
                "scenario": SCENARIO, "placement_mandate": False, "policy": POLICY,
                "policy_version": self.market.policy_version, "market_version": self.market.market_version,
                "request": command, "request_checksum": command_sum, "analysis_link": analysis,
                "replacement_for": replacement,
                "terms": asdict(terms), "projection": projection,
                "settlement_date": settlement_day,
            })

    def _verify_proposal(self, db, group, access):
        draft = group.proposal
        if draft["policy_version"] != self.market.policy_version or draft["market_version"] != self.market.market_version:
            raise ConflictError("Källa eller riskpolicy har ändrats. Nytt förslag och godkännande krävs.")
        request = OrderRequest.model_validate(draft["request"])
        if self._analysis_link(db, request.work_id, access) != draft["analysis_link"]:
            raise ConflictError("Analysens version eller granskning har ändrats.")
        return request

    def decide(self, command: OrderDecision, access: CapitalAccess) -> OrderEvent:
        self._authorize(access, "operator")
        with self.workspace._write() as db:
            groups = self._groups(db)
            group = self._get(groups, command.proposal_id)
            if len(group.events) > 1:
                event = group.events[1]
                if (event.kind, event.actor_id, event.contents) == (
                    "decision", access.actor_id, {"outcome": command.outcome, "note": command.note, "basis": group.id},
                ):
                    return event
                raise ConflictError("Ordergruppen har redan avgjorts.")
            if command.outcome == "approved":
                self._verify_proposal(db, group, access)
            when = at(date.fromisoformat(group.proposal["terms"]["execution_date"]), time(12))
            return self._record(db, group, access, "decision", when, {
                "outcome": command.outcome, "note": command.note, "basis": group.id,
            })

    def execute(self, group_id: str, cutoff: datetime, access: CapitalAccess) -> OrderEvent:
        self._authorize(access, "operator")
        if cutoff.tzinfo is None or cutoff.utcoffset() is None:
            raise InvalidInputError("Avslutets kunskapstid måste ha tidszon.")
        cutoff = cutoff.astimezone(UTC)
        with self.workspace._write() as db:
            groups = self._groups(db)
            group = self._get(groups, group_id)
            prior = next((event for event in group.events if event.kind == "executed"), None)
            if prior:
                return prior
            if group.status != "approved":
                raise ConflictError("En aktiv ordergrupp behöver operatörens godkännande före avslut.")
            request = self._verify_proposal(db, group, access)
            portfolio = self._portfolio(groups)
            terms = self._make_terms(portfolio, request)
            if terms.checksum != group.proposal["terms"]["checksum"]:
                raise ConflictError("Kassan, innehaven eller ordervillkoren har ändrats sedan godkännandet.")
            if cutoff < known_at(terms.execution_date) or cutoff > terms.valid_until:
                raise BlockedError("Avslut kräver publicerad NAV inom den godkända affärsdagen.")
            decision = group.events[1]
            fills, position = self._simulate(portfolio, request, terms, cutoff,
                                             datetime.fromisoformat(decision.effective_at), decision.actor_id)
            receipts = [{
                "instrument": order.instrument, "side": trade.side, "quantity": trade.quantity,
                "price_sek": trade.execution_price, "gross_sek": trade.gross_sek, "cost_sek": trade.cost_sek,
                "max_cash_sek": trade.max_cash_sek, "approved_at": trade.approved_at,
                "executed_at": trade.executed_at, "valid_until": trade.valid_until,
                "settlement_date": trade.execution_basis["settlement_date"], "price_basis": trade.execution_price_basis,
                "trade_checksum": trade.proposal_hash,
            } for order, trade in zip(terms.orders, fills, strict=True)]
            return self._record(db, group, access, "executed", cutoff, {
                "approval": decision.checksum, "proposal": group.id, "trades": receipts, "position": position,
            })

    def cancel(self, group_id: str, reason: str, access: CapitalAccess) -> OrderEvent:
        self._authorize(access, "operator")
        if not 0 < len(reason.strip()) <= 1500:
            raise InvalidInputError("Ange en motivering för återkallelsen.")
        with self.workspace._write() as db:
            group = self._get(self._groups(db), group_id)
            if group.status == "cancelled":
                return group.events[-1]
            if group.status != "approved":
                raise ConflictError("En obokad, godkänd ordergrupp kan återkallas.")
            when = known_at(date.fromisoformat(group.proposal["terms"]["execution_date"]))
            return self._record(db, group, access, "cancelled", when, {"reason": reason.strip()})

    def correct(self, group_id: str, correction: OrderCorrection, access: CapitalAccess) -> OrderEvent:
        self._authorize(access, "operator")
        validate_day(correction.day)
        when = at(correction.day, time(18))
        with self.workspace._write() as db:
            groups = self._groups(db)
            group = self._get(groups, group_id)
            if group.status == "corrected" and group.events[-1].contents == {
                "execution": correction.execution_id, "reason": correction.reason,
            } and group.events[-1].effective_at == when.isoformat():
                return group.events[-1]
            if group.status != "executed" or group.events[-1].checksum != correction.execution_id:
                raise ConflictError("Rättelsen kräver den aktuella utförandekvittensen.")
            booked = self._bookings(groups)
            if self._active(groups) or booked[-1][0].checksum != correction.execution_id:
                raise BlockedError("Avgör öppna order först. Endast den senaste bokningen kan reverseras i provet.")
            if not self._clock_floor(groups) < when or correction.day >= date.fromisoformat(group.proposal["settlement_date"]):
                raise BlockedError("Rättelsen ska ske efter utförandet och före likviddagen.")
            return self._record(db, group, access, "corrected", when, {
                "execution": correction.execution_id, "reason": correction.reason,
            })
