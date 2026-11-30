"""Typat källdatakontrakt för det lokala diagnostiska paper trading-provet."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Text = Annotated[str, Field(min_length=1)]
Positive = Annotated[Decimal, Field(gt=0)]
Nonnegative = Annotated[Decimal, Field(ge=0)]
Fraction = Annotated[Decimal, Field(ge=0, le=1)]
PriceKind = Literal["unadjusted_close", "unadjusted_nav", "total_return_index"]
Use = Literal["human", "model", "export"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class Source(Record):
    title: Text
    reference: Text
    available_at: AwareDatetime
    rights_basis: Text
    artifact_sha256: Digest | None = None
    permitted: frozenset[Use] = frozenset({"human"})
    origin: Literal["public_facts", "synthetic", "user_owned"]

    @model_validator(mode="after")
    def check_rights(self) -> Source:
        if "human" not in self.permitted:
            raise ValueError("En källa kräver rätt till lokal mänsklig läsning.")
        if self.origin == "user_owned" and self.artifact_sha256 is None:
            raise ValueError("Användarägd källa kräver originalets SHA-256.")
        if self.origin == "public_facts" and self.permitted != {"human"}:
            raise ValueError("Offentliga källhänvisningar i detta prov får bara läsas lokalt av människor.")
        return self


class Instrument(Record):
    label: Text
    issuer: Text
    share_class: Text
    currency: Literal["SEK"]
    price_kind: PriceKind
    source: Key


class Observation(Record):
    source: Key
    observed_at: AwareDatetime
    available_at: AwareDatetime

    @model_validator(mode="after")
    def check_time(self) -> Observation:
        if self.available_at < self.observed_at:
            raise ValueError("Tillgänglighet kan inte föregå observationen.")
        return self


class Quote(Observation):
    instrument: Key
    currency: Text
    price_kind: PriceKind
    value: Positive


class Report(Observation):
    instrument: Key
    period_end: date
    locator: Text
    outlook: Text
    tone_evidence: Text
    operating_profit_msek: Decimal
    prior_year_operating_profit_msek: Decimal
    operating_cash_flow_msek: Decimal
    prior_year_operating_cash_flow_msek: Decimal
    quarterly_eps_sek: Decimal


class FundExposure(Observation):
    fund: Key
    instrument: Key
    weight: Fraction
    locator: Text


class CorporateEvent(Observation):
    instrument: Key
    kind: Literal["dividend", "split", "cost"]
    # Utdelning/kostnad i SEK per andel före eventuell split samma dag. Split är nya/gamla andelar.
    amount: Positive


class EventCoverage(Observation):
    instrument: Key
    starts_on: date
    ends_on: date

    @model_validator(mode="after")
    def check_period(self) -> EventCoverage:
        if not self.starts_on < self.ends_on <= self.observed_at.date():
            raise ValueError("Fel period för händelsetäckning.")
        return self


class PortfolioSnapshot(Observation):
    nav_sek: Positive
    cash_sek: Nonnegative
    fund_values_sek: dict[Key, Nonnegative]

    @model_validator(mode="after")
    def reconcile(self) -> PortfolioSnapshot:
        if sum(self.fund_values_sek.values(), self.cash_sek) != self.nav_sek:
            raise ValueError("Fondvärden och kassa stämmer inte av mot NAV.")
        return self


class Package(Record):
    format: Literal["capital-sources-v1"] = "capital-sources-v1"
    case_id: Key
    scenario: Key
    portfolio: Key
    effective_at: AwareDatetime
    supersedes: Digest | None = None
    correction_reason: Text | None = None
    sources: dict[Key, Source]
    instruments: dict[Key, Instrument]
    quotes: tuple[Quote, ...]
    reports: tuple[Report, ...]
    exposures: tuple[FundExposure, ...]
    events: tuple[CorporateEvent, ...]
    event_coverage: tuple[EventCoverage, ...]
    snapshot: PortfolioSnapshot

    @model_validator(mode="after")
    def check_references(self) -> Package:
        if bool(self.correction_reason) != bool(self.supersedes):
            raise ValueError("En rättelse kräver föregående versions-id och en motivering.")
        if not self.sources or not self.instruments:
            raise ValueError("Källor och instrument krävs.")
        if any(instrument.source not in self.sources for instrument in self.instruments.values()):
            raise ValueError("Instrumentet saknar källreferens.")
        records = (*self.quotes, *self.reports, *self.exposures, *self.events, *self.event_coverage, self.snapshot)
        if any(row.source not in self.sources for row in records):
            raise ValueError("Okänd källreferens.")
        instrument_keys = {row.instrument for row in records if row is not self.snapshot}
        instrument_keys.update(row.fund for row in self.exposures)
        instrument_keys.update(self.snapshot.fund_values_sek)
        if instrument_keys - self.instruments.keys():
            raise ValueError("Okänt instrument.")
        if any(self.instruments[row.instrument].price_kind != "unadjusted_close" for row in self.reports):
            raise ValueError("Bolagsrapporten måste avse den identifierade aktien.")
        if len({(row.instrument, row.period_end) for row in self.reports}) != len(self.reports):
            raise ValueError("En ändrad kvartalsrapport kräver en ny paketversion.")
        if any(row.period_end > row.observed_at.date() for row in self.reports):
            raise ValueError("Rapportperioden slutar efter rapportens observationstid.")
        if any(self.instruments[fund].price_kind != "unadjusted_nav" for fund in self.snapshot.fund_values_sek):
            raise ValueError("Det diagnostiska fondinnehavet kräver NAV-instrument.")
        if any(self.instruments[row.fund].price_kind != "unadjusted_nav" for row in self.exposures):
            raise ValueError("Genomlysning kräver ett identifierat fondinstrument.")
        if any(self.instruments[row.instrument].price_kind != "unadjusted_close" for row in self.events):
            raise ValueError("Separata händelser stöds bara för ojusterade aktiekurser.")
        event_keys = {(row.instrument, row.observed_at.date(), row.kind) for row in self.events}
        if len(event_keys) != len(self.events):
            raise ValueError("Dubbla bolagshändelser av samma typ måste stämmas av till en rad per dag.")
        return self
