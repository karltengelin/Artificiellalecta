"""Kostnadsunderlag med separata grunder. Belopp summeras endast inom samma grund."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ai.types import CostCategory

Basis = Literal["direct_billed", "price_estimate", "subscription_value", "subscription_fee",
                "allocated_shared", "unknown", "not_sent", "verified_zero"]
BillingRoute = Literal["api", "subscription", "local", "unknown"]
D10_START = datetime(2026, 12, 12, tzinfo=UTC)


class CostRecord(BaseModel):
    """En observation. Fakturaposter och användningsvärden kan ha olika ursprung."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    record_id: str
    attempt_id: str | None = None
    previous_attempt_id: str | None = None
    timestamp: datetime
    category: CostCategory | None = None
    environment_id: str | None = None
    dataset_ref: str | None = None
    team: str | None = None
    agent: str | None = None
    run_id: str | None = None
    root_run_id: str | None = None
    parent_run_id: str | None = None
    continuation_of: str | None = None
    task_id: str | None = None
    provider: str | None = None
    model: str | None = None
    model_ref: str | None = None
    effort: str | None = None
    outcome: str | None = None
    billing_route: BillingRoute = "unknown"
    basis: Basis = "unknown"
    amount: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False)
    currency: str = "USD"
    price_version: str | None = None
    usage: dict[str, int] | None = None
    source_ref: str | None = None

    @field_validator("timestamp")
    @classmethod
    def utc_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Tidszon krävs")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def consistent_amount(self):
        if self.basis in ("unknown", "not_sent") and self.amount is not None:
            raise ValueError("Okänd eller oskickad kostnad saknar belopp")
        if self.basis == "verified_zero" and self.amount != 0:
            raise ValueError("Verifierad noll kräver beloppet noll")
        if self.basis in ("direct_billed", "verified_zero") and not self.source_ref:
            raise ValueError("Verifierad kostnad kräver en underlagsreferens")
        if self.basis not in ("unknown", "not_sent") and self.amount is None:
            raise ValueError("Kostnadsgrunden kräver belopp")
        return self


def normalize_ai_call(row: Mapping[str, Any], *, source_id: str, position: int) -> CostRecord:
    """Äldre loggrader får en stabil referens från ursprung och byteposition."""
    attempt = row.get("attempt_id")
    identity = f"attempt:{attempt}" if attempt else f"legacy:{source_id}:{position}"
    outcome = row.get("outcome")
    basis = row.get("cost_basis")
    amount = row.get("cost_amount", row.get("cost_usd"))
    if outcome == "skipped":
        basis, amount = "not_sent", None
    elif basis == "unknown" or amount is None:
        basis, amount = "unknown", None
    else:
        basis = "price_estimate"
    usage = None
    if row.get("usage_known") is True:
        usage = {k: row[k] for k in ("input_tokens", "output_tokens", "cached_input_tokens",
                                      "cache_write_tokens", "reasoning_tokens") if k in row}
    return CostRecord(record_id=identity, attempt_id=attempt,
                      previous_attempt_id=row.get("previous_attempt_id"), timestamp=row["timestamp"],
                      category=row.get("cost_category"), environment_id=row.get("environment_id"),
                      dataset_ref=row.get("dataset_ref"), team=row.get("team"), agent=row.get("agent"),
                      run_id=row.get("run_id"), root_run_id=row.get("root_run_id"),
                      parent_run_id=row.get("parent_run_id"), continuation_of=row.get("continuation_of"),
                      task_id=row.get("task_id"), provider=row.get("provider"),
                      model=row.get("model"), model_ref=row.get("model_ref"), effort=row.get("effort"), outcome=outcome,
                      billing_route="api", basis=basis, amount=amount, currency=row.get("currency", "USD"),
                      price_version=row.get("price_version"), usage=usage, source_ref=source_id)


def normalize_cli_event(event: Mapping[str, Any]) -> CostRecord | None:
    """Endast individuella CLI-försök är kostnadsposter. Äldre summor är avstämningsunderlag."""
    if event.get("type") != "development_coder_attempt":
        return None
    return CostRecord.model_validate(event["cost_record"])


def unique_costs(records: Iterable[CostRecord]) -> tuple[list[CostRecord], set[str]]:
    """Konflikter sätts åt sidan. Två olika försök med samma innehåll förblir olika."""
    seen: dict[str, tuple[str, CostRecord]] = {}
    conflicts: set[str] = set()
    for record in records:
        payload = record.model_dump(mode="json", exclude={"source_ref"})
        fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        old = seen.get(record.record_id)
        if old and old[0] != fingerprint:
            conflicts.add(record.record_id)
        else:
            seen[record.record_id] = (fingerprint, record)
    return [record for key, (_, record) in seen.items() if key not in conflicts], conflicts


def d10_summary(records: Iterable[CostRecord], *, until: datetime,
                open_reservations_usd: Decimal | None = None) -> dict[str, Any]:
    """D10 omfattar direkta debiteringar i [12 december, genomgångens sluttid)."""
    if until.tzinfo is None or until <= D10_START:
        raise ValueError("Ange en tidszonsbunden sluttid efter D10-starten")
    if open_reservations_usd is not None and (not open_reservations_usd.is_finite() or open_reservations_usd < 0):
        raise ValueError("Öppna reservationer ska vara ett ändligt, icke-negativt belopp")
    unique, conflicts = unique_costs(records)
    in_period = [r for r in unique if D10_START <= r.timestamp < until and r.category != "operations"]
    totals: dict[tuple[str, str], Decimal] = {}
    unknown = []
    billed_attempts = {r.attempt_id for r in in_period if r.attempt_id and r.category in ("build", "test")
                       and r.basis in ("direct_billed", "verified_zero")}
    for record in in_period:
        if record.category is None:
            unknown.append(record.record_id)
            continue
        if record.basis in ("direct_billed", "verified_zero", "not_sent"):
            pass
        elif record.basis in ("unknown", "price_estimate", "subscription_value") and (
            not record.attempt_id or record.attempt_id not in billed_attempts
        ):
            unknown.append(record.record_id)
        if record.amount is not None:
            key = (record.basis, record.currency)
            totals[key] = totals.get(key, Decimal(0)) + record.amount
    return {"totals": totals, "unknown": unknown, "conflicts": conflicts,
            "direct_usd": totals.get(("direct_billed", "USD")),
            "open_reservations_usd": open_reservations_usd, "verified_remaining_usd": None,
            "coverage_verified": False}
