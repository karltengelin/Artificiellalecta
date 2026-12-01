"""Aktuariens kontroll av kapitalbufferten E_min (A8 steg b, B-059 punkt 2–3, P6-A8-001 A8-6).

- `run_capital_buffer_check` (write, systemsteg) räknar E_min per ett stängt månadsslut ur journalen och
  sparar kontrollen som utkast med kontrollsummor och aggregat. Samma underlag och resultat ger ingen ny rad.
  Ett bolagskonto under E_min öppnar ärendet `capital_buffer`. Agenter nekas i operationen; den körs i betrodd
  kod eller av människa efter månadens stängning och planbeslut.
- `get_capital_buffer_check` (read, agent) visar en kontroll som aggregat: totaler och celler per delens läge
  med småcellsskydd, kontrollerna och granskningssumman. Inga individrader.
- `review_capital_buffer_check` (write, människa) är aktuariens granskning G1. Den binder kontrollsumman efter
  att underlaget räknats om och är detsamma. En senare granskning för samma period ersätter den förra.

Logiken ligger i `services.capital_buffer`. Flödesmotorn som P6-A8-001 A8-6 nämner ersattes 2026-11-14 av
bolagsorkestratören; granskningen är därför domänens egen beslutsväg, som `lock_valuation`.
"""

from __future__ import annotations

import uuid
from datetime import date

from pydantic import Field

from services import capital_buffer as buffer
from services.contract import OperationContext, OperationKind, operation
from services.errors import (
    AccessDeniedError,
    BlockedError,
    ConflictError,
    NotFoundError,
)
from services.operations import common
from services.operations.actuarial_analysis import JsonResult
from services.operations.capital_ledger import _human, _require_journal
from services.premium_month_inputs import Strict

RULES = ["PR-ITP1-028"]


class RunInput(Strict):
    period_end: date = Field(description="Stängt månadsslut, t.ex. 2026-11-30; E_min gäller månaden efter")


class GetInput(Strict):
    check_id: uuid.UUID | None = Field(default=None, description="Kontrollens id; utan id: senaste kontrollen")
    period_end: date | None = Field(default=None, description="Utan id: senaste kontrollen för månadsslutet")


class ReviewInput(Strict):
    check_id: uuid.UUID
    reviewed_checksum: str = Field(pattern=r"^[0-9a-f]{64}$",
                                   description="review_checksum från den granskade get_capital_buffer_check")
    note: str = Field(min_length=3, max_length=2000, description="Aktuariens kommentar till granskningen")


def _session(ctx: OperationContext):
    session = ctx.require_session()
    if not buffer.checks_present(session):
        raise BlockedError("Aktuariens kontroller är inte införda i vald databas – migrate_actuarial_checks.py först")
    return session


def _view(check) -> dict:
    current = check.content
    return {"check_id": str(check.id), "kind": check.kind, "period_end": check.period_end.isoformat(),
            "next_month": current["next_month"], "version": check.version, "status": check.status,
            "review_checksum": check.checksum, "source_checksum": check.source_checksum,
            "outcome": current["outcome"], "totals": current["totals"], "cells": current["cells"],
            "checks": current["checks"], "checks_passed": check.checks_passed, "stress": current["stress"],
            "rules": current["rules"], "design": current["design"], "quantities": current["quantities"],
            "case_id": str(check.case_id) if check.case_id else None,
            "created_by": check.created_by, "created_at": check.created_at.isoformat() if check.created_at else None,
            "reviewed_by": check.reviewed_by,
            "reviewed_at": check.reviewed_at.isoformat() if check.reviewed_at else None,
            "review_note": check.review_note,
            "supersedes_id": str(check.supersedes_id) if check.supersedes_id else None,
            "note": "Vald simuleringsbuffert enligt PR-ITP1-028, inte LTF:s kapitalkrav eller solvens."}


@operation(
    name="run_capital_buffer_check",
    description="Räknar aktuariens kapitalbuffert E_min (PR-ITP1-028) per ett stängt månadsslut ur journalen: "
                "stressgapet per uttagsdel och 12 månaders likviditet, mot bolagskontot. Sparas som utkast med "
                "kontrollsummor och aggregat; ett konto under E_min öppnar ett ärende. Samma resultat ger ingen ny rad.",
    kind=OperationKind.WRITE,
    rules=RULES,
)
def run_capital_buffer_check(ctx: OperationContext, data: RunInput) -> JsonResult:
    if ctx.actor.is_agent:
        raise AccessDeniedError("E_min räknas i betrodd kod eller av människa", operation="run_capital_buffer_check",
                                actor_id=ctx.actor.id)
    session = ctx.require_session()
    _require_journal(session)
    _session(ctx)
    try:
        computation = buffer.compute(session, data.period_end)
        check, created = buffer.save(session, computation, ctx.actor.id, common.today())
    except buffer.BufferError as exc:
        raise BlockedError(str(exc)) from exc
    return JsonResult(payload={**_view(check), "created": created})


@operation(
    name="get_capital_buffer_check",
    description="Visar aktuariens kontroll av kapitalbufferten E_min som aggregat: E_min, stressgap, likviditetsdel, "
                "bolagskontot och bristen, celler per uttagsdelens läge med småcellsskydd, kontrollerna och "
                "granskningssumman. Inga personuppgifter.",
    kind=OperationKind.READ,
    rules=RULES,
)
def get_capital_buffer_check(ctx: OperationContext, data: GetInput) -> JsonResult:
    session = _session(ctx)
    try:
        check = (buffer.get(session, data.check_id) if data.check_id is not None
                 else buffer.latest(session, data.period_end))
    except buffer.BufferError as exc:
        raise NotFoundError(str(exc)) from exc
    if check is None:
        raise NotFoundError("Ingen kontroll av kapitalbufferten finns" +
                            (f" per {data.period_end}" if data.period_end else ""))
    return JsonResult(payload=_view(check))


@operation(
    name="review_capital_buffer_check",
    description="Aktuariens granskning av E_min (grind G1): binder kontrollsumman efter att underlaget räknats om "
                "och är detsamma. En senare granskning för samma period ersätter den förra. Görs av människa.",
    kind=OperationKind.WRITE,
    rules=RULES,
)
def review_capital_buffer_check(ctx: OperationContext, data: ReviewInput) -> JsonResult:
    _human(ctx, "review_capital_buffer_check", "Granskningen av E_min")
    session = _session(ctx)
    try:
        check = buffer.review(session, data.check_id, data.reviewed_checksum, ctx.actor.id, data.note)
    except buffer.BufferError as exc:
        message = str(exc)
        if "finns inte" in message:
            raise NotFoundError(message) from exc
        raise (ConflictError if "ändrats" in message or "annat underlag" in message else BlockedError)(message) \
            from exc
    return JsonResult(payload=_view(check))
