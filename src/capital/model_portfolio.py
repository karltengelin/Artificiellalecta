"""Fristående kapitalmodell med avstämd öppning och daterat bolagsregister."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import UTC, date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, model_validator
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, selectinload

from capital.sources import PortfolioSnapshot, Record, Text
from models import Base, Portfolio, PortfolioHolding, Trade
from services.errors import ConflictError, InvalidInputError
from services.paper_portfolio import ClosingPrice, value_portfolio
from utils.checksums import canonical_hash

SCHEME = "certa-modellportfolj-v1"
SCENARIO = "CERTA-SIM-BOLAGSBEVAKNING-01"
ACTIVE_SCENARIO = "CERTA-SIM-AKTIV-01"
ACTIVE_INPUT = Path(__file__).resolve().parents[2] / "data/examples/capital_active_portfolio.json"
SOURCE = "syntetisk-oppningskurs-v1"
DEFAULT_INPUT = Path(__file__).resolve().parents[2] / "data/examples/capital_model_portfolio.json"
ISIN = Annotated[str, Field(pattern=r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$", max_length=12)]
SEK = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]
Pct = Annotated[Decimal, Field(gt=0, le=100)]
TABLES = (Portfolio.__table__, PortfolioHolding.__table__, Trade.__table__)


class Fund(Record):
    isin: ISIN
    name: Text
    bucket: Literal["sek_fixed_income", "global_equity", "swedish_equity"]
    price_sek: SEK


class Stock(Record):
    isin: ISIN
    name: Text
    bucket: Literal["swedish_equity"] = "swedish_equity"
    price_sek: SEK


class ModelSnapshot(PortfolioSnapshot):
    stock_values_sek: dict[ISIN, SEK] = Field(default_factory=dict)

    @property
    def position_values_sek(self):
        return self.fund_values_sek | self.stock_values_sek

    @model_validator(mode="after")
    def reconcile(self):
        if self.fund_values_sek.keys() & self.stock_values_sek.keys() or (
            sum(self.position_values_sek.values(), self.cash_sek) != self.nav_sek
        ):
            raise ValueError("Positioner och kassa stämmer inte av mot NAV.")
        return self


class Company(Record):
    isin: ISIN
    name: Text
    purpose: Text


class Exposure(Record):
    fund_isin: ISIN
    instrument_isin: ISIN
    as_of: date
    verified_on: date
    weight_pct: Pct
    source_title: Text
    source_url: str
    locator: Text

    @model_validator(mode="after")
    def check_dates(self):
        if self.verified_on < self.as_of:
            raise ValueError("Källverifiering kan inte föregå innehavsdagen.")
        return self


class ModelInput(Record):
    scenario: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")]
    name: Annotated[str, Field(min_length=1, max_length=200)]
    snapshot: ModelSnapshot
    funds: Annotated[tuple[Fund, ...], Field(min_length=1, max_length=64)]
    stocks: tuple[Stock, ...] = ()
    companies: tuple[Company, ...]
    exposures: tuple[Exposure, ...]

    @property
    def instruments(self):
        return (*self.funds, *self.stocks)

    @model_validator(mode="after")
    def check_references(self):
        funds = {fund.isin: fund for fund in self.funds}
        companies = {company.isin for company in self.companies}
        stocks = {stock.isin for stock in self.stocks}
        if len(funds) != len(self.funds) or funds.keys() != self.snapshot.fund_values_sek.keys():
            raise ValueError("Fondregistret stämmer inte med öppningsbilden.")
        if len(stocks) != len(self.stocks) or stocks != self.snapshot.stock_values_sek.keys() or stocks - companies:
            raise ValueError("Aktiepositionerna kräver registrerade aktieserier och verifierade öppningsbelopp.")
        if len(self.instruments) > 64:
            raise ValueError("Modellportföljen överskrider läsgränsen.")
        if len(companies) != len(self.companies) or companies & funds.keys():
            raise ValueError("Bolag och fonder måste ha entydiga instrument-ID.")
        keys = {(row.fund_isin, row.instrument_isin, row.as_of) for row in self.exposures}
        if len(keys) != len(self.exposures) or any(row.fund_isin not in funds or row.instrument_isin not in companies
                                                    for row in self.exposures):
            raise ValueError("Fondraderna kräver unika datum och registrerade instrument.")
        for item in self.instruments:
            value = self.snapshot.position_values_sek[item.isin]
            quantity = value / item.price_sek
            precision = Decimal(1) if isinstance(item, Stock) else Decimal("0.0001")
            if value <= 0 or quantity != quantity.quantize(precision):
                raise ValueError("Öppningen kräver hela aktier och högst fyra fondandelsdecimaler.")
        return self


@dataclass(frozen=True)
class Opening:
    model: ModelInput
    decision: str
    version: str
    entries: tuple[dict, ...]


def load_model(path: Path) -> ModelInput:
    with path.open("rb") as file:
        raw = file.read(1_000_001)
    if len(raw) > 1_000_000:
        raise InvalidInputError("Modellunderlaget är för stort.")
    return ModelInput.model_validate_json(raw)


def _opening_basis(model):
    basis = model.model_dump(mode="json", exclude={"companies", "exposures"})
    if not model.stocks:
        basis.pop("stocks")
        basis["snapshot"].pop("stock_values_sek")
    return basis


def _catalog(model):
    return model.model_dump(mode="json", include={"companies", "exposures"})


def _opening_trade(holding, quantity, quote, start, decision, actor):
    gross = quantity * quote.price_sek
    lock = canonical_hash({"instrument": holding.instrument_key, "quantity": quantity, "quote": quote.basis(),
                           "decision": decision})
    return Trade(
        side="buy", status="executed", quantity=quantity, limit_price=quote.price_sek, max_cost_sek=Decimal(0),
        max_cash_sek=gross, proposed_at=start, valid_until=quote.observed_at, proposed_by=actor, proposer_type="human",
        reason="Avstämd öppningsposition i den fristående simuleringen.", proposal_hash=lock,
        proposal_price_basis=quote.basis(), proposal_basis={"opening_inventory": True}, approved_at=start,
        approved_by=actor, approval_role="simulated_operator", approved_proposal_hash=lock,
        approval_basis={"opening_inventory": True, "decision_reference": decision},
        executed_at=quote.observed_at, execution_price=quote.price_sek, execution_fx_rate=Decimal(1),
        gross_sek=gross, cost_sek=Decimal(0), execution_price_basis=quote.basis(),
        execution_basis={"opening_inventory": True, "synthetic": True,
                         "settlement_date": quote.observed_at.date().isoformat()},
    )


def publish_opening(session: Session, model: ModelInput, *, decision: str, actor: str) -> Opening:
    """Boka en avstämd öppning i anroparens transaktion. Senare publicering får lägga till källrader."""
    decision, actor = decision.strip(), actor.strip()
    if not (1 <= len(decision) <= 160 and 1 <= len(actor) <= 100):
        raise InvalidInputError("Öppningen kräver verifierad operatör och beslutsreferens.")
    opening = _opening_basis(model)
    catalog = _catalog(model)
    portfolio = session.scalar(select(Portfolio).where(Portfolio.scenario_code == model.scenario).with_for_update())
    if portfolio is not None:
        previous = portfolio.scenario_basis
        if previous.get("kind") != SCHEME or previous.get("opening") != opening or portfolio.funding_basis.get(
            "decision_reference"
        ) != decision:
            raise ConflictError("Portföljens öppning eller beslut skiljer sig från den sparade öppningen.")
        if any(row not in catalog[key] for key, records in previous["catalog"].items() for row in records):
            raise ConflictError("Befintliga bolag och daterade källrader måste finnas kvar i registret.")
        if catalog != previous["catalog"]:
            portfolio.scenario_basis = previous | {"catalog": catalog}
    else:
        snapshot = model.snapshot
        observed = snapshot.observed_at.astimezone(UTC)
        start = observed - timedelta(minutes=1)
        funding = {"source": "synthetic_fixture", "scenario": model.scenario, "currency": "SEK",
                   "amount_sek": format(snapshot.nav_sek, "f"), "simulated_date": snapshot.observed_at.date().isoformat(),
                   "decision_reference": decision}
        active = model.scenario == ACTIVE_SCENARIO
        guideline = {"reference": "SD-KAP-SIM-001" if active else "SD-KAP-001",
                     "version": "0.1", "purpose": "syntetiskt diagnostiskt prov"}
        scenario_basis = {"kind": SCHEME, "opening": opening, "catalog": catalog}
        if active:
            from capital.active_orders import POLICY_HASH

            scenario_basis["settlement_days"] = 2
        portfolio = Portfolio(
            scenario_code=model.scenario, name=model.name, scenario_description="Fristående modellportfölj i Certa",
            starts_at=start, opening_cash_sek=snapshot.nav_sek, funding_basis=funding | {"checksum": canonical_hash(funding)},
            guideline_reference=guideline["reference"], guideline_version=guideline["version"],
            guideline_hash=POLICY_HASH if active else canonical_hash(guideline),
            settlement_model="bank_days_simulated" if active else "instant_simulated",
            scenario_basis=scenario_basis,
        )
        quotes = {}
        for item in model.instruments:
            basis = {"isin": item.isin, "synthetic": True}
            holding = PortfolioHolding(
                instrument_key=item.isin, name=item.name, allocation_bucket=item.bucket, price_currency="SEK",
                instrument_basis_reference=SOURCE, instrument_basis_hash=canonical_hash(basis), instrument_basis=basis,
            )
            quote = ClosingPrice(item.isin, observed, item.price_sek, SOURCE)
            quotes[item.isin] = quote
            holding.trades.append(_opening_trade(holding, snapshot.position_values_sek[item.isin] / item.price_sek,
                                                 quote, start, decision, actor))
            portfolio.holdings.append(holding)
        value = value_portfolio(portfolio, quotes, observed)
        if (value.market_values_sek, value.nav_sek, value.free_cash_sek) != (
            snapshot.position_values_sek, snapshot.nav_sek, snapshot.cash_sek
        ):
            raise InvalidInputError("Den bokade öppningen stämmer inte med modellunderlaget.")
        session.add(portfolio)
    session.flush()
    return read_opening(session, model.scenario)


def read_opening(session: Session, scenario: str) -> Opening:
    """Används av provkörning och separat avstämning med behörig session."""
    portfolio = session.scalar(select(Portfolio).where(Portfolio.scenario_code == scenario).options(
        selectinload(Portfolio.holdings).selectinload(PortfolioHolding.trades)))
    if not portfolio or portfolio.scenario_basis.get("kind") != SCHEME:
        raise InvalidInputError("Den valda modellportföljens öppning saknas.")
    entries = [
        {"instrument": holding.instrument_key, "name": holding.name, "bucket": holding.allocation_bucket,
         "quantity": trade.quantity, "price": trade.execution_price, "gross": trade.gross_sek, "cost": trade.cost_sek}
        for holding in portfolio.holdings for trade in holding.trades
        if trade.status == "executed" and trade.side == "buy" and (trade.approval_basis or {}).get("opening_inventory") is True
    ]
    return validate_opening(portfolio.scenario_basis, portfolio.funding_basis, portfolio.opening_cash_sek, entries)


def validate_opening(basis, funding, funded_sek, entries):
    model = ModelInput.model_validate(basis["opening"] | basis["catalog"])
    decision = funding["decision_reference"]
    if (basis.get("kind") != SCHEME or funding["scenario"] != model.scenario or funding["currency"] != "SEK"
            or funding.get("checksum") != canonical_hash({key: value for key, value in funding.items() if key != "checksum"})
            or Decimal(funding["amount_sek"]) != funded_sek
            or funding["simulated_date"] != model.snapshot.observed_at.date().isoformat()
            or not isinstance(decision, str) or not decision.strip()):
        raise InvalidInputError("Finansieringskvittot stämmer inte.")
    by_isin = {row["instrument"]: row for row in entries}
    if len(by_isin) != len(entries) or by_isin.keys() != model.snapshot.position_values_sek.keys():
        raise InvalidInputError("Öppningsjournalen saknar entydiga positioner.")
    for item in model.instruments:
        row = by_isin[item.isin]
        if (row["bucket"] != item.bucket or row["name"] != item.name or row["cost"] != 0
                or row["price"] != item.price_sek or row["quantity"] * row["price"] != row["gross"]
                or row["gross"] != model.snapshot.position_values_sek[item.isin]):
            raise InvalidInputError("Depåposten stämmer inte med öppningsunderlaget.")
    if (funded_sek != model.snapshot.nav_sek
            or funded_sek - sum(row["gross"] for row in entries) != model.snapshot.cash_sek):
        raise InvalidInputError("Öppningskassan stämmer inte med kapitaljournalen.")
    revision = canonical_hash({"opening": basis["opening"], "catalog": basis["catalog"], "funding": funding})
    return Opening(model, decision, revision, tuple(by_isin[key] for key in sorted(by_isin)))


def main():
    parser = argparse.ArgumentParser(description="Boka modellportföljen i en isolerad lokal SQLite-databas.")
    parser.add_argument("--sqlite", type=Path, required=True)
    parser.add_argument("--underlag", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--beslut", required=True)
    parser.add_argument("--operator", required=True)
    args = parser.parse_args()
    if args.sqlite.suffix != ".sqlite3" or not re.fullmatch(r"[a-z0-9_.-]+", args.sqlite.stem):
        parser.error("Ange en provfil med ändelsen .sqlite3.")
    model = load_model(args.underlag)
    engine = create_engine("sqlite:///" + args.sqlite.resolve().as_posix())
    try:
        Base.metadata.create_all(engine, tables=TABLES)
        with Session(engine) as session, session.begin():
            opening = publish_opening(session, model, decision=args.beslut, actor=args.operator)
        print(f"{model.scenario}: NAV {model.snapshot.nav_sek} SEK, fri kassa {model.snapshot.cash_sek} SEK, "
              f"{len(model.companies)} aktieserier, version {opening.version}.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
