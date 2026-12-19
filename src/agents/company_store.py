"""Versionerad uppdragslagring med ett anspråk per uppdrag.

SQLite skapar tabellen för den lokala piloten. I Postgres ska tabellen redan
finnas genom en separat migration. Uppdragets innehåll lagras som JSON och
tolkas av anroparen. Revisionen används för samtidighetskontroll.
"""

from contextlib import contextmanager
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    inspect,
    select,
    update,
)
from sqlalchemy.dialects import postgresql, sqlite

from services.errors import AccessDeniedError, ConflictError, NotFoundError
from utils.checksums import canonical_hash

missions = Table(
    "company_missions", MetaData(),
    Column("id", String(32), primary_key=True),
    Column("owner", String(100), nullable=False, index=True),
    Column("environment", String(20), nullable=False),
    Column("dataset", String(100), nullable=False),
    Column("created", String(32), nullable=False),
    Column("revision", Integer, nullable=False),
    Column("state", JSON, nullable=False),
)


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def require_operator(actor):
    if actor.type != "human":
        raise AccessDeniedError("Bolagsuppdrag kräver en verifierad operatör",
                                operation="company_mission", actor_id=actor.id)


def _initial_brief(state):
    """Den befintliga pilotens oföränderliga beställningsnyckel och mål."""
    return state["briefs"][0]


class MissionStore:
    def __init__(self, factory, *, dataset, environment="demo", order_identity=_initial_brief):
        if not isinstance(environment, str) or not environment.strip() or len(environment) > 20:
            raise ValueError("Ange en miljö på 1–20 tecken")
        if not isinstance(dataset, str) or not dataset.strip() or len(dataset) > 100:
            raise ValueError("Ange ett dataset på 1–100 tecken")
        self.factory = factory
        self.dataset = dataset
        self.environment = environment
        self.order_identity = order_identity

    def initialize(self):
        with self.factory() as session:
            connection = session.connection()
            dialect = connection.dialect.name
            if dialect == "sqlite":
                missions.metadata.create_all(connection)
            elif dialect == "postgresql":
                if not inspect(connection).has_table(missions.name):
                    raise ValueError("Uppdragstabellen saknas i Postgres. Kör avsedd migration först.")
            else:
                raise ValueError(f"Databasen stöds inte för uppdragslagring: {dialect}")

    def create(self, ident, actor, state):
        require_operator(actor)
        with self.factory() as session:
            dialect = session.get_bind().dialect.name
            if dialect == "sqlite":
                insert = sqlite.insert
            elif dialect == "postgresql":
                insert = postgresql.insert
            else:
                raise ValueError(f"Databasen stöds inte för uppdragslagring: {dialect}")
            session.execute(insert(missions).values(
                id=ident, owner=actor.id, environment=self.environment, dataset=self.dataset,
                created=now(), revision=1, state=state,
            ).on_conflict_do_nothing(index_elements=[missions.c.id]))
            existing = self.load(session, ident, actor)
            if self.order_identity(existing["state"]) != self.order_identity(state):
                raise ConflictError("Beställningsnyckeln hör till en annan beställning")
            return existing

    def list(self, actor):
        require_operator(actor)
        with self.factory() as session:
            return list(session.execute(select(missions).where(
                missions.c.owner == actor.id, missions.c.environment == self.environment, missions.c.dataset == self.dataset,
            ).order_by(missions.c.created.desc(), missions.c.id.desc()).limit(100)).mappings())

    def load(self, session, ident, actor):
        require_operator(actor)
        row = session.execute(select(missions).where(
            missions.c.id == ident, missions.c.owner == actor.id,
            missions.c.environment == self.environment, missions.c.dataset == self.dataset,
        )).mappings().one_or_none()
        if row is None:
            raise NotFoundError("Bolagsuppdraget finns inte i denna miljö")
        return row

    def get(self, ident, actor):
        with self.factory() as session:
            return self.load(session, ident, actor)

    @contextmanager
    def edit(self, ident, actor, *, revision=None, claim=None, replay=None):
        with self.factory() as session:
            row = self.load(session, ident, actor)
            state = row["state"]
            stale = revision is not None and row["revision"] != revision
            if stale and not (replay and replay(state)):
                raise ConflictError("Uppdraget har ändrats. Läs om sidan")
            if claim is not None and state.get("claim") != claim:
                raise ConflictError("Körningen äger inte längre uppdraget")
            before = canonical_hash(state)
            yield state
            if canonical_hash(state) == before:
                return
            if stale:
                raise ConflictError("Uppdraget har ändrats. Läs om sidan")
            changed = session.execute(update(missions).where(
                missions.c.id == ident, missions.c.revision == row["revision"],
                missions.c.owner == actor.id, missions.c.environment == self.environment,
                missions.c.dataset == self.dataset,
            ).values(state=state, revision=row["revision"] + 1))
            if changed.rowcount != 1:
                raise ConflictError("Uppdraget ändrades samtidigt. Läs om sidan")
