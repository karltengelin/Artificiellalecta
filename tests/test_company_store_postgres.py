"""Uppdragslagret i ett eget schema i den isolerade Postgres-testdatabasen."""

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from threading import Barrier, Lock
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import DBAPIError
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
from services.errors import ServiceConfigError
from agents.company_connections import COMPANY_CONNECTIONS, company_session_factory
from utils.agent_roles import ROLE_GRANTS, inspect_role
from utils.company_roles import (
    COMPANY_ROLE_GRANTS,
    METRICS_VIEW,
    inspect_company_privileges,
    temporary_tables_allowed,
)
from utils.migration_company_missions import migrate_company_missions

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
        yield SimpleNamespace(name=name, engine=engine, factory=factory)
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


ROLE_ENV = {
    "missions": "SERVICES_TEST_MISSION_POSTGRES_URL",
    "aggregates": "SERVICES_TEST_AGGREGATE_POSTGRES_URL",
    "forsakring": "SERVICES_TEST_AGENT_POSTGRES_URL",
    "aktuarie": "SERVICES_TEST_AKTUARIE_POSTGRES_URL",
    "compliance": "SERVICES_TEST_COMPLIANCE_POSTGRES_URL",
}


@pytest.fixture
def role_database(postgres_store):
    """Fem riktiga inloggningar, enbart mot samma isolerade testdatabas."""
    from models import Base
    from tests.conftest import seed_insurance

    urls = {name: os.environ.get(key) for name, key in ROLE_ENV.items()}
    if not all(urls.values()):
        pytest.skip("Separata testinloggningar för samtliga fem bolagsroller behövs")
    admin = make_url(os.environ["SERVICES_TEST_POSTGRES_URL"])
    for name, value in urls.items():
        url = make_url(value)
        if (url.get_backend_name() != "postgresql" or url.database != "svc_test"
                or (url.host, url.port or 5432, url.database) != (admin.host, admin.port or 5432, admin.database)
                or url.username != COMPANY_CONNECTIONS[name][0]):
            pytest.fail(f"{ROLE_ENV[name]} måste avse rätt roll i samma isolerade svc_test")
    db = postgres_store
    Base.metadata.create_all(db.engine)
    db.ids = seed_insurance(db.factory)
    with db.engine.begin() as conn:
        migrate_company_missions(conn, db.name)
        migrate_company_missions(conn, db.name)
        for grants in (*ROLE_GRANTS.values(), *COMPANY_ROLE_GRANTS.values()):
            assert inspect_role(conn, grants, db.name) == []
            for statement in grants.statements(db.name):
                conn.exec_driver_sql(statement)
        for grants in COMPANY_ROLE_GRANTS.values():
            assert inspect_company_privileges(conn, grants, db.name) == []
    with ExitStack() as stack:
        db.roles = {}
        for name, url in urls.items():
            engine = create_engine(url, connect_args={"options": f"-csearch_path={db.name}"})
            stack.callback(engine.dispose)
            db.roles[name] = company_session_factory(name, factory=session_factory_for(engine))
        yield db


def assert_permission_denied(factory, sql):
    with pytest.raises(DBAPIError) as error, factory() as session:
        session.execute(text(sql))
    assert error.value.orig.pgcode == "42501"


def test_postgres_fem_separata_inloggningar_och_nekad_atkomst(role_database):
    db = role_database
    with ExitStack() as stack:
        sessions = {name: stack.enter_context(factory()) for name, factory in db.roles.items()}
        identities = {name: session.execute(text(
            "SELECT session_user, current_user, pg_backend_pid()"
        )).one() for name, session in sessions.items()}
        assert all(login == current == COMPANY_CONNECTIONS[name][0] for name, (login, current, _) in identities.items())
        assert len({pid for _, _, pid in identities.values()}) == len(identities)

    for name, factory in db.roles.items():
        if name != "missions":
            assert_permission_denied(factory, "SELECT * FROM company_missions")
        for sql in ("DELETE FROM company_missions", "TRUNCATE company_missions",
                    "ALTER TABLE company_missions ADD COLUMN forbidden integer",
                    "CREATE TABLE forbidden (id integer)"):
            assert_permission_denied(factory, sql)
    for sql in ("SELECT * FROM insured_persons", "SELECT * FROM premium_transactions",
                "INSERT INTO company_missions (id) VALUES ('x')"):
        assert_permission_denied(db.roles["aggregates"], sql)
    with db.roles["aggregates"]() as session:
        assert not session.scalar(text("SELECT has_table_privilege(current_user, :view, 'UPDATE')"),
                                  {"view": METRICS_VIEW})
    # Postgres kan stoppa skrivningen redan när den icke uppdateringsbara vyn analyseras.
    with pytest.raises(DBAPIError) as error, db.roles["aggregates"]() as session:
        session.execute(text(f"UPDATE {METRICS_VIEW} SET insured_count = 0"))
    assert error.value.orig.pgcode in ("42501", "55000")
    assert_permission_denied(db.roles["missions"], "SELECT * FROM insured_persons")
    assert_permission_denied(db.roles["missions"], f"SELECT * FROM {METRICS_VIEW}")


def test_postgres_uppdragsrollen_lagrar_och_isolerar_agare(role_database):
    db = role_database
    store = MissionStore(db.roles["missions"], environment="svc_test", dataset="copy:1")
    assert store.create("role-proof", OWNER, initial())["revision"] == 1
    with store.edit("role-proof", OWNER, revision=1) as state:
        state["claim"] = "run-1"
    assert store.get("role-proof", OWNER)["revision"] == 2
    assert store.list(OTHER) == []
    with pytest.raises(NotFoundError):
        store.get("role-proof", OTHER)
    with pytest.raises(NotFoundError):
        MissionStore(db.roles["missions"], environment="svc_test", dataset="copy:2").get("role-proof", OWNER)
    with pytest.raises(ConflictError), store.edit("role-proof", OWNER, revision=2, claim="old-run"):
        pass


def test_postgres_fel_inloggning_nekas(role_database):
    db = role_database
    wrong = company_session_factory("missions", factory=db.factory)
    with pytest.raises(ServiceConfigError, match="begränsad Postgres-inloggning"), wrong():
        pass


def test_postgres_upptacker_kolumnratt_i_ett_annat_schema(role_database):
    db = role_database
    with db.engine.connect() as conn:
        try:
            other_schema = db.name + "_probe"
            conn.exec_driver_sql(f'CREATE SCHEMA "{other_schema}"')
            conn.exec_driver_sql(f'CREATE TABLE "{other_schema}".private_data (person text)')
            conn.exec_driver_sql(f'GRANT USAGE ON SCHEMA "{other_schema}" TO company_aggregates')
            conn.exec_driver_sql(f'GRANT SELECT (person) ON "{other_schema}".private_data TO company_aggregates')
            conn.exec_driver_sql(f'''CREATE FUNCTION "{other_schema}".test_function() RETURNS integer
                                     LANGUAGE sql SECURITY DEFINER AS 'SELECT 1' ''')
            problems = inspect_company_privileges(conn, COMPANY_ROLE_GRANTS["company_aggregates"], db.name)
            assert any(f"{other_schema}.private_data" in p and "SELECT" in p for p in problems)
            assert any(f"{other_schema}.test_function" in p and "SECURITY DEFINER" in p for p in problems)
        finally:
            conn.rollback()


def test_postgres_migrationen_nekar_avvikande_lagringstyp(role_database):
    db = role_database
    with db.engine.connect() as conn:
        try:
            conn.exec_driver_sql("ALTER TABLE company_missions ALTER COLUMN state TYPE text USING state::text")
            with pytest.raises(ValueError, match="andra datatyper"):
                migrate_company_missions(conn, db.name)
        finally:
            conn.rollback()


def test_postgres_redovisar_aven_temporar_ddl(role_database):
    db = role_database
    with db.engine.connect() as conn:
        allowed = {name: temporary_tables_allowed(conn, COMPANY_CONNECTIONS[name][0]) for name in db.roles}
    assert not allowed["missions"] and not allowed["aggregates"]
    for name, factory in db.roles.items():
        if allowed[name]:
            with factory() as session:
                session.execute(text("CREATE TEMP TABLE c2_temporary_probe (id integer) ON COMMIT DROP"))
        else:
            assert_permission_denied(factory, "CREATE TEMP TABLE c2_temporary_probe (id integer)")


def test_postgres_skyddad_vy_matchar_befintliga_bolagsmatt(role_database, monkeypatch):
    from datetime import date
    from decimal import Decimal

    from models import InsuredPerson, Policy, PolicyBenefit, PremiumTransaction
    from services import MemoryEventLog, OperationContext, ServiceLayer
    from services.operations import common

    db = role_database
    with db.engine.connect() as conn:
        today = conn.scalar(text("SELECT CURRENT_DATE"))
    monkeypatch.setattr(common, "today", lambda: today)
    month = today.replace(day=1)
    service = ServiceLayer(session_factory=db.factory, events=MemoryEventLog())

    def compare():
        result = service.execute("get_company_metrics", OperationContext(actor=OWNER), {"month": month}).output
        with db.roles["aggregates"]() as session:
            row = session.execute(text(f"SELECT * FROM {METRICS_VIEW} WHERE period_from = :month"),
                                  {"month": month}).mappings().one()
        assert dict(row) == result.model_dump(exclude={"read_at"})
        return result

    assert compare().paid_state == "suppressed"
    with db.factory() as session:
        for i in range(9):
            person = InsuredPerson(personal_id_number=f"19800101{i:04d}", first_name="Test", last_name="Test",
                                   employer_id=db.ids.employer, employment_start_date=date(2020, 1, 1))
            session.add(person)
            session.flush()
            policy = Policy(policy_number=f"ROLE-{i:04d}", insured_person_id=person.id,
                            signed_date=date(2020, 1, 1), start_date=date(2020, 1, 1))
            session.add(policy)
            session.flush()
            benefit = PolicyBenefit(policy_id=policy.id, benefit_type="retirement_dc", start_date=date(2020, 1, 1))
            session.add(benefit)
            session.flush()
            session.add(PremiumTransaction(benefit_id=benefit.id, period_month=month, transaction_type="adjustment",
                                           amount_sek=Decimal("100"), status="paid", paid_date=month))
        session.add(PremiumTransaction(benefit_id=db.ids.benefit, period_month=month, transaction_type="adjustment",
                                       amount_sek=Decimal("-5"), status="paid", paid_date=month))
    result = compare()
    assert (result.insured_count, result.paid_state, result.paid_sek) == (10, "available", Decimal("895"))
    with db.factory() as session:
        session.execute(text("UPDATE premium_transactions SET paid_date = NULL WHERE id = "
                             "(SELECT id FROM premium_transactions WHERE status = 'paid' AND transaction_type = 'adjustment' LIMIT 1)"))
    assert compare().paid_state == "failed"
