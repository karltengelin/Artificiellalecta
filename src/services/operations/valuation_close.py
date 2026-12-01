"""Kvartalsbokslutet på en basvärdering ur journalen (A8 steg c, B-059 med tillägg 2026-12-01, P6-A8-001 A8-7–A8-8).

- `prepare_valuation_close` (write, systemsteg) räknar känsligheterna och avsättningsunderlaget för en
  basvärdering per kvartalsslut ur journalen och sparar dem som utkast med kontrollsummor och aggregat. Samma
  underlag ger ingen ny rad. Agenter nekas i operationen.
- `get_valuation_close` (read, agent) visar underlaget som aggregat: känsligheterna per kohort med småcellsskydd,
  avsättningsunderlaget, kontrollerna och granskningssumman. Aktuarieagenten skriver sin kommentar som en
  rapport i arbetsbänken på den här läsningen.
- `approve_valuation_close` (write, människa) är grinden G2. Basen ska först vara låst (G1, `lock_valuation`);
  underlaget räknas om och måste ge samma kontrollsumma. En rapport ur arbetsbänken kan bindas.

Logiken ligger i `services.valuation_close`. Flödet `valuation_close` i flödesmotorn byggs inte; grindarna är
domänens egna människooperationer enligt tillägget i B-059.
"""

from __future__ import annotations

import uuid
from datetime import date

from pydantic import Field, model_validator

from services import valuation_close as close
from services.contract import OperationContext, OperationKind, operation
from services.errors import (
    AccessDeniedError,
    BlockedError,
    ConflictError,
    NotFoundError,
)
from services.operations.actuarial_analysis import JsonResult
from services.operations.capital_ledger import _human
from services.premium_month_inputs import Strict

RULES = ["PR-ITP1-028", "PR-ITP1-031"]


class PrepareInput(Strict):
    run_id: uuid.UUID = Field(description="Basvärderingen ur journalen (run_valuation med source=ledger)")


class GetInput(Strict):
    closing_id: uuid.UUID | None = Field(default=None, description="Underlagets id")
    run_id: uuid.UUID | None = Field(default=None, description="Utan id: senaste underlaget för körningen")
    valuation_date: date | None = Field(default=None, description="Utan id: senaste underlaget för datumet")

    @model_validator(mode="after")
    def at_most_one(self):
        if sum(x is not None for x in (self.closing_id, self.run_id, self.valuation_date)) > 1:
            raise ValueError("Ange högst ett av closing_id, run_id och valuation_date")
        return self


class ApproveInput(Strict):
    closing_id: uuid.UUID
    reviewed_checksum: str = Field(pattern=r"^[0-9a-f]{64}$",
                                   description="review_checksum från det granskade get_valuation_close")
    note: str = Field(min_length=3, max_length=2000, description="Aktuariens kommentar till godkännandet")
    agent_report_id: str | None = Field(default=None, max_length=64,
                                        description="Aktuarieagentens rapport ur arbetsbänken, byggd på underlaget")


def _session(ctx: OperationContext):
    session = ctx.require_session()
    if not close.closings_present(session):
        raise BlockedError("Bokslutets tabell är inte införd i vald databas – migrate_actuarial_checks.py först")
    return session


def _view(closing) -> dict:
    c = closing.content
    return {"closing_id": str(closing.id), "run_id": str(closing.run_id),
            "valuation_date": closing.valuation_date.isoformat(), "version": closing.version,
            "status": closing.status, "review_checksum": closing.checksum, "source_checksum": closing.source_checksum,
            "base": c["base"], "sensitivities": c["sensitivities"], "provisions": c["provisions"],
            "checks": c["checks"], "checks_passed": c["checks_passed"], "limitations": c["limitations"],
            "quantities": c["quantities"], "min_cell_size": c["min_cell_size"], "design": c["design"],
            "sources": c["sources"],
            "created_by": closing.created_by,
            "created_at": closing.created_at.isoformat() if closing.created_at else None,
            "approved_by": closing.approved_by,
            "approved_at": closing.approved_at.isoformat() if closing.approved_at else None,
            "approval_note": closing.approval_note, "agent_report_id": closing.agent_report_id,
            "agent_report_checksum": closing.agent_report_checksum,
            "supersedes_id": str(closing.supersedes_id) if closing.supersedes_id else None}


@operation(
    name="prepare_valuation_close",
    description="Förbereder kvartalsbokslutet på en basvärdering ur journalen: känsligheterna (ränta, dödlighet, "
                "kostnader) per kohort och avsättningsunderlaget för FTA, villkorad återbäring och underskott, utan "
                "konton. Sparas som utkast med kontrollsummor; samma underlag ger ingen ny rad. Bara aggregat.",
    kind=OperationKind.WRITE,
    rules=RULES,
)
def prepare_valuation_close(ctx: OperationContext, data: PrepareInput) -> JsonResult:
    if ctx.actor.is_agent:
        raise AccessDeniedError("Bokslutet förbereds i betrodd kod eller av människa",
                                operation="prepare_valuation_close", actor_id=ctx.actor.id)
    session = _session(ctx)
    try:
        closing, created = close.prepare(session, data.run_id, ctx.actor.id)
    except close.CloseError as exc:
        if "finns inte" in str(exc):
            raise NotFoundError(str(exc)) from exc
        raise BlockedError(str(exc)) from exc
    return JsonResult(payload={**_view(closing), "created": created})


@operation(
    name="get_valuation_close",
    description="Visar kvartalsbokslutets underlag som aggregat: känsligheterna per kohort med småcellsskydd, "
                "avsättningsunderlaget, kontrollerna, status och granskningssumman. Inga personuppgifter.",
    kind=OperationKind.READ,
    rules=RULES,
)
def get_valuation_close(ctx: OperationContext, data: GetInput) -> JsonResult:
    session = _session(ctx)
    try:
        closing = (close.get(session, data.closing_id) if data.closing_id is not None
                   else close.latest(session, valuation_date=data.valuation_date, run_id=data.run_id))
    except close.CloseError as exc:
        raise NotFoundError(str(exc)) from exc
    if closing is None:
        raise NotFoundError("Inget bokslutsunderlag finns" +
                            (f" per {data.valuation_date}" if data.valuation_date else ""))
    return JsonResult(payload=_view(closing))


@operation(
    name="approve_valuation_close",
    description="Godkänner kvartalsbokslutets underlag (grind G2) när basvärderingen är låst: underlaget räknas om "
                "och måste vara detsamma. Kan binda aktuarieagentens rapport ur arbetsbänken. Görs av människa.",
    kind=OperationKind.WRITE,
    rules=RULES,
)
def approve_valuation_close(ctx: OperationContext, data: ApproveInput) -> JsonResult:
    _human(ctx, "approve_valuation_close", "Godkännandet av bokslutets underlag")
    session = _session(ctx)
    try:
        closing = close.approve(session, data.closing_id, data.reviewed_checksum, ctx.actor.id, data.note,
                                data.agent_report_id)
    except close.CloseError as exc:
        message = str(exc)
        if "finns inte" in message and "Rapporten" not in message:
            raise NotFoundError(message) from exc
        raise (ConflictError if "ändrats" in message or "annat underlag" in message else BlockedError)(message) \
            from exc
    return JsonResult(payload=_view(closing))
