"""Avstämning av en avgränsad paper trading-månad i SEK."""

from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal

from models import Portfolio, PortfolioHolding, Trade
from services.paper_portfolio import ClosingPrice, value_portfolio
from services.valuation_extract import month_end
from utils.checksums import canonical_hash

ZERO = Decimal(0)
CENT = Decimal("0.01")
METHOD = "capital-month-twr-v1"


class MonthError(ValueError):
    """Ofullständigt eller ej avstämt kapitalunderlag."""


@dataclass(frozen=True)
class Funding:
    kind: Literal["insurance", "company", "suspense", "inheritance_pool", "liability"]
    source: str
    available_sek: Decimal
    invested_sek: Decimal = ZERO
    transfer: str | None = None


@dataclass(frozen=True)
class CashFlow:
    kind: Literal["premium", "pension", "tax"]
    origin: str
    evidence: str
    settlement: date
    amount_sek: Decimal


@dataclass(frozen=True)
class Mark:
    at: datetime
    known_at: datetime
    prices: dict[str, ClosingPrice]
    price_date: date | None = None


@dataclass(frozen=True)
class Statement:
    source: str
    cash_sek: Decimal
    receivable_sek: Decimal
    payable_sek: Decimal
    positions: dict[str, Decimal]


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _check_money(amount: Decimal) -> None:
    if not amount.is_finite() or _money(amount) != amount:
        raise MonthError("SEK-beloppet måste anges i hela ören.")


def _funding_total(funding: tuple[Funding, ...]) -> Decimal:
    expected = {"insurance", "company", "suspense", "inheritance_pool", "liability"}
    if {row.kind for row in funding} != expected or len(funding) != len(expected):
        raise MonthError("Öppningen saknar separata avstämningsposter per finansieringskälla.")
    for row in funding:
        _check_money(row.available_sek)
        _check_money(row.invested_sek)
        if not row.source.strip() or not ZERO <= row.invested_sek <= row.available_sek:
            raise MonthError("Felaktig källreferens eller finansieringssumma i öppningen.")
        if row.invested_sek and (row.kind != "insurance" or not (row.transfer or "").strip()):
            raise MonthError("Kundkollektivets portfölj kräver en egen överföring av försäkringskapital.")
    return sum((row.invested_sek for row in funding), ZERO)


def _flows(month: date, rows: tuple[CashFlow, ...]) -> tuple[CashFlow, ...]:
    unique = {}
    evidence = {}
    end = month_end(month)
    for row in rows:
        _check_money(row.amount_sek)
        if (
            not row.origin.strip() or not row.evidence.strip() or not month <= row.settlement <= end
            or row.kind not in {"premium", "pension", "tax"}
            or (row.amount_sek <= ZERO if row.kind == "premium" else row.amount_sek >= ZERO)
        ):
            raise MonthError("Otillåtet eller ofullständigt kassaflöde för perioden.")
        key = (row.kind, row.origin)
        if unique.setdefault(key, row) != row or evidence.setdefault(row.evidence, key) != key:
            raise MonthError(f"Motstridiga överföringsverifikationer för {row.origin}.")
    return tuple(sorted(unique.values(), key=lambda row: (row.settlement, row.kind, row.origin)))


def _statement(mark, statement: Statement, value, external_cash: Decimal) -> None:
    if not statement.source.strip():
        raise MonthError("Oberoende kassa- och innehavsunderlag saknas.")
    if (
        statement.cash_sek != value.settled_cash_sek + external_cash
        or statement.receivable_sek != value.receivable_sek
        or statement.payable_sek != value.payable_sek
        or statement.positions != value.quantities
    ):
        raise MonthError(f"Oförklarad differens mot kassa eller innehav per {mark.at.date()}.")


def _trade_rows(portfolio: Portfolio, opening: date, end: date) -> list[dict]:
    rows = []
    for holding in portfolio.holdings:
        for trade in holding.trades:
            if trade.executed_at is None:
                if trade.approved_at is not None and trade.approved_at.date() <= end and trade.valid_until.date() >= opening:
                    raise MonthError("En ej avslutad godkänd order behöver avstämmas före leverans.")
                continue
            if trade.executed_at.date() > end:
                continue
            settlement = trade.execution_basis.get("settlement_date")
            if not (trade.approved_at and trade.approved_by and trade.approved_proposal_hash and settlement):
                raise MonthError("Utförd affär saknar besluts- eller likvidkvittens.")
            if trade.rejected_at is not None and trade.rejected_at.date() <= end:
                raise MonthError("Rättad affär kräver en ny avstämd källbild.")
            rows.append({
                "instrument": holding.instrument_key, "date": trade.executed_at.date(),
                "executed_at": trade.executed_at, "approved_at": trade.approved_at,
                "settlement": date.fromisoformat(settlement), "recorded_at": trade.execution_basis.get("recorded_at"),
                "signed_quantity": trade.quantity if trade.side == "buy" else -trade.quantity,
                "signed_gross": trade.gross_sek if trade.side == "buy" else -trade.gross_sek,
                "cost": trade.cost_sek, "decision": trade.approved_proposal_hash, "actor": trade.approved_by,
                "group": trade.order_group_reference, "execution_price": trade.execution_price_basis,
                "opening": trade.executed_at.date() <= opening,
            })
    if len({row["decision"] for row in rows}) != len(rows):
        raise MonthError("Affärskvittensen förekommer flera gånger.")
    return sorted(rows, key=lambda row: (row["date"], row["instrument"], row["decision"]))


def reconcile_month(
    portfolio: Portfolio, month: date, *, funding: tuple[Funding, ...], flows: tuple[CashFlow, ...],
    marks: tuple[Mark, ...], opening: Statement, closing: Statement, source_refs: dict[str, str],
    previous: dict | None = None, correction: str | None = None,
) -> dict:
    """Värdera före dagens externa likvider och länka avkastningen efter varje flödesdag."""
    if month.day != 1 or portfolio.base_currency != "SEK":
        raise MonthError("Perioden måste vara en kalendermånad i SEK.")
    if set(source_refs) != {"premium", "pension", "tax", "prices", "cutoff"} or not all(
        ref.strip() for ref in source_refs.values()
    ):
        raise MonthError("Låst källtäckning saknas för marknadsdata, externa flöden eller stoppunkt.")
    start = month - timedelta(days=1)
    end = month_end(month)
    flow_rows = _flows(month, flows)
    trades = _trade_rows(portfolio, start, end)
    mark_dates = [mark.at.date() for mark in marks]
    required = {start, end}
    required.update(row.settlement for row in flow_rows)
    required.update(row[key] for row in trades for key in ("date", "settlement") if start < row[key] <= end)
    if (mark_dates != sorted(set(mark_dates)) or not required.issubset(mark_dates)
            or any(not start <= day <= end for day in mark_dates)):
        raise MonthError("Värdering saknas för öppning, stängning, affär eller externt flöde.")
    for mark in marks:
        if mark.at.tzinfo is None or mark.known_at.tzinfo is None or mark.known_at < mark.at:
            raise MonthError("Värderingen saknar en giltig tidsgräns.")

    locked_values = [
        value_portfolio(portfolio, mark.prices, mark.at, price_date=mark.price_date, known_at=mark.known_at)
        for mark in marks
    ]
    initial = locked_values[0]
    _statement(marks[0], opening, initial, ZERO)
    if _funding_total(funding) != initial.nav_sek:
        raise MonthError("Öppningens finansiering stämmer inte mot ingående NAV.")
    cumulative = sum((row.amount_sek for row in flow_rows), ZERO)
    _statement(marks[-1], closing, locked_values[-1], cumulative)
    with localcontext() as ctx:
        ctx.prec = 42
        days = _bridge(marks, locked_values, trades, flow_rows)
        factor = Decimal(1)
        for day in days:
            factor *= day["nav_before_flow_sek"] / day["prior_nav_sek"]
        rate = factor - 1
    version, replaces = 1, None
    if previous is not None:
        prior = verify_month(previous)
        if prior["period"] != month.isoformat() or prior["portfolio"] != portfolio.scenario_code or not (correction or "").strip():
            raise MonthError("Rättelsen kräver samma månad och portfölj, och en motivering.")
        version, replaces = prior["version"] + 1, previous["checksum"]
    elif correction is not None:
        raise MonthError("Rättelsen saknar den tidigare låsta versionen.")
    body = {
        "method": METHOD, "currency": "SEK", "period": month.isoformat(), "portfolio": portfolio.scenario_code,
        "version": version, "replaces": replaces, "correction": correction, "sources": source_refs,
        "funding": [asdict(row) for row in sorted(funding, key=lambda row: row.kind)],
        "portfolio_cash_basis_sek": portfolio.opening_cash_sek,
        "guideline_checksum": portfolio.guideline_hash,
        "settlement_model": portfolio.settlement_model,
        "holdings": {item.instrument_key: item.allocation_bucket for item in portfolio.holdings},
        "flows": [asdict(row) for row in flow_rows], "trades": trades,
        "marks": [{**asdict(mark), "prices": {key: quote.basis() for key, quote in mark.prices.items()}} for mark in marks],
        "opening": asdict(opening), "closing": asdict(closing), "bridge": days,
        "opening_nav_sek": initial.nav_sek, "closing_nav_sek": locked_values[-1].nav_sek + cumulative,
        "twr": rate, "twr_definition": "Efter direkta placeringskostnader, före produktavgift och avkastningsskatt.",
    }
    return {"body": body, "checksum": canonical_hash(body)}


def _bridge(marks, values, trades, flows) -> list[dict]:
    rows = []
    external = ZERO
    for old_mark, mark, old, current in zip(marks, marks[1:], values, values[1:]):
        today = mark.at.date()
        fills = [t for t in trades if t["date"] == today]
        quantities = old.quantities.copy()
        for fill in fills:
            quantities[fill["instrument"]] += fill["signed_quantity"]
        if quantities != current.quantities:
            raise MonthError(f"Affärskvittenserna förklarar inte innehaven per {today}.")
        price_effect = sum((
            units * (mark.prices[key].price_sek - old_mark.prices[key].price_sek)
            for key, units in old.quantities.items()
        ), ZERO)
        execution = sum((
            fill["signed_quantity"] * mark.prices[fill["instrument"]].price_sek - fill["signed_gross"]
            for fill in fills
        ), ZERO)
        # Avrundning härleds ur instrumentens värden, oberoende av kassaförändringen.
        rounding = sum((
            current.market_values_sek[key] - quantities[key] * mark.prices[key].price_sek
            - old.market_values_sek[key] + old.quantities[key] * old_mark.prices[key].price_sek
            for key in quantities
        ), ZERO)
        cost = sum((fill["cost"] for fill in fills), ZERO)
        prior, before = old.nav_sek + external, current.nav_sek + external
        if prior + price_effect + execution + rounding - cost != before:
            raise MonthError(f"Oförklarad differens i NAV-bryggan per {today}.")
        amounts = {kind: sum((r.amount_sek for r in flows if r.kind == kind and r.settlement == today), ZERO)
                   for kind in ("premium", "pension", "tax")}
        external += sum(amounts.values(), ZERO)
        after = current.nav_sek + external
        free = current.free_cash_sek + external
        if min(prior, before, after) <= ZERO or free < ZERO:
            raise MonthError(f"Ogiltig avkastningsbas eller otillräcklig fri kassa per {today}.")
        rows.append({
            "date": today, "prior_nav_sek": prior, "nav_before_flow_sek": before, "nav_after_flow_sek": after,
            "price_effect_sek": price_effect, "execution_effect_sek": execution, "rounding_sek": rounding,
            "direct_cost_sek": -cost, "external_flows_sek": amounts, "free_cash_sek": free,
            "receivable_sek": current.receivable_sek, "payable_sek": current.payable_sek,
        })
    return rows


def verify_month(record: dict) -> dict:
    body = record.get("body")
    if not isinstance(body, dict) or body.get("method") != METHOD or canonical_hash(body) != record.get("checksum"):
        raise MonthError("Månadsunderlagets kontrollsumma eller metod stämmer inte.")
    return body


def replay_month(record: dict, *, previous: dict | None = None) -> dict:
    """Återskapa beräkningen ur en JSON-läst låsning, utan databas eller kursanrop."""
    body = verify_month(record)
    if body["replaces"] != (previous or {}).get("checksum"):
        raise MonthError("Månadsunderlaget kräver föregående version för återspelning.")
    portfolio = Portfolio(
        scenario_code=body["portfolio"], opening_cash_sek=Decimal(body["portfolio_cash_basis_sek"]),
        settlement_model=body["settlement_model"], base_currency=body["currency"],
        guideline_hash=body["guideline_checksum"],
    )
    holdings = {
        key: PortfolioHolding(instrument_key=key, price_currency="SEK", allocation_bucket=bucket)
        for key, bucket in body["holdings"].items()
    }
    portfolio.holdings = list(holdings.values())
    for row in body["trades"]:
        quantity, gross = Decimal(row["signed_quantity"]), Decimal(row["signed_gross"])
        holdings[row["instrument"]].trades.append(Trade(
            side="buy" if quantity > ZERO else "sell", quantity=abs(quantity), gross_sek=abs(gross),
            cost_sek=Decimal(row["cost"]), executed_at=datetime.fromisoformat(str(row["executed_at"])),
            approved_at=datetime.fromisoformat(str(row["approved_at"])), approved_by=row["actor"],
            approved_proposal_hash=row["decision"], order_group_reference=row["group"],
            execution_price_basis=row["execution_price"], status="executed",
            execution_basis={"settlement_date": str(row["settlement"]), "recorded_at": row["recorded_at"]},
        ))
    marks = tuple(Mark(
        datetime.fromisoformat(str(row["at"])), datetime.fromisoformat(str(row["known_at"])),
        {key: ClosingPrice(
            key, datetime.fromisoformat(quote["observed_at"]), Decimal(quote["price"]), quote["source"],
            datetime.fromisoformat(quote["available_at"]) if "available_at" in quote else None,
            quote.get("price_kind"),
        ) for key, quote in row["prices"].items()},
        date.fromisoformat(str(row["price_date"])) if row["price_date"] else None,
    ) for row in body["marks"])
    funding = tuple(Funding(
        row["kind"], row["source"], Decimal(row["available_sek"]), Decimal(row["invested_sek"]), row["transfer"],
    ) for row in body["funding"])
    flows = tuple(CashFlow(
        row["kind"], row["origin"], row["evidence"], date.fromisoformat(str(row["settlement"])),
        Decimal(row["amount_sek"]),
    ) for row in body["flows"])

    def statement(row):
        return Statement(
            row["source"], Decimal(row["cash_sek"]), Decimal(row["receivable_sek"]), Decimal(row["payable_sek"]),
            {key: Decimal(qty) for key, qty in row["positions"].items()},
        )

    replayed = reconcile_month(
        portfolio, date.fromisoformat(body["period"]), funding=funding, flows=flows, marks=marks,
        opening=statement(body["opening"]), closing=statement(body["closing"]), source_refs=body["sources"],
        previous=previous, correction=body["correction"],
    )
    if replayed["checksum"] != record["checksum"]:
        raise MonthError("Återspelningen gav ett annat månadsunderlag.")
    return replayed
