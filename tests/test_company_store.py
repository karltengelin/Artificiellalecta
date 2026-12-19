"""SQLite-kompatibilitet och versionshanterat JSON i uppdragslagret."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine

from agents.company_connections import COMPANY_CONNECTIONS, company_session_factory
from agents.company_store import MissionStore
from services import Actor
from services.db import session_factory_for
from services.errors import AccessDeniedError, ConflictError, NotFoundError, ServiceConfigError

OWNER = Actor.human("karl")
OTHER = Actor.human("annan")


@pytest.fixture
def store(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'missions.db'}")
    result = MissionStore(session_factory_for(engine), dataset="dataset:1")
    result.initialize()
    yield result
    engine.dispose()


def pilot_state():
    return {"contract": 1, "briefs": [{"key": "abc", "goal": "Utred"}], "claim": None}


def test_sqlite_bevarar_pilotens_idempotens_och_revision(store):
    first = store.create("abc", OWNER, pilot_state())
    assert (first["environment"], first["revision"]) == ("demo", 1)
    with store.edit("abc", OWNER, revision=1) as state:
        state["claim"] = "run-1"
    replay = store.create("abc", OWNER, pilot_state())
    assert replay["revision"] == 2 and replay["state"]["claim"] == "run-1"
    changed = pilot_state()
    changed["briefs"][0]["goal"] = "Annat mål"
    with pytest.raises(ConflictError):
        store.create("abc", OWNER, changed)
    with pytest.raises(ConflictError), store.edit("abc", OWNER, revision=1):
        pass
    with pytest.raises(ConflictError), store.edit("abc", OWNER, claim="run-2"):
        pass


def test_sqlite_avgransar_agare_miljo_och_dataset(store):
    store.create("abc", OWNER, pilot_state())
    for other_store, actor in (
        (store, OTHER),
        (MissionStore(store.factory, dataset="dataset:2"), OWNER),
        (MissionStore(store.factory, dataset="dataset:1", environment="svc_test"), OWNER),
    ):
        assert other_store.list(actor) == []
        with pytest.raises(NotFoundError):
            other_store.get("abc", actor)
        with pytest.raises(NotFoundError), other_store.edit("abc", actor, revision=1):
            pass
        with pytest.raises(NotFoundError):
            other_store.create("abc", actor, pilot_state())
    with pytest.raises(AccessDeniedError):
        store.get("abc", Actor.agent("agent"))
    assert store.get("abc", OWNER)["revision"] == 1


def test_replay_med_gammal_revision_far_bara_aterlasa(store):
    store.create("abc", OWNER, pilot_state())
    with store.edit("abc", OWNER, revision=1) as state:
        state["claim"] = "run-1"
    with store.edit("abc", OWNER, revision=1, replay=lambda state: state["claim"] == "run-1"):
        pass
    with pytest.raises(ConflictError), store.edit("abc", OWNER, revision=1, replay=lambda state: True) as state:
        state["claim"] = "run-2"
    assert store.get("abc", OWNER)["state"]["claim"] == "run-1"


def test_generellt_json_med_valbar_bestallningsidentitet(store):
    general = MissionStore(store.factory, dataset="dataset:1", order_identity=lambda state: state["order"])
    initial = {"contract": 7, "order": {"goal": "Fråga"}, "claim": None, "answers": []}
    general.create("general", OWNER, initial)
    with general.edit("general", OWNER, revision=1) as state:
        state["answers"].append({"schema": "future", "evidence": {"refs": ["källa"]}})
    assert general.create("general", OWNER, initial)["state"]["answers"][0]["schema"] == "future"


@pytest.mark.parametrize("name", ["missions", "aggregates"])
@pytest.mark.parametrize("failure", ["login", "current", "elevated", "member", "temporary", "dialect"])
def test_bolagsanslutningar_nekar_osaker_identitet_och_temp(name, failure):
    role = COMPANY_CONNECTIONS[name][0]
    identity = [role, role, False, False, False]
    index = {"login": 0, "current": 1, "elevated": 2, "member": 3, "temporary": 4}
    if failure in index:
        identity[index[failure]] = "annan" if failure in ("login", "current") else True
    session = SimpleNamespace(
        get_bind=lambda: SimpleNamespace(
            dialect=SimpleNamespace(name="sqlite" if failure == "dialect" else "postgresql")
        ),
        execute=lambda _: SimpleNamespace(one=lambda: tuple(identity)),
    )

    @contextmanager
    def factory():
        yield session

    message = ("TEMP-rättighet" if failure == "temporary" else
               "kräver Postgres" if failure == "dialect" else "begränsad Postgres-inloggning")
    with pytest.raises(ServiceConfigError, match=message), company_session_factory(name, factory=factory)():
        pass
