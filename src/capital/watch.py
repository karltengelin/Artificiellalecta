"""Varaktig engångsbevakning på godkända, lokala källunderlag i Demo."""

import json
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, model_validator

from capital.gateway import market_day
from capital.report_case import ATLAS_SHARE
from capital.sources import Key, Record, Source, Text
from services.errors import ConflictError, InvalidInputError, NotFoundError
from utils.checksums import canonical_hash

DAY = timedelta(days=1)


class WatchPlan(Record):
    id: Key
    starts_on: date
    instruments: frozenset[Key]
    sources: dict[Key, Source]

    @model_validator(mode="after")
    def check_scope(self):
        if self.instruments != {ATLAS_SHARE} or not self.sources:
            raise ValueError("Bevakningsprovet kräver rapportfallets instrument och en godkänd källista.")
        if any(source.origin != "synthetic" for source in self.sources.values()):
            raise ValueError("Den lokala engångskörningen stöder syntetiska källor.")
        return self

    @property
    def checksum(self):
        return canonical_hash({
            "id": self.id, "starts_on": self.starts_on.isoformat(), "instruments": sorted(self.instruments),
            "sources": {key: source.model_dump(mode="json", exclude={"permitted"}) |
                        {"permitted": sorted(source.permitted)} for key, source in self.sources.items()},
        })


class Notice(Record):
    instrument: Key
    kind: Literal["report", "exchange_notice", "corporate_action"]
    event: Key  # Stabil identitet för samma bolagshändelse hos flera källor
    published_at: AwareDatetime
    reference: Text


class WatchBatch(Record):
    from_day: date
    through: date
    entries: tuple[Notice, ...] = ()

    @model_validator(mode="after")
    def check_window(self):
        if self.from_day > self.through or any(
            not self.from_day <= market_day(notice.published_at) <= self.through for notice in self.entries
        ):
            raise ValueError("Källans händelser ligger utanför den deklarerade täckningen.")
        return self


class WatchInput(Record):
    plan: WatchPlan
    through: date
    batches: dict[Key, WatchBatch]

    @model_validator(mode="after")
    def check_scope(self):
        if self.through < self.plan.starts_on or self.batches.keys() - self.plan.sources.keys():
            raise ValueError("Körningen ligger utanför den godkända bevakningsplanen.")
        if any(notice.instrument not in self.plan.instruments
               for batch in self.batches.values() for notice in batch.entries):
            raise ValueError("Källan innehåller ett instrument utanför bevakningslistan.")
        return self


def _jsonable(record):
    return record.model_dump(mode="json")


class CapitalWatch:
    def __init__(self, workspace):
        self.workspace = workspace

    @staticmethod
    def _initialize(db):
        for statement in (
            """CREATE TABLE IF NOT EXISTS capital_watch_runs (
                   seq INTEGER PRIMARY KEY, owner TEXT NOT NULL, run_id TEXT NOT NULL,
                   plan_id TEXT NOT NULL, request_hash TEXT NOT NULL, receipt TEXT NOT NULL,
                   UNIQUE (owner, run_id))""",
            """CREATE TABLE IF NOT EXISTS capital_watch_events (
                   owner TEXT NOT NULL, plan_id TEXT NOT NULL, event_id TEXT NOT NULL,
                   evidence TEXT NOT NULL, handled_at TEXT,
                   PRIMARY KEY (owner, plan_id, event_id))""",
            """CREATE TABLE IF NOT EXISTS capital_watch_pause (owner TEXT PRIMARY KEY, paused INTEGER NOT NULL)""",
        ):
            db.execute(statement)

    @staticmethod
    def _paused(db, owner):
        row = db.execute("SELECT paused FROM capital_watch_pause WHERE owner = ?", (owner,)).fetchone()
        return bool(row and row["paused"])

    def pause(self, access, *, paused):
        self.workspace._authorize(access, "operator")
        with self.workspace._write() as db:
            self._initialize(db)
            db.execute("INSERT INTO capital_watch_pause VALUES (?, ?) ON CONFLICT(owner) DO UPDATE SET paused=excluded.paused",
                       (access.actor_id, paused))

    def run(self, access, run_id: str, inputs: WatchInput):
        self.workspace._authorize(access, "operator")
        try:
            run_id = UUID(run_id).hex
        except ValueError:
            raise InvalidInputError("Ange en giltig körningsnyckel.") from None
        owner = access.actor_id
        plan = inputs.plan
        plan_hash = plan.checksum
        fingerprint = canonical_hash({
            "plan": plan_hash, "through": inputs.through.isoformat(),
            "batches": {key: _jsonable(batch) for key, batch in inputs.batches.items()},
        })
        with self.workspace._write() as db:
            self._initialize(db)
            existing = db.execute(
                "SELECT request_hash, receipt FROM capital_watch_runs WHERE owner = ? AND run_id = ?", (owner, run_id),
            ).fetchone()
            if existing:
                if existing["request_hash"] != fingerprint:
                    raise ConflictError("Körningsnyckeln är redan bunden till ett annat källunderlag.")
                return json.loads(existing["receipt"])
            if self._paused(db, owner):
                raise ConflictError("Morgonbevakningen är pausad.")
            previous = db.execute(
                "SELECT receipt FROM capital_watch_runs WHERE owner = ? AND plan_id = ? ORDER BY seq DESC LIMIT 1",
                (owner, plan.id),
            ).fetchone()
            last = json.loads(previous["receipt"]) if previous else None
            if last and last["plan_hash"] != plan_hash:
                raise ConflictError("Käll- eller instrumentlistan ändrades. Använd en ny bevakningsplan.")

            received_at = datetime.now(UTC).isoformat()
            coverage = {}
            new_events = []
            touched_events = set()
            for source in sorted(plan.sources):
                checkpoint = (date.fromisoformat(last["coverage"][source]["through"])
                              if last else plan.starts_on - DAY)
                batch = inputs.batches.get(source)
                status, through = self._coverage(checkpoint, inputs.through, batch)
                coverage[source] = {
                    "title": plan.sources[source].title, "state": status,
                    "from_day": (checkpoint + DAY).isoformat(), "through": through.isoformat(),
                    "batch_hash": canonical_hash(_jsonable(batch)) if batch else None,
                }
                if through <= checkpoint:
                    continue
                for notice in batch.entries:
                    if not checkpoint < market_day(notice.published_at) <= through:
                        continue
                    event_id, added = self._record_notice(db, owner, plan.id, source, notice, received_at)
                    touched_events.add(event_id)
                    if added:
                        new_events.append(event_id)

            receipt = {
                "run_id": run_id, "plan": plan.id, "plan_hash": plan_hash, "requested_through": inputs.through.isoformat(),
                "received_at": received_at, "coverage": coverage, "new_events": new_events,
                "events_seen": len(touched_events),
                "state": "complete" if all(source["state"] == "complete" for source in coverage.values()) else "partial",
            }
            db.execute(
                "INSERT INTO capital_watch_runs(owner, run_id, plan_id, request_hash, receipt) VALUES (?, ?, ?, ?, ?)",
                (owner, run_id, plan.id, fingerprint, json.dumps(receipt, ensure_ascii=False)),
            )
            return receipt

    @staticmethod
    def _coverage(checkpoint, requested, batch):
        if checkpoint >= requested:
            return "complete", checkpoint
        if batch is None:
            return "unavailable", checkpoint
        if not batch.from_day <= checkpoint + DAY <= batch.through:
            return "gap", checkpoint
        frontier = min(batch.through, requested)
        return ("complete" if frontier == requested else "partial"), frontier

    @staticmethod
    def _record_notice(db, owner, plan_id, source, notice, received_at):
        event_id = canonical_hash((notice.instrument, notice.kind, notice.event))
        row = db.execute(
            "SELECT evidence FROM capital_watch_events WHERE owner = ? AND plan_id = ? AND event_id = ?",
            (owner, plan_id, event_id),
        ).fetchone()
        event = json.loads(row["evidence"]) if row else {
            "id": event_id, "instrument": notice.instrument, "kind": notice.kind, "event": notice.event,
            "references": [], "follow_up": "Jämför med bolagsakten och bedöm om analys eller bevakningspunkt ska ändras.",
        }
        reference = {"source": source, "reference": notice.reference, "published_at": notice.published_at.isoformat()}
        if not any(all(entry[key] == value for key, value in reference.items()) for entry in event["references"]):
            event["references"].append(reference | {"received_at": received_at})
        db.execute("""INSERT INTO capital_watch_events VALUES (?, ?, ?, ?, NULL)
                      ON CONFLICT(owner, plan_id, event_id) DO UPDATE SET evidence=excluded.evidence""",
                   (owner, plan_id, event_id, json.dumps(event, ensure_ascii=False)))
        return event_id, row is None

    def overview(self, access):
        self.workspace._authorize(access)
        owner = access.actor_id
        with self.workspace._write() as db:
            self._initialize(db)
            latest = db.execute(
                "SELECT plan_id, receipt FROM capital_watch_runs WHERE owner = ? ORDER BY seq DESC LIMIT 1",
                (owner,),
            ).fetchone()
            events = db.execute(
                "SELECT evidence, handled_at FROM capital_watch_events WHERE owner = ? AND plan_id = ? ORDER BY rowid DESC",
                (owner, latest["plan_id"]),
            ).fetchall() if latest else ()
            return {
                "paused": self._paused(db, owner),
                "run": json.loads(latest["receipt"]) if latest else None,
                "events": [json.loads(row["evidence"]) | {"handled_at": row["handled_at"]} for row in events],
            }

    def complete(self, access, plan, event_id):
        self.workspace._authorize(access, "operator")
        with self.workspace._write() as db:
            self._initialize(db)
            updated = db.execute(
                """UPDATE capital_watch_events SET handled_at = coalesce(handled_at, ?)
                   WHERE owner = ? AND plan_id = ? AND event_id = ?""",
                (datetime.now(UTC).isoformat(), access.actor_id, plan, event_id),
            )
            if updated.rowcount != 1:
                raise NotFoundError("Bevakningspunkten finns inte.")
