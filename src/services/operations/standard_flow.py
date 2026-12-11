"""Standardflödets ärenden (B-064 SF8, beslutsförslaget §4.4).

`record_flow_case` öppnar eller uppdaterar ett ärende när standardflödet stannar för ett objekt: en fil som behöver
granskas, en premie som inte gick att fakturera, ett stickprov, en fil i inkorgen som inte gick att läsa in eller
månadsstängningen som är redo eller blockerad. `HUMAN_ONLY` i registret; agenter nekas även i operationen. Den
anropas av standardflödets betrodda kod som systemaktör, och loggas som andra skrivningar.

Ett ärende per objekt (`source_reference`) åt gången:
- finns ett öppet ärende uppdateras dess uppgifter om underlaget (`fingerprint`) ändrats, annars ingenting;
- har ett stängt ärende redan haft samma underlag skapas inget nytt – handläggaren har sett det;
- annars skapas ett nytt ärende.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select

from models import Case, Employer
from services.contract import OperationContext, OperationKind, operation
from services.errors import AccessDeniedError, NotFoundError
from services.operations import common
from services.operations.cases import _next_case_number

#: Skälkoderna (B-064 SF8). De två första hör till salary_file_deviation, resten till flow_exception.
DEVIATION_REASONS = ("file_review", "invoice_skipped", "sample")
EXCEPTION_REASONS = ("intake_error", "month_close_ready", "month_close_blocked")
OPERATOR = "operator"


class FlowCaseInput(BaseModel):
    case_type: Literal["salary_file_deviation", "flow_exception"]
    reason: Literal["file_review", "invoice_skipped", "sample", "intake_error", "month_close_ready",
                    "month_close_blocked"]
    source_reference: str = Field(min_length=1, max_length=100, description="Objektet ärendet gäller")
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$", description="SHA-256 över underlaget som stoppade flödet")
    message: str = Field(min_length=1, max_length=2000, description="Vad handläggaren ska pröva, utan personnummer")
    employer_org_number: str | None = Field(default=None, pattern=r"^\d{10}$")
    period_month: date | None = None
    details: dict[str, Any] = Field(default_factory=dict, description="Övriga uppgifter, t.ex. fil och kriterier")
    assign_to_operator: bool = Field(default=False, description="Ärendet går direkt till operatören")

    @field_validator("period_month")
    @classmethod
    def _first_of_month(cls, value: date | None) -> date | None:
        return None if value is None else common.month_of(value)

    @model_validator(mode="after")
    def _reason_fits_type(self) -> FlowCaseInput:
        allowed = DEVIATION_REASONS if self.case_type == "salary_file_deviation" else EXCEPTION_REASONS
        if self.reason not in allowed:
            raise ValueError(f"Skälet {self.reason} hör inte till ärendetypen {self.case_type}")
        if self.case_type == "salary_file_deviation" and self.employer_org_number is None:
            raise ValueError("Ett avvikelseärende i lönefilen gäller alltid en arbetsgivare")
        return self


class FlowCaseResult(BaseModel):
    case_number: str | None = Field(description="Ärendet; None när ett stängt ärende redan haft samma underlag")
    action: Literal["created", "updated", "unchanged"]


@operation(
    name="record_flow_case",
    description=(
        "Öppnar eller uppdaterar standardflödets ärende för ett objekt som flödet inte kunde avgöra (B-064): fil "
        "att granska, premie som inte fakturerades, stickprov, fil i inkorgen som inte gick att läsa in eller "
        "månadsstängningen. Ett ärende per objekt åt gången; samma underlag igen ger ingen ny effekt."
    ),
    kind=OperationKind.WRITE,
)
def record_flow_case(ctx: OperationContext, data: FlowCaseInput) -> FlowCaseResult:
    if ctx.actor.is_agent:
        raise AccessDeniedError("Standardflödets ärenden skapas av betrodd kod", operation="record_flow_case",
                                actor_id=ctx.actor.id)
    session = ctx.require_session()
    employer = None
    if data.employer_org_number is not None:
        employer = session.scalar(select(Employer).where(Employer.org_number == data.employer_org_number))
        if employer is None:
            raise NotFoundError(f"Ingen arbetsgivare med organisationsnummer {data.employer_org_number}")
    details = {**data.details, "reason": data.reason, "message": data.message, "fingerprint": data.fingerprint,
               "decision": "B-064"}
    cases = session.scalars(
        select(Case).where(Case.case_type == data.case_type, Case.source_reference == data.source_reference)
        .order_by(Case.case_number).with_for_update()
    ).all()
    current = next((c for c in cases if c.status != "closed"), None)
    if current is not None:
        if (current.details or {}).get("fingerprint") == data.fingerprint:
            return FlowCaseResult(case_number=current.case_number, action="unchanged")
        current.details = details
        return FlowCaseResult(case_number=current.case_number, action="updated")
    if any((c.details or {}).get("fingerprint") == data.fingerprint for c in cases):
        return FlowCaseResult(case_number=None, action="unchanged")
    case = Case(
        id=uuid.uuid4(), case_number=_next_case_number(session), case_type=data.case_type, status="open",
        employer_id=employer.id if employer is not None else None, period_month=data.period_month,
        channel="employer_file" if data.case_type == "salary_file_deviation" else "system",
        received_date=common.today(), source_reference=data.source_reference, details=details,
        assigned_to=OPERATOR if data.assign_to_operator else None, created_by=ctx.actor.id,
    )
    session.add(case)
    session.flush()
    return FlowCaseResult(case_number=case.case_number, action="created")
