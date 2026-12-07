"""Bolagets läge som aggregat för bolagsorkestratorn (projekt 12 steg 3, B-062 G13b).

Tre läsningar utan personuppgifter: ärenden, premiefordringar och uttagsflödet. De bygger på samma
underlag som handläggarnas läsningar (`list_cases`, `get_receivables`, `get_pension_status`), men visar
bara totaler och antal. Antal som kan peka ut personer döljs med småcellsskyddet (1–9 döljs, med
sekundär döljning så att de dolda inte kan räknas fram ur totalen). Agentnivån står i
`access_register.yaml`; handläggarnas läsningar är oförändrade (B-046, B-056 Z4). PB12 i B-047 låter
agenter läsa aggregat.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from analytics.portfolio_snapshot import MIN_CELL, suppress_counts
from models import Case
from models.case import CASE_STATUSES, CASE_TYPES
from services import pension_desk as desk
from services.contract import OperationContext, OperationKind, operation
from services.operations import common
from services.operations.actuarial_analysis import JsonResult
from services.operations.payments import ReceivablesQuery, get_receivables


class OverviewQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CountCell(BaseModel):
    key: str
    count: int | None = Field(description="Antal, eller null när cellen är dold av småcellsskyddet")
    hidden: str | None = Field(default=None, description="primär eller kompletterande döljning")


def _cells(counts: dict[str, int]) -> list[CountCell]:
    hidden = suppress_counts(counts)
    return [CountCell(key=k, count=None if k in hidden else n, hidden=hidden.get(k)) for k, n in counts.items()]


def _small(n: int) -> int | None:
    return None if 0 < n < MIN_CELL else n


class CaseOverview(BaseModel):
    as_of_date: date
    open_total: int | None = Field(description="Öppna ärenden totalt, null om 1–9")
    open_by_type: list[CountCell]
    open_by_status: list[CountCell]
    closed_total: int | None


@operation(
    name="get_case_overview",
    description="Läser ärendeläget som aggregat: öppna ärenden per typ och status och antal stängda, utan "
                "ärendenummer eller personuppgifter, med småcellsskydd.",
    kind=OperationKind.READ,
    pii=False,
)
def get_case_overview(ctx: OperationContext, data: OverviewQuery) -> CaseOverview:
    session = ctx.require_session()
    rows = session.execute(select(Case.case_type, Case.status, func.count()).group_by(Case.case_type, Case.status)).all()
    by_type = dict.fromkeys(CASE_TYPES, 0)
    by_status = {s: 0 for s in CASE_STATUSES if s != "closed"}
    closed = 0
    for case_type, status, n in rows:
        if status == "closed":
            closed += n
            continue
        by_type[case_type] = by_type.get(case_type, 0) + n
        by_status[status] = by_status.get(status, 0) + n
    return CaseOverview(
        as_of_date=common.today(), open_total=_small(sum(by_type.values())),
        open_by_type=_cells(by_type), open_by_status=_cells(by_status), closed_total=_small(closed),
    )


class ReceivablesOverview(BaseModel):
    as_of_date: date
    receivables_sek: Decimal = Field(description="Öppna premiefordringar")
    invoiced_sek: Decimal
    bank_total_sek: Decimal
    allocated_sek: Decimal
    suspense_sek: Decimal = Field(description="Kvar på avstämningskontot")
    balanced: bool
    open_invoices: int
    overdue_invoices: int
    overdue_sek: Decimal = Field(description="Öppet belopp på fakturor vars förfallodag har passerat")


@operation(
    name="get_receivables_overview",
    description="Läser premiefordringarna som bolagstotaler: fakturerat, inbetalt, fördelat, avstämningskontot, "
                "öppna och förfallna fakturor och om avstämningen går ihop. Inga fakturarader eller arbetsgivare.",
    kind=OperationKind.READ,
    pii=False,
)
def get_receivables_overview(ctx: OperationContext, data: OverviewQuery) -> ReceivablesOverview:
    today = common.today()
    full = get_receivables(ctx, ReceivablesQuery())
    overdue = [row for row in full.open_invoices if row.due_date < today and row.open_sek > 0]
    return ReceivablesOverview(
        as_of_date=today, receivables_sek=full.receivables_sek, invoiced_sek=full.invoiced_sek,
        bank_total_sek=full.bank_total_sek, allocated_sek=full.allocated_sek, suspense_sek=full.suspense_sek,
        balanced=full.balanced, open_invoices=len(full.open_invoices), overdue_invoices=len(overdue),
        overdue_sek=sum((row.open_sek for row in overdue), Decimal(0)),
    )


@operation(
    name="get_pension_overview",
    description="Läser uttagsflödet som aggregat: införda steg, senast stängda och nästa öppna månad, uttagsdelar "
                "per läge, öppna pensionsärenden per typ och saldona för betalningsskulden, bolagskontot, "
                "skatteskulden och arvsvinstpoolen. Inga ärendenummer, med småcellsskydd.",
    kind=OperationKind.READ,
    pii=False,
)
def get_pension_overview(ctx: OperationContext, data: OverviewQuery) -> JsonResult:
    status = desk.status(ctx.require_session(), common.today())
    parts = status["parts"]
    if parts is not None:
        parts = {"by_state": [c.model_dump() for c in _cells(parts["by_state"])], "total": _small(parts["total"]),
                 "turning_66_within_12_months": _small(parts["turning_66_within_12_months"])}
    cases = status["cases"]
    return JsonResult(payload={
        "as_of_date": status["today"],
        "introduced_steps": [row["step"] for row in status["steps"] if row.get("introduced")],
        "months": status["months"],
        "parts": parts,
        "open_cases_by_type": None if cases is None else [c.model_dump() for c in _cells(cases)],
        "company_cases_open": len(status["subjectless_cases"]),
        "balances": status["balances"],
        "company_capital_registered": status["company_capital_registered"],
    })
