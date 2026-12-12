"""Lokal, versionslåst domäningång för kapitalets källdata."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha256
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, ValidationError

from capital.sources import CorporateEvent, Digest, EventCoverage, Key, Package, Quote, Record, Use
from services.errors import AccessDeniedError, BlockedError, ConflictError, InvalidInputError, NotFoundError

STOCKHOLM = ZoneInfo("Europe/Stockholm")
ENVIRONMENT = "paper_diagnostic"
OPERATIONS = {
    "publish": frozenset({"source_owner"}),
    "read": frozenset({"source_owner", "analyst", "portfolio_manager", "operator", "analyst_pod", "portfolio_pod"}),
}


def market_day(at: datetime) -> date:
    return at.astimezone(STOCKHOLM).date()


class Scope(Record):
    case_id: Key
    scenario: Key
    portfolio: Key


class ReadRequest(Record):
    scope: Scope
    as_of: AwareDatetime
    price_day: date
    version_id: Digest | None = None


@dataclass(frozen=True)
class CapitalAccess:
    """Mandat framtaget av betrodd anropskod, från session eller körprofil."""

    actor_id: str
    actor_type: Literal["human", "agent"]
    team: str
    environment: str
    role: str
    scopes: frozenset[tuple[str, str, str]]
    uses: frozenset[Use]


@dataclass(frozen=True)
class SourceVersion:
    version_id: str
    supersedes: str | None
    effective_at: datetime
    imported_at: datetime
    imported_by: str


@dataclass(frozen=True)
class PriceIssue:
    instrument: str
    expected_day: date
    status: Literal["missing", "stale"]
    latest_known_day: date | None


@dataclass(frozen=True)
class SourceView:
    version: SourceVersion
    request: ReadRequest
    data: Package
    price_issues: tuple[PriceIssue, ...]

    @property
    def quote_coverage_status(self) -> Literal["blocked", "complete"]:
        return "blocked" if self.price_issues else "complete"

    @property
    def order_data_status(self) -> Literal["blocked"]:
        return "blocked"  # Den diagnostiska gatewayen lämnar aldrig en bokningsbar prisgrund.


@dataclass(frozen=True)
class MarketObservations:
    quotes: tuple[Quote, ...]
    events: tuple[CorporateEvent, ...]
    event_coverage: tuple[EventCoverage, ...]


def _scope_key(scope: Scope | Package) -> tuple[str, str, str]:
    return scope.case_id, scope.scenario, scope.portfolio


def _utc(at: datetime) -> str:
    return at.astimezone(UTC).isoformat(timespec="microseconds")


def _parse(raw: bytes) -> Package:
    def unique_keys(pairs: list[tuple]) -> dict:
        values = dict(pairs)
        if len(values) != len(pairs):
            raise InvalidInputError("Dubbel JSON-nyckel i källpaketet.")
        return values

    try:
        # Validera rå JSON så att dubbla nycklar avvisas innan typmodellen läses.
        package = Package.model_validate(json.loads(raw, object_pairs_hook=unique_keys))
    except ValidationError as exc:
        # Lista fält och fel utan att återge inkommande värden.
        details = ". ".join(
            f"{'.'.join(map(str, error['loc']))}: {error['msg']}"
            for error in exc.errors(include_input=False, include_context=False, include_url=False)
        )
        raise InvalidInputError(f"Ogiltigt källpaket. {details}") from None
    except (ValueError, UnicodeError):
        raise InvalidInputError("Ogiltig JSON i källpaketet.") from None
    seen: dict[tuple[str, date], Quote] = {}
    for quote in package.quotes:
        instrument = package.instruments[quote.instrument]
        day = market_day(quote.observed_at)
        if quote.currency != instrument.currency:
            raise InvalidInputError(f"Fel valuta för {quote.instrument} den {day}.")
        if quote.price_kind != instrument.price_kind:
            raise InvalidInputError(f"Fel kurstyp för {quote.instrument} den {day}.")
        key = quote.instrument, day
        previous = seen.get(key)
        if previous is not None:
            problem = "Motsägande kursrader" if previous.value != quote.value else "Dubbel kursrad"
            raise InvalidInputError(f"{problem} för {quote.instrument} den {day}.")
        seen[key] = quote
    return package


class CapitalGateway:
    """SQLite-arkiv i den lokala diagnostiska miljön. Sökväg sätts av värdprogrammet."""

    def __init__(self, path: Path):
        self._path = path
        with closing(self._connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS capital_source_versions (
                    id TEXT PRIMARY KEY, supersedes TEXT UNIQUE REFERENCES capital_source_versions(id),
                    case_id TEXT NOT NULL, scenario TEXT NOT NULL, portfolio TEXT NOT NULL,
                    effective_at TEXT NOT NULL, imported_at TEXT NOT NULL, imported_by TEXT NOT NULL,
                    raw BLOB NOT NULL
                )
            """)
            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS capital_source_root
                ON capital_source_versions(case_id, scenario, portfolio) WHERE supersedes IS NULL
            """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    @staticmethod
    def _authorize(access: CapitalAccess, scope: Scope, operation: str, use: Use) -> None:
        agent_roles = {"analyst_pod", "portfolio_pod"}
        proper_actor = (
            access.actor_type == "agent" and access.role in agent_roles and use == "model"
        ) or (
            access.actor_type == "human" and access.role not in agent_roles and use != "model"
        )
        if (
            not access.actor_id.strip() or access.team != "kapital" or access.environment != ENVIRONMENT
            or not proper_actor or access.role not in OPERATIONS[operation] or use not in access.uses
            or _scope_key(scope) not in access.scopes
        ):
            raise AccessDeniedError(
                "Kapitalets källoperation saknar behörighet i denna miljö eller för denna resurs.",
                operation=operation, actor_id=access.actor_id,
            )

    def publish(self, scope: Scope, raw: bytes, access: CapitalAccess) -> SourceVersion:
        """Frys exakt manifestbyteföljd. Samma import ger tidigare kvittens."""
        self._authorize(access, scope, "publish", "human")
        package = _parse(raw)
        if _scope_key(package) != _scope_key(scope):
            raise InvalidInputError("Paketets identitet måste matcha den godkända resursen.")
        version = sha256(raw).hexdigest()
        effective_at = _utc(package.effective_at)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT * FROM capital_source_versions WHERE id = ?", (version,)).fetchone()
            if existing is not None:
                self._load(existing)
                return self._version(existing)
            current = self._latest(db, scope)
            if package.supersedes != (current["id"] if current else None):
                raise ConflictError("Rättelsen måste länka till källpaketets senaste version.")
            if current is not None and current["effective_at"] >= effective_at:
                raise ConflictError("En rättelse måste bli känd efter föregående version.")
            imported_at = datetime.now(UTC)
            db.execute("""
                INSERT INTO capital_source_versions
                    (id, supersedes, case_id, scenario, portfolio, effective_at, imported_at, imported_by, raw)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (version, package.supersedes, *_scope_key(scope), effective_at,
                  _utc(imported_at), access.actor_id, raw))
        return SourceVersion(version, package.supersedes, package.effective_at.astimezone(UTC),
                             imported_at, access.actor_id)

    @staticmethod
    def _latest(db: sqlite3.Connection, scope: Scope) -> sqlite3.Row | None:
        return db.execute("""
            SELECT * FROM capital_source_versions WHERE case_id = ? AND scenario = ? AND portfolio = ?
            ORDER BY effective_at DESC LIMIT 1
        """, _scope_key(scope)).fetchone()

    def head(self, scope: Scope, access: CapitalAccess) -> SourceVersion | None:
        self._authorize(access, scope, "read", "human")
        with closing(self._connect()) as db:
            row = self._latest(db, scope)
        if row is None:
            return None
        self._load(row)
        return self._version(row)

    @staticmethod
    def _version(row: sqlite3.Row) -> SourceVersion:
        return SourceVersion(
            row["id"], row["supersedes"], datetime.fromisoformat(row["effective_at"]),
            datetime.fromisoformat(row["imported_at"]), row["imported_by"],
        )

    @staticmethod
    def _load(row: sqlite3.Row) -> Package:
        raw = row["raw"]
        if sha256(raw).hexdigest() != row["id"]:
            raise InvalidInputError("Källpaketets kontrollsumma stämmer inte.")
        data = _parse(raw)
        if (
            _scope_key(data) != (row["case_id"], row["scenario"], row["portfolio"])
            or data.supersedes != row["supersedes"] or _utc(data.effective_at) != row["effective_at"]
        ):
            raise InvalidInputError("Källpaketets arkivmetadata stämmer inte.")
        return data

    def _select(self, request: ReadRequest) -> sqlite3.Row:
        args = (*_scope_key(request.scope), _utc(request.as_of))
        with closing(self._connect()) as db:
            row = db.execute("""
                SELECT * FROM capital_source_versions
                WHERE case_id = ? AND scenario = ? AND portfolio = ? AND effective_at <= ?
                AND (? IS NULL OR id = ?) ORDER BY effective_at DESC LIMIT 1
            """, (*args, request.version_id, request.version_id)).fetchone()
        if row is None:
            raise NotFoundError("Källversionen är otillgänglig vid den valda kunskapstidpunkten.")
        return row

    def source_bytes(self, request: ReadRequest, access: CapitalAccess) -> bytes:
        """Återskapa bytes bara vid tillåten export och när hela paketet är känt."""
        self._authorize(access, request.scope, "read", "export")
        row = self._select(request)
        data = self._load(row)
        view = self._view(request, data, self._version(row), access, "export")
        if view.data != data:
            raise BlockedError("Filens hela innehåll var ännu inte känt vid vald tidpunkt.")
        return row["raw"]

    def read(self, request: ReadRequest, access: CapitalAccess, *, use: Use = "human") -> SourceView:
        self._authorize(access, request.scope, "read", use)
        if access.role == "portfolio_pod":
            raise AccessDeniedError("Teamledaren får portföljprojektionen för sitt uppdrag.", operation="read",
                                    actor_id=access.actor_id)
        row = self._select(request)
        return self._view(request, self._load(row), self._version(row), access, use)

    @classmethod
    def read_reference(cls, request: ReadRequest, raw: bytes, access: CapitalAccess) -> SourceView:
        """Läs ett versionssatt referenspaket för mänsklig visning utan att skapa ett arkiv."""
        cls._authorize(access, request.scope, "read", "human")
        data = _parse(raw)
        digest = sha256(raw).hexdigest()
        if (_scope_key(data) != _scope_key(request.scope) or data.effective_at > request.as_of
                or (request.version_id is not None and request.version_id != digest)):
            raise NotFoundError("Det diagnostiska referenspaketet är otillgängligt vid vald tidpunkt.")
        version = SourceVersion(digest, data.supersedes, data.effective_at, data.effective_at, "repository")
        return cls._view(request, data, version, access, "human")

    def model_coverage(self, request: ReadRequest, access: CapitalAccess) -> dict:
        """Täckning utan att återge identitet eller innehåll från mänskliga källor."""
        self._authorize(access, request.scope, "read", "model")
        row = self._select(request)
        sources = self._load(row).sources
        known = {key: source for key, source in sources.items() if source.available_at <= request.as_of}
        allowed = {key: source.title for key, source in known.items() if "model" in source.permitted}
        return {"source_version": row["id"], "price_day": request.price_day.isoformat(),
                "model_sources": allowed, "restricted_count": len(known) - len(allowed)}

    def _model_observations(self, request: ReadRequest, access: CapitalAccess, role: str):
        self._authorize(access, request.scope, "read", "model")
        if access.role != role:
            raise AccessDeniedError("Underlaget kräver rätt kapitalroll.", operation="read", actor_id=access.actor_id)
        if request.price_day > market_day(request.as_of):
            raise InvalidInputError("Kursdagen ligger efter kunskapstidpunkten.")
        data = self._load(self._select(request))
        allowed = {key for key, source in data.sources.items()
                   if "model" in source.permitted and source.available_at <= request.as_of}
        return data, lambda row: row.source in allowed and row.available_at <= request.as_of

    def model_market(
        self, request: ReadRequest, access: CapitalAccess, instruments: tuple[str, str], start: date,
    ) -> MarketObservations:
        data, allowed = self._model_observations(request, access, "analyst_pod")

        def period(rows):
            return (row for row in rows if start <= market_day(row.observed_at) <= request.price_day)

        def select(rows):
            known = tuple(row for row in rows if row.instrument in instruments and row.available_at <= request.as_of
                          and data.sources[row.source].available_at <= request.as_of)
            if not all(map(allowed, known)):
                raise BlockedError("Kursberäkningen innehåller underlag som saknar modellrätt.")
            return known

        return MarketObservations(select(period(data.quotes)), select(period(data.events)), select(data.event_coverage))

    def model_portfolio(self, request: ReadRequest, access: CapitalAccess, instrument: str) -> dict:
        data, allowed = self._model_observations(request, access, "portfolio_pod")
        if not allowed(data.snapshot):
            raise BlockedError("Den daterade rapportportföljen saknar modellrätt.")
        permitted_instruments = {
            key for key, value in data.instruments.items()
            if "model" in data.sources[value.source].permitted and data.sources[value.source].available_at <= request.as_of
        }
        exposures = sorted(
            (row for row in data.exposures if row.instrument == instrument and row.fund in data.snapshot.fund_values_sek
             and allowed(row) and {row.fund, row.instrument} <= permitted_instruments),
            key=lambda row: (row.fund, row.observed_at),
        )
        snapshot = data.snapshot.model_dump(mode="json")
        snapshot["fund_values_sek"] = {key: value for key, value in snapshot["fund_values_sek"].items()
                                       if key in permitted_instruments}
        return {"report_snapshot": snapshot,
                "historical_fund_exposures": [row.model_dump(mode="json") for row in exposures],
                "current_exposure_status": "unverified"}

    @staticmethod
    def _view(
        request: ReadRequest, data: Package, version: SourceVersion, access: CapitalAccess, use: Use,
    ) -> SourceView:
        if request.price_day > market_day(request.as_of):
            raise InvalidInputError("Kursdagen ligger efter kunskapstidpunkten.")
        sources = {key: source for key, source in data.sources.items() if source.available_at <= request.as_of}
        if any(use not in source.permitted for source in sources.values()):
            raise AccessDeniedError(
                "Källvillkoren medger inte det begärda användningssättet.",
                operation="read", actor_id=access.actor_id,
            )
        instruments = {key: item for key, item in data.instruments.items() if item.source in sources}

        def known(row) -> bool:
            return row.available_at <= request.as_of and row.source in sources

        if not known(data.snapshot) or data.snapshot.fund_values_sek.keys() - instruments.keys():
            raise BlockedError("Den diagnostiska portföljbilden är ännu otillgänglig.")
        view = data.model_copy(update={
            "sources": sources,
            "instruments": instruments,
            "quotes": tuple(row for row in data.quotes if known(row) and row.instrument in instruments),
            "reports": tuple(row for row in data.reports if known(row) and row.instrument in instruments),
            "exposures": tuple(row for row in data.exposures if known(row)
                               and row.instrument in instruments and row.fund in instruments),
            "events": tuple(row for row in data.events if known(row) and row.instrument in instruments),
            "event_coverage": tuple(row for row in data.event_coverage if known(row)
                                    and row.instrument in instruments),
        })
        latest = {}
        for quote in view.quotes:
            day = market_day(quote.observed_at)
            if day <= request.price_day:
                latest[quote.instrument] = max(day, latest.get(quote.instrument, day))
        issues = tuple(
            PriceIssue(key, request.price_day, "stale" if key in latest else "missing", latest.get(key))
            for key in sorted(instruments)
            if latest.get(key) != request.price_day
        )
        return SourceView(version, request, view, issues)
