"""Motpartskalendern: levererar arbetsgivarnas lönefiler och bankens filer till standardflödets inkorg (B-064 SF3).

Kalendern (`counterparty_calendar.yaml`) anger för varje arbetsgivare vilken dag i månaden filen lämnas, vilken
period den gäller och hur fakturorna betalas, med samma scenarier som motpartssimulatorn. En leverans:

- **lönefil** när dagen i månaden är nådd, om arbetsgivaren inte redan har en fil för perioden i databasen och
  filen inte redan ligger i inkorgen (väntande, behandlad eller avvisad). En missad dag (helg) levereras nästa gång;
- **bankfil** per period från arbetsgivarens första period, med öppna debetfakturor och inbetalningar
  till och med dagen. Tom fil skrivs inte.
  Händelse-ID:t är stabilt, så en ny fil med en redan inläst betalning känns igen av `import_bank_file`.

Simulatorn läser databasen men skriver aldrig i den (PA8). Filerna läggs i inkorgen med simulatorns märkning;
facit skrivs till en egen katalog utanför inkorgen, så att standardflödet aldrig ser det.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from models import Employer, Invoice, SalaryFile
from services.operations.common import month_of
from services.standard_flow import Inbox
from simulation import counterparties as cp
from skills.calculation.actuarial_annuity import add_months

DEFAULT_CALENDAR = Path(__file__).with_name("counterparty_calendar.yaml")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Payment(_Strict):
    kind: Literal["on_time", "late", "partial", "none", "wrong_reference", "wrong_payer", "twice"] = "on_time"
    days_after_invoice: int = Field(default=5, ge=0, le=60)
    days_late: int = Field(default=10, ge=1, le=120)
    share: Decimal = Field(default=Decimal("0.5"), gt=0, lt=1)

    def behaviour(self) -> cp.PaymentBehaviour:
        return cp.PaymentBehaviour(kind=self.kind, days_after_invoice=self.days_after_invoice,
                                   days_late=self.days_late, share=self.share)


class Scenario(_Strict):
    missing: int = Field(default=0, ge=0)
    zero: int = Field(default=0, ge=0)
    unknown_person: bool = False
    salary_variation: Decimal = Field(default=Decimal(0), ge=0, lt=1)

    def scenario(self) -> cp.SalaryScenario:
        return cp.SalaryScenario(missing=self.missing, zero=self.zero, unknown_person=self.unknown_person,
                                 salary_variation=self.salary_variation)


class EmployerCalendar(_Strict):
    salary_day: int = Field(ge=1, le=28, description="Dag i månaden filen lämnas")
    period_lag_months: int = Field(default=1, ge=0, le=2, description="Filen gäller månaden så här långt bakåt")
    first_period: date = Field(description="Första perioden kalendern levererar löne- och bankfiler för")
    salary: Scenario = Scenario()
    payment: Payment = Payment()


class CounterpartyCalendar(_Strict):
    schema_version: int = Field(ge=1, le=1)
    seed: int
    employers: dict[str, EmployerCalendar]

    @classmethod
    def load(cls, path: Path = DEFAULT_CALENDAR) -> CounterpartyCalendar:
        return cls.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@dataclass(frozen=True)
class Delivery:
    kind: Literal["salary", "bank"]
    reference: str
    path: Path


def _delivered(inbox: Inbox, kind: str, name: str) -> bool:
    folder = inbox.directory(kind)
    return any((folder / sub / name).exists() for sub in ("", "behandlade", "avvisade"))


def _put(inbox: Inbox, facit_root: Path, kind: str, file: cp.SimulatedFile) -> Delivery | None:
    name = file.reference.replace("/", "_") + ".json"
    if _delivered(inbox, kind, name):
        return None
    folder = inbox.directory(kind)
    folder.mkdir(parents=True, exist_ok=True)
    content, _facit = file.write(facit_root / inbox.KINDS[kind])  # båda skrivs utanför inkorgen …
    target = folder / name
    content.replace(target)  # … och filen flyttas in; facit blir kvar
    return Delivery(kind, file.reference, target)


def deliver(session, inbox: Inbox, facit_root: Path, day: date,
            calendar: CounterpartyCalendar | None = None) -> list[Delivery]:
    """Levererar dagens filer. Läser databasen, skriver bara filer."""
    calendar = calendar or CounterpartyCalendar.load()
    out: list[Delivery] = []
    for org, entry in sorted(calendar.employers.items()):
        if day.day < entry.salary_day:
            continue
        period = add_months(month_of(day), -entry.period_lag_months)
        if period < entry.first_period:
            continue
        employer = session.scalar(select(Employer).where(Employer.org_number == org))
        if employer is None:
            continue
        if session.scalar(select(SalaryFile.id).where(SalaryFile.employer_id == employer.id,
                                                      SalaryFile.period_month == period).limit(1)) is not None:
            continue
        file = cp.salary_file(session, org, period, received_date=day, seed=calendar.seed,
                              scenario=entry.salary.scenario())
        if file.payload["rows"] and (delivered := _put(inbox, facit_root, "salary", file)):
            out.append(delivered)

    employers = dict(session.execute(
        select(Employer.org_number, Employer.id).where(Employer.org_number.in_(tuple(calendar.employers)))
    ).all())
    periods = session.scalars(select(Invoice.period_month).distinct().where(
        Invoice.employer_id.in_(tuple(employers.values())), Invoice.invoice_type == "debit").order_by(
            Invoice.period_month)).all()
    for period in periods:
        behaviours = {org: entry.payment.behaviour() for org, entry in calendar.employers.items()
                      if org in employers and period >= entry.first_period}
        if not behaviours:
            continue
        file = cp.bank_file(session, period, behaviours, as_of=day, seed=calendar.seed,
                            file_reference=f"SIM{cp.VERSION}-BANK-{day:%Y%m%d}-P{period:%Y%m}-S{calendar.seed}")
        if not file.empty and (delivered := _put(inbox, facit_root, "bank", file)):
            out.append(delivered)
    return out
