"""Uppdragslagret i ett eget schema i den isolerade Postgres-testdatabasen."""

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier, Lock
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from agents.company_capabilities import ACTIVATION
from agents.company_decisions import guard_activation
from agents.company_store import MissionStore, missions
from services import Actor
from services.db import session_factory_for
from services.errors import (
    AccessDeniedError,
    ApprovalError,
    ConflictError,
    NotFoundError,
)

OWNER = Actor.human("karl")
OTHER = Actor.human("annan")


@pytest.fixture
def postgres_store():
    url = os.environ.get("SERVICES_TEST_POSTGRES_URL")
    if not url:
        pytest.fail("En isolerad SERVICES_TEST_POSTGRES_URL krävs")
    target = make_url(url)
    live = os.environ.get("DATABASE_URL")
    production = make_url(live) if live else None
    if target.get_backend_name() != "postgresql" or not target.database:
        pytest.fail("Testanslutningen måste avse en Postgres-databas")
    if production and (target.host, target.port or 5432, target.database) == (
        production.host, production.port or 5432, production.database
    ):
        pytest.fail("Testdatabasen får inte vara driftens databas")
    if not production and target.database != "svc_test":
        pytest.fail("Utan driftadress måste testdatabasen heta svc_test")
    name = f"test_company_store_{uuid4().hex}"
    admin = create_engine(url)
    engine = None
    created = False
    try:
        with admin.begin() as connection:
            connection.execute(CreateSchema(name))
        created = True
        engine = create_engine(url, connect_args={"options": f"-csearch_path={name}"}, pool_size=4)
        factory = session_factory_for(engine)
        yield SimpleNamespace(engine=engine, factory=factory)
    finally:
        if engine is not None:
            engine.dispose()
        if created:
            with admin.begin() as connection:
                connection.execute(DropSchema(name, cascade=True))
        admin.dispose()


def initial():
    return {"contract": 1, "briefs": [{"key": "abc", "goal": "Utred"}], "claim": None}


def prepared_store(db):
    missions.metadata.create_all(db.engine)
    store = MissionStore(db.factory, environment="svc_test", dataset="copy:1")
    store.initialize()
    return store


def test_postgres_kraver_inford_tabell_och_skapar_ingen_sjalv(postgres_store):
    db = postgres_store
    store = MissionStore(db.factory, environment="svc_test", dataset="copy:1")
    with pytest.raises(ValueError, match="Uppdragstabellen saknas"):
        store.initialize()
    assert not inspect(db.engine).has_table(missions.name)
    missions.metadata.create_all(db.engine)
    store.initialize()


def test_postgres_isolerar_agare_miljo_och_dataset(postgres_store):
    db = postgres_store
    store = prepared_store(db)
    store.create("abc", OWNER, initial())
    for other_store, actor in (
        (store, OTHER),
        (MissionStore(db.factory, environment="lakebase", dataset="copy:1"), OWNER),
        (MissionStore(db.factory, environment="svc_test", dataset="copy:2"), OWNER),
    ):
        assert other_store.list(actor) == []
        with pytest.raises(NotFoundError):
            other_store.get("abc", actor)
        with pytest.raises(NotFoundError), other_store.edit("abc", actor, revision=1):
            pass
        with pytest.raises(NotFoundError):
            other_store.create("abc", actor, initial())
    with pytest.raises(AccessDeniedError):
        store.get("abc", Actor.agent("agent"))
    assert store.get("abc", OWNER)["revision"] == 1


def test_postgres_samtidig_start_ar_idempotent(postgres_store):
    db = postgres_store
    prepared = prepared_store(db)
    barrier = Barrier(2, timeout=15)
    lock, connections = Lock(), set()

    @contextmanager
    def tracked_factory():
        with db.factory() as session:
            pid = session.scalar(text("SELECT pg_backend_pid()"))
            with lock:
                connections.add(pid)
            barrier.wait()
            yield session

    store = MissionStore(tracked_factory, environment="svc_test", dataset="copy:1")

    def start():
        return store.create("abc", OWNER, initial())["revision"]

    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(start) for _ in range(2)]
        assert [f.result(timeout=30) for f in futures] == [1, 1]
    assert len(connections) == 2
    assert len(prepared.list(OWNER)) == 1
    different = initial()
    different["briefs"][0]["goal"] = "Annat mål"
    with pytest.raises(ConflictError):
        prepared.create("abc", OWNER, different)


def test_postgres_separata_anslutningar_ger_en_vinnare(postgres_store):
    db = postgres_store
    prepared = prepared_store(db)
    prepared.create("abc", OWNER, initial())
    barrier = Barrier(2, timeout=15)
    lock, connections = Lock(), set()

    @contextmanager
    def tracked_factory():
        with db.factory() as session:
            pid = session.scalar(text("SELECT pg_backend_pid()"))
            with lock:
                connections.add(pid)
            yield session

    store = MissionStore(tracked_factory, environment="svc_test", dataset="copy:1")

    def claim(run):
        try:
            with store.edit("abc", OWNER, revision=1) as state:
                barrier.wait()
                state["claim"] = run
            return run
        except ConflictError:
            return None

    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(claim, run) for run in ("run-1", "run-2")]
        results = [f.result(timeout=30) for f in futures]
    assert len(connections) == 2
    winners = [r for r in results if r is not None]
    assert len(winners) == 1
    row = prepared.get("abc", OWNER)
    assert (row["revision"], row["state"]["claim"]) == (2, winners[0])
    with pytest.raises(ConflictError), prepared.edit("abc", OWNER, revision=1):
        pass
    with pytest.raises(ConflictError), prepared.edit("abc", OWNER, revision=2, claim="old-run"):
        pass
    with prepared.edit("abc", OWNER, revision=2, claim=winners[0]) as state:
        state["claim"] = "next-run"
    with pytest.raises(ConflictError), prepared.edit("abc", OWNER, claim=winners[0]):
        pass


def test_postgres_bevarar_utokningsbart_json(postgres_store):
    db = postgres_store
    prepared_store(db)
    store = MissionStore(db.factory, environment="svc_test", dataset="copy:1",
                         order_identity=lambda state: state["order"])
    initial_state = {"contract": 7, "order": {"goal": "Fråga"}, "claim": None, "answers": []}
    store.create("general", OWNER, initial_state)
    with store.edit("general", OWNER, revision=1) as state:
        state["answers"].append({"schema": "future", "evidence": {"refs": ["källa"]}})
    reopened = MissionStore(db.factory, environment="svc_test", dataset="copy:1",
                            order_identity=lambda state: state["order"])
    row = reopened.create("general", OWNER, initial_state)
    assert row["revision"] == 2
    assert row["state"]["answers"] == [{"schema": "future", "evidence": {"refs": ["källa"]}}]


def test_aktiveringssparren_nekar_postgres_innan_saker_koppling_finns(postgres_store):
    db = postgres_store
    prepared_store(db)
    request = SimpleNamespace(operation=ACTIVATION, input={"decision_ref": f"BO-{'a' * 32}/{'b' * 12}"})
    with db.factory() as session, pytest.raises(ApprovalError, match="beslutsunderlag saknas"):
        guard_activation(session, request, OWNER, service=None)
