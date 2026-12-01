"""Versionerad beredning, förslag och granskning i kapitalets diagnostiska arbetsyta."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import Field

from capital.analysis import AnalysisReference, Assumptions, analyze, reopen
from capital.gateway import CapitalAccess, CapitalGateway, ReadRequest, market_day
from capital.report_case import ATLAS_FIXTURE, ATLAS_REQUEST, ATLAS_SCOPE, ATLAS_SHARE, TEST_GUIDELINE, forecast_for
from capital.sources import Record
from services.errors import AccessDeniedError, ConflictError, InvalidInputError, NotFoundError
from utils.checksums import canonical_hash

Narrative = Annotated[str, Field(min_length=1, max_length=1500)]


class Thesis(Record):
    observation: Narrative
    thesis: Narrative
    counterargument: Narrative
    trigger: Narrative


class Position(Record):
    action: Literal["hold", "watch"]
    reason: Narrative
    follow_up: Narrative
    follow_up_on: date


class Review(Record):
    outcome: Literal["approved", "returned"]
    note: Narrative


class WorkEvent(Record):
    checksum: str
    previous: str
    kind: Literal["analysis", "proposal", "review"]
    actor_id: str
    role: str
    recorded_at: datetime
    basis: str
    details: dict


class WorkItem(Record):
    id: str
    owner: str
    question: str
    created_at: datetime
    events: tuple[WorkEvent, ...] = ()

    @property
    def revision(self) -> str:
        return self.events[-1].checksum if self.events else ""

    @property
    def analysis(self) -> WorkEvent | None:
        return next((event for event in reversed(self.events) if event.kind == "analysis"), None)

    @property
    def proposal(self) -> WorkEvent | None:
        analysis = self.analysis
        return next((event for event in reversed(self.events) if event.kind == "proposal"
                     and analysis and event.basis == analysis.checksum), None)

    def status(self, source_head: str) -> str:
        if not self.events:
            return "preparing"
        latest = self.events[-1]
        if latest.kind == "review":
            return latest.details["outcome"]
        if self.analysis.details["reference"]["request"]["version_id"] != source_head:
            return "source_updated"
        return "awaiting_review" if latest.kind == "proposal" else "analysis_saved"


class CapitalWorkspace:
    """Arbetsjournalen ligger i samma lokala arkiv som de källversioner besluten binder."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.gateway = CapitalGateway(path)
        with closing(self.gateway._connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS capital_work_items (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, question TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS capital_work_events (
                    id INTEGER PRIMARY KEY, work_id TEXT NOT NULL REFERENCES capital_work_items(id),
                    checksum TEXT NOT NULL UNIQUE, content TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS capital_work_event_order ON capital_work_events(work_id, id);
            """)

    def _authorize(self, access: CapitalAccess, role: str | None = None) -> None:
        self.gateway._authorize(access, ATLAS_SCOPE, "read", "human")
        if role and access.role != role:
            raise AccessDeniedError("Kapitalåtgärden kräver rätt roll.", operation="capital_workspace",
                                    actor_id=access.actor_id)

    def seed(self, access: CapitalAccess) -> None:
        self._authorize(access, "source_owner")
        if self.gateway.head(ATLAS_SCOPE, access) is None:
            try:
                self.publish(ATLAS_FIXTURE.read_bytes(), access)
            except ConflictError:
                if self.gateway.head(ATLAS_SCOPE, access) is None:
                    raise

    def publish(self, raw: bytes, access: CapitalAccess):
        return self.gateway.publish(ATLAS_SCOPE, raw, access)

    def source_head(self, access: CapitalAccess):
        head = self.gateway.head(ATLAS_SCOPE, access)
        if head is None:
            raise NotFoundError("Rapportfallet saknar ett källpaket.")
        return head

    def current_request(self, access: CapitalAccess) -> ReadRequest:
        head = self.source_head(access)
        return ATLAS_REQUEST.model_copy(update={
            "version_id": head.version_id, "as_of": max(ATLAS_REQUEST.as_of, head.effective_at),
        })

    @contextmanager
    def _write(self):
        with closing(self.gateway._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _item(db, row) -> WorkItem:
        events = []
        previous = ""
        for stored in db.execute(
            "SELECT checksum, content FROM capital_work_events WHERE work_id = ? ORDER BY id", (row["id"],),
        ):
            content = json.loads(stored["content"])
            if content.get("previous") != previous or canonical_hash(content) != stored["checksum"]:
                raise InvalidInputError("Kapitaluppdragets historik stämmer inte.")
            previous = stored["checksum"]
            events.append(WorkEvent(checksum=previous, **content))
        return WorkItem(**dict(row), events=tuple(events))

    def _get(self, db, work_id: str, owner: str) -> WorkItem:
        row = db.execute("SELECT * FROM capital_work_items WHERE id = ? AND owner = ?", (work_id, owner)).fetchone()
        if row is None:
            raise NotFoundError("Kapitaluppdraget finns inte.")
        return self._item(db, row)

    def open(self, work_id: str, access: CapitalAccess) -> WorkItem:
        self._authorize(access)
        with closing(self.gateway._connect()) as db:
            return self._get(db, work_id, access.actor_id)

    def listing(self, access: CapitalAccess) -> tuple[WorkItem, ...]:
        self._authorize(access)
        with closing(self.gateway._connect()) as db:
            rows = db.execute("SELECT * FROM capital_work_items WHERE owner = ? ORDER BY created_at DESC, id",
                              (access.actor_id,))
            return tuple(self._item(db, row) for row in rows)

    def start(self, question: str, access: CapitalAccess, *, request_id: str | None = None) -> WorkItem:
        self._authorize(access, "analyst")
        question = question.strip()
        if not question or len(question) > 500:
            raise InvalidInputError("Ange en uppdragsfråga på högst 500 tecken.")
        try:
            work_id = uuid4().hex if request_id is None else UUID(request_id).hex
        except ValueError:
            raise InvalidInputError("Uppdragets beställningsnyckel är ogiltig.") from None
        item = WorkItem(id=work_id, owner=access.actor_id, question=question, created_at=datetime.now(UTC))
        with self._write() as db:
            existing = db.execute("SELECT * FROM capital_work_items WHERE id = ?", (work_id,)).fetchone()
            if existing is not None:
                if existing["owner"] != item.owner or existing["question"] != item.question:
                    raise ConflictError("Beställningsnyckeln är redan knuten till ett uppdrag.")
                return self._item(db, existing)
            db.execute("INSERT INTO capital_work_items VALUES (?, ?, ?, ?)",
                       (item.id, item.owner, item.question, item.created_at.isoformat()))
        return item

    @staticmethod
    def _require_revision(item: WorkItem, expected: str) -> None:
        if item.revision != expected:
            raise ConflictError("Uppdraget har ändrats. Ladda om och kontrollera den senaste versionen.")

    def _require_current_source(self, db: sqlite3.Connection, reference: AnalysisReference) -> None:
        head = self.gateway._latest(db, ATLAS_SCOPE)
        if head is None or head["id"] != reference.request.version_id:
            raise ConflictError("Källpaketet har ändrats. Beräkna en ny analys på den senaste källversionen.")

    @staticmethod
    def _append(db, item: WorkItem, access: CapitalAccess, *, kind: str, basis: str, details: dict) -> WorkEvent:
        content = {
            "previous": item.revision, "kind": kind, "basis": basis, "details": details,
            "recorded_at": datetime.now(UTC).isoformat(), "actor_id": access.actor_id, "role": access.role,
        }
        checksum = canonical_hash(content)
        db.execute("INSERT INTO capital_work_events (work_id, checksum, content) VALUES (?, ?, ?)",
                   (item.id, checksum, json.dumps(content, ensure_ascii=False)))
        return WorkEvent(checksum=checksum, **content)

    def preview(self, request: ReadRequest, assumptions: Assumptions, access: CapitalAccess):
        self._authorize(access)
        if request.scope != ATLAS_SCOPE or assumptions.instrument != ATLAS_SHARE:
            raise InvalidInputError("Analysen gäller Atlas Copco B i det diagnostiska rapportfallet.")
        return analyze(self.gateway, request, assumptions, access)

    def evidence(self, work_id: str, analysis_id: str, access: CapitalAccess):
        item = self.open(work_id, access)
        event = next((event for event in item.events if event.kind == "analysis" and event.checksum == analysis_id), None)
        if event is None:
            raise NotFoundError("Analysversionen finns inte i uppdraget.")
        return event, *self._reopen(event, access)

    def _reopen(self, event: WorkEvent, access: CapitalAccess):
        reference = AnalysisReference.model_validate(event.details["reference"])
        return reference, reopen(self.gateway, reference, access)

    def save_analysis(
        self, work_id: str, expected: str, request: ReadRequest, assumptions: Assumptions, thesis: Thesis,
        access: CapitalAccess,
    ) -> WorkEvent:
        self._authorize(access, "analyst")
        self.open(work_id, access)
        reference, result = self.preview(request, assumptions, access)
        prior = forecast_for(date.fromisoformat(result["report"]["period_end"]), reference.request)
        with self._write() as db:
            item = self._get(db, work_id, access.actor_id)
            self._require_revision(item, expected)
            self._require_current_source(db, reference)
            if item.analysis:
                old = AnalysisReference.model_validate(item.analysis.details["reference"]).assumptions
                changed_eps = (old.base_eps_next_12m_sek, old.downside_eps_next_12m_sek) != (
                    assumptions.base_eps_next_12m_sek, assumptions.downside_eps_next_12m_sek,
                )
                if changed_eps and old.reason == assumptions.reason:
                    raise InvalidInputError("Motivera de ändrade vinstantagandena i den nya analysversionen.")
            return self._append(db, item, access, kind="analysis", basis=reference.analysis_version,
                                details={"reference": reference.model_dump(mode="json"),
                                         "thesis": thesis.model_dump(mode="json"),
                                         "prior_forecast": prior.model_dump(mode="json") if prior else None})

    def propose(self, work_id: str, expected: str, analysis_id: str, position: Position,
                access: CapitalAccess) -> WorkEvent:
        self._authorize(access, "portfolio_manager")
        item = self.open(work_id, access)
        if item.analysis is None or item.analysis.checksum != analysis_id:
            raise ConflictError("Välj uppdragets senaste analys innan du lämnar förslag.")
        reference, _ = self._reopen(item.analysis, access)
        if position.follow_up_on <= market_day(reference.request.as_of):
            raise InvalidInputError("Välj ett uppföljningsdatum efter analysens kunskapsdag.")
        with self._write() as db:
            item = self._get(db, work_id, access.actor_id)
            self._require_revision(item, expected)
            self._require_current_source(db, reference)
            if item.proposal is not None:
                raise ConflictError("Spara en ny analysversion innan du ersätter det befintliga förslaget.")
            return self._append(db, item, access, kind="proposal", basis=analysis_id,
                                details=position.model_dump(mode="json") | {
                                    "test_guideline": TEST_GUIDELINE, "placement_mandate": False,
                                })

    def review(self, work_id: str, expected: str, proposal_id: str, review: Review,
               access: CapitalAccess) -> WorkEvent:
        self._authorize(access, "operator")
        item = self.open(work_id, access)
        if not item.events or item.events[-1].kind != "proposal" or item.revision != proposal_id:
            raise ConflictError("Förslaget har ändrats eller är redan granskat.")
        reference, _ = self._reopen(item.analysis, access)
        with self._write() as db:
            item = self._get(db, work_id, access.actor_id)
            self._require_revision(item, expected)
            if item.revision != proposal_id:
                raise ConflictError("Skicka om granskningen från den öppna förslagsversionen.")
            self._require_current_source(db, reference)
            return self._append(db, item, access, kind="review", basis=proposal_id,
                                details=review.model_dump(mode="json"))
