"""Import och återspelning av det avgränsade NAV-provet för oktober 2025."""

from __future__ import annotations

import csv
import json
import os
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path
from tempfile import mkstemp
from zoneinfo import ZoneInfo

from models import Portfolio, PortfolioHolding, Trade
from services.errors import InvalidInputError
from services.paper_portfolio import CENT, UNIT, ClosingPrice
from simulation.paper_portfolio_month import OPENING_CASH, replay_paper_month
from utils.bank_calendar import is_bank_day, next_bank_day
from utils.checksums import canonical_hash

GUIDELINE_PATH = Path(__file__).resolve().parents[2] / "05_styrdokument/03_riktlinjer/placeringsriktlinje.md"
GUIDELINE_REFERENCE = "SD-KAP-001"
GUIDELINE_VERSION = "0.1"
ANCHOR = date(2025, 9, 30)
LAST_DAY = date(2025, 10, 31)
DECISION_DAY = date(2025, 10, 15)
STOCKHOLM = ZoneInfo("Europe/Stockholm")
FORMAT = "paper-nav-2025-10-v1"
INSTRUMENTS = {
    "SE0000739187": ("AMF Räntefond Lång", "574293", "sek_fixed_income", Decimal("0.49")),
    "SE0000862278": ("AMF Aktiefond Global", "908277", "global_equity", Decimal("0.25")),
    "SE0000739195": ("AMF Aktiefond Sverige", "681783", "swedish_equity", Decimal("0.10")),
}
SOURCE = {
    "label": "Bearbetad statistik från Pensionsmyndighetens webbplats",
    "workbook": "Fondandelskurser 2025, Kvartal 3 och Kvartal 4",
    "url": "https://www.pensionsmyndigheten.se/content/dam/pensionsmyndigheten/blanketter---broschyrer---faktablad/"
           "statistik/premiepension/fonddata/historiska-fondkurser/Fondandelskurser%202025.xlsx",
    "terms_url": "https://www.pensionsmyndigheten.se/statistik-och-rapporter/statistik/anvandningsvillkor",
    "price_kind": "unadjusted_fund_nav_sek",
    "availability": "Kl. 08.00 Europe/Stockholm tredje svenska bankdagen efter kursdatum (antagande)",
}
EVENTS_REVIEW = {
    "assumption": "Inga utbetalningar till andelsägare, andelssplittar eller fondfusioner i provperioden.",
    "evidence": "https://www.amf.se/globalassets/pdf/rapporter/fonder/senaste-rapport/arsberattelse_amf_fonder.pdf",
}
CSV_FIELDS = ("instrument", "date", "currency", "price")
_calendar_days = (ANCHOR + timedelta(days=offset) for offset in range((LAST_DAY - ANCHOR).days + 1))
QUOTE_DAYS = tuple(filter(is_bank_day, _calendar_days))


def _market_at(day: date, clock: time) -> datetime:
    return datetime.combine(day, clock, tzinfo=STOCKHOLM).astimezone(UTC)


def _available_at(day: date) -> datetime:
    for _ in range(3):
        day = next_bank_day(day + timedelta(days=1))
    return _market_at(day, time(8))


@dataclass(frozen=True)
class LockedPrices:
    checksum: str
    workbook_checksum: str
    prices: dict[date, dict[str, ClosingPrice]]


def _validate_payload(data: dict) -> LockedPrices:
    if (
        data["format"] != FORMAT or data["source"] != SOURCE or data["events_review"] != EVENTS_REVIEW
        or not re.fullmatch(r"[0-9a-f]{64}", data["workbook_sha256"])
    ):
        raise InvalidInputError("Fel format, källmetadata, händelseantagande eller källfilens SHA-256.")
    prices: dict[date, dict[str, ClosingPrice]] = {day: {} for day in QUOTE_DAYS}
    for row in data["quotes"]:
        key, day_text, currency, price_text = row
        day = date.fromisoformat(day_text)
        if key not in INSTRUMENTS or day not in prices or day.isoformat() != day_text:
            raise InvalidInputError(f"Okänt instrument eller kursdatum: {key}, {day_text}.")
        if currency != "SEK":
            raise InvalidInputError(f"Fel valuta för {key} den {day}: {currency}.")
        if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", price_text) or Decimal(price_text) < CENT:
            raise InvalidInputError(f"Ogiltig SEK-kurs för {key} den {day}.")
        price = Decimal(price_text).quantize(CENT)
        previous = prices[day].get(key)
        if previous is not None:
            error = "Motsägande kurser" if previous.price_sek != price else "Dubbel kursrad"
            raise InvalidInputError(f"{error} för {key} den {day}.")
        prices[day][key] = ClosingPrice(
            key, _market_at(day, time(18)), price, SOURCE["label"], _available_at(day), SOURCE["price_kind"],
        )
    for day, quotes in prices.items():
        for key in INSTRUMENTS.keys() - quotes.keys():
            raise InvalidInputError(f"Obligatorisk kurs saknas för {key} den {day}.")
    return LockedPrices(canonical_hash(data), data["workbook_sha256"], prices)


def freeze_prices(csv_path: Path, locked_path: Path, workbook_sha256: str) -> str:
    """Validera användarens utdrag och skapa ett nytt, kontrollsummabundet underlag."""
    try:
        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            if tuple(next(reader, ())) != CSV_FIELDS:
                raise InvalidInputError("CSV-rubriker ska vara instrument,date,currency,price.")
            data = {
                "format": FORMAT, "source": SOURCE, "events_review": EVENTS_REVIEW,
                "workbook_sha256": workbook_sha256.lower(), "quotes": sorted(reader),
            }
        locked = _validate_payload(data)
        # En kanonisk rad per observation gör skillnader i årsfilen lätta att granska.
        data["quotes"] = sorted(
            [key, day.isoformat(), "SEK", str(quote.price_sek)]
            for day, quotes in locked.prices.items() for key, quote in quotes.items()
        )
        digest = canonical_hash(data)
        descriptor, staged = mkstemp(dir=locked_path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                json.dump({"sha256": digest, "data": data}, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            os.link(staged, locked_path)
        finally:
            Path(staged).unlink()
        return digest
    except (OSError, UnicodeError, csv.Error, ValueError, InvalidOperation) as exc:
        raise InvalidInputError(f"Prisimporten kunde inte slutföras: {exc}") from exc


def load_locked_prices(path: Path) -> LockedPrices:
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
        data = envelope["data"]
        if canonical_hash(data) != envelope["sha256"]:
            raise InvalidInputError("Prisunderlagets kontrollsumma stämmer inte.")
        return _validate_payload(data)
    except (OSError, KeyError, TypeError, ValueError, InvalidOperation) as exc:
        raise InvalidInputError(f"Det låsta prisunderlaget kunde inte läsas: {exc}") from exc


def run_historical_month(
    locked_path: Path, approval: str | None = None, operator: str | None = None,
) -> dict:
    market = load_locked_prices(locked_path)
    guideline = GUIDELINE_PATH.read_text(encoding="utf-8")
    header = f"**Dokument-ID:** {GUIDELINE_REFERENCE} | **Version:** {GUIDELINE_VERSION} |"
    if header not in guideline or "**Status:** Utkast för beslut" not in guideline:
        raise InvalidInputError("Historikprovet kräver beslutsutkastet SD-KAP-001 v0.1.")
    policy = {
        "reference": GUIDELINE_REFERENCE, "version": GUIDELINE_VERSION, "status": "draft",
        "document_sha256": sha256(guideline.encode("utf-8")).hexdigest(),
        "scenario_policy": "historical-nav-diagnostic-v1", "placement_mandate": False,
        "settlement_days": 3, "approval_clock_utc": "08:00",
    }
    decision_at = _market_at(DECISION_DAY, time(9))
    decision_day = max(day for day in QUOTE_DAYS if _available_at(day) <= decision_at)
    result = replay_paper_month(
        _opening_portfolio(market, policy), market.prices.__getitem__, QUOTE_DAYS[1:],
        decision_at, approval, operator, decision_price_date=decision_day,
        approval_clock=time.fromisoformat(policy["approval_clock_utc"]),
    )
    return result | {
        "scope": "diagnostic", "placement_mandate": False,
        "period": "2025-10", "opening_price_date": ANCHOR,
        "market_data_sha256": market.checksum, "workbook_sha256": market.workbook_checksum,
        "source": SOURCE, "events_review": EVENTS_REVIEW,
        "policy": policy, "policy_sha256": canonical_hash(policy),
        "instruments": {
            key: {"name": name, "fund_number": number, "bucket": bucket}
            for key, (name, number, bucket, _) in INSTRUMENTS.items()
        },
    }


def _opening_portfolio(market: LockedPrices, policy: dict) -> Portfolio:
    """Startinventariet är deklarerat med avveckling vid ingången."""
    start = _market_at(ANCHOR, time(9))
    portfolio = Portfolio(
        scenario_code=FORMAT, name="Diagnostisk historisk portföljmånad oktober 2025",
        scenario_description="Fristående portföljtest, ingen åtagandetäckning eller antaget placeringsmandat.",
        mode="paper", scenario_type="standalone", base_currency="SEK",
        settlement_model="bank_days_simulated", starts_at=start, opening_cash_sek=OPENING_CASH,
        funding_basis={"source": "synthetic_opening_inventory", "amount_sek": str(OPENING_CASH)},
        guideline_reference=policy["reference"], guideline_version=policy["version"],
        guideline_hash=canonical_hash(policy),
        scenario_basis={
            "settlement_days": policy["settlement_days"], "price_source": SOURCE["label"],
            "market_data_sha256": market.checksum,
        },
    )
    for key, (name, fund_number, bucket, weight) in INSTRUMENTS.items():
        quote = market.prices[ANCHOR][key]
        quantity = (OPENING_CASH * weight / quote.price_sek).quantize(UNIT, rounding=ROUND_DOWN)
        if not quantity:
            raise InvalidInputError(f"Startvikten för {key} ger ingen andel med provets storleksprecision.")
        gross = (quantity * quote.price_sek).quantize(CENT, rounding=ROUND_HALF_UP)
        basis = {"isin": key, "fund_number": fund_number, "bucket": bucket, "diagnostic": True}
        holding = PortfolioHolding(
            instrument_key=key, name=name, allocation_bucket=bucket, price_currency="SEK",
            instrument_basis_reference=SOURCE["workbook"], instrument_basis_hash=canonical_hash(basis),
            instrument_basis=basis,
        )
        opening_basis = {"opening_inventory": True, "market_data_sha256": market.checksum}
        opening_hash = canonical_hash(opening_basis | {"instrument": key, "quantity": quantity})
        holding.trades.append(Trade(
            side="buy", status="executed", quantity=quantity, limit_price=quote.price_sek,
            max_cost_sek=Decimal(0), max_cash_sek=gross, proposed_at=start,
            valid_until=quote.observed_at, proposed_by="opening_inventory", proposer_type="human",
            reason="Deklarerat och avvecklat startinventarium i det diagnostiska provet.",
            proposal_hash=opening_hash, proposal_price_basis={"source": "opening_inventory"},
            proposal_basis=opening_basis, approved_at=start, approved_by="opening_inventory",
            approval_role="simulation_fixture", approved_proposal_hash=opening_hash, approval_basis=opening_basis,
            executed_at=quote.observed_at, execution_price=quote.price_sek, execution_fx_rate=Decimal(1),
            gross_sek=gross, cost_sek=Decimal(0), execution_price_basis=quote.basis(),
            execution_basis=opening_basis | {"settlement_date": ANCHOR.isoformat()},
        ))
        portfolio.holdings.append(holding)
    return portfolio
