"""C3:s webbgräns med lokala databaser och en skriptad modell."""

from contextlib import ExitStack, contextmanager
from dataclasses import replace
from datetime import UTC, datetime
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from agents.company_missions import CompanyMissions
from agents.company_store import MissionStore, missions
from agents.trace import run_trace
from models.flow import ArchiveBase, Flow, FlowStep
from services import Actor, ServiceLayer
from services.db import session_factory_for
from services.errors import ConflictError, NotFoundError, ServiceConfigError
from tests.test_company_missions import ORIGIN, PASSWORD, client, hidden
from utils.preview_environment import CodeInfo, CopyInfo, PreviewNotice
from web.app import create_app
from web.config import WebConfigError, WebSettings
from web.database import CompanyMissionConnections, build_company_missions, preview_dataset, preview_session_factory


@pytest.fixture(scope="module")
def password_hash():
    return PasswordHasher().hash(PASSWORD)


def sign_in(web, username):
    page = web.get("/logga-in")
    response = web.post("/logga-in", headers=ORIGIN, data={
        "csrf_token": hidden(page, "csrf_token"), "username": username, "password": PASSWORD,
    })
    assert response.status_code == 303


def csrf(app, web):
    session = app.state.operator_auth.resolve(web.cookies.get("__Host-al-operator-demo"))
    assert session is not None
    return session.csrf_token


@pytest.fixture
def identities(tmp_path, password_hash):
    settings = WebSettings(
        demo_path=tmp_path / "c3.db", allowed_hosts=("testserver",), portal_login=True,
        operator_id="alice", operator_password_hash=password_hash, operator_dataset_id="dataset-a",
        team_accounts=(("compliance", "team", password_hash),),
    )
    with ExitStack() as stack:
        def open_app(config):
            app = create_app(settings=config, company_ai=client())
            web = stack.enter_context(TestClient(app, base_url="https://testserver", follow_redirects=False))
            sign_in(web, config.operator_id)
            return app, web

        alice, alice_web = open_app(settings)
        team_web = stack.enter_context(TestClient(alice, base_url="https://testserver", follow_redirects=False))
        sign_in(team_web, "team")
        bob, bob_web = open_app(replace(settings, operator_id="bob", team_accounts=()))
        other, other_web = open_app(replace(settings, operator_dataset_id="dataset-b", team_accounts=()))
        yield SimpleNamespace(alice=alice, alice_web=alice_web, team_web=team_web, bob=bob,
                              bob_web=bob_web, other=other, other_web=other_web)


def test_samtal_och_aldre_adresser_avgransas_till_operator_och_dataset(identities):
    ctx = identities
    pilot = ctx.alice.state.company_missions
    row = pilot.start(uuid4().hex, Actor.human("alice"), "Alisens privata fråga")
    ident = row["id"]
    for path in (f"/samtal/{ident}", f"/central/fragor/{ident}", f"/central/bolagsuppdrag/{ident}"):
        assert ctx.alice_web.get(path).status_code == 200
        for web in (ctx.bob_web, ctx.other_web):
            response = web.get(path)
            assert response.status_code == 404
            assert "Alisens privata fråga" not in response.text
        assert ctx.team_web.get(path).status_code == 403
    for web in (ctx.bob_web, ctx.other_web):
        for path in ("/samtal", "/central/fragor", "/central/bolagsuppdrag"):
            assert "Alisens privata fråga" not in web.get(path).text
        for path in (f"/samtal/{ident}/dokument/run/rapport.pdf",
                     f"/central/fragor/{ident}/utkast/assignment/analys.md",
                     f"/central/bolagsuppdrag/{ident}/spar/run"):
            assert web.get(path).status_code == 404
    assert pilot.store.get(ident, Actor.human("alice"))["revision"] == row["revision"]


def test_skrivvagar_kraver_operator_csrf_och_aktuell_agare(identities):
    ctx = identities
    pilot = ctx.alice.state.company_missions
    row = pilot.start(uuid4().hex, Actor.human("alice"), "Privat beställning")
    ident = row["id"]
    for app, web in ((ctx.bob, ctx.bob_web), (ctx.other, ctx.other_web)):
        token = csrf(app, web)
        for path, fields in (
            (f"/samtal/{ident}", {"key": uuid4().hex, "goal": "Förtydligande"}),
            (f"/samtal/{ident}/beslut", {"seen": "fel", "verdict": "approved"}),
            (f"/central/fragor/{ident}/precisera", {"key": uuid4().hex, "goal": "Förtydligande"}),
            (f"/central/bolagsuppdrag/{ident}/granska", {"seen": "fel", "verdict": "approved"}),
            (f"/central/fragor/{ident}/ta-over", {"note": "Övertagande"}),
            (f"/central/fragor/{ident}/kor", {}),
            (f"/central/fragor/{ident}/avbrott", {}),
        ):
            result = web.post(path, headers=ORIGIN, data={"csrf_token": token, "revision": row["revision"], **fields})
            assert result.status_code == 404, (path, result.text)
    for path in ("/samtal", f"/samtal/{ident}", f"/central/fragor/{ident}/precisera"):
        result = ctx.alice_web.post(path, headers=ORIGIN, data={
            "csrf_token": "fel", "revision": row["revision"], "key": uuid4().hex, "goal": "Ny fråga",
        } if path.endswith("precisera") or path == f"/samtal/{ident}" else {
            "csrf_token": "fel", "key": uuid4().hex, "goal": "Ny fråga",
        })
        assert result.status_code == 403
    token = csrf(ctx.alice, ctx.alice_web)
    assert ctx.alice_web.post("/samtal", headers=ORIGIN, data={
        "csrf_token": token, "key": uuid4().hex, "goal": "Ny fråga", "actor": "bob",
    }).status_code == 400
    assert ctx.team_web.post("/samtal", headers=ORIGIN, data={
        "csrf_token": token, "key": uuid4().hex, "goal": "Ny fråga",
    }).status_code == 403
    assert pilot.store.get(ident, Actor.human("alice"))["revision"] == row["revision"]


def test_lagringen_avgransar_miljo_och_dataset_vid_samma_databas(identities):
    factory = identities.alice.state.service._session_factory
    original = identities.alice.state.company_missions.store
    actor = Actor.human("alice")
    row = identities.alice.state.company_missions.start(uuid4().hex, actor, "Privat beställning")
    for store in (MissionStore(factory, environment="svc_test", dataset="dataset-a"),
                  MissionStore(factory, environment="demo", dataset="dataset-b")):
        assert store.list(actor) == []
        with pytest.raises(NotFoundError):
            store.get(row["id"], actor)
        with pytest.raises(NotFoundError), store.edit(row["id"], actor, revision=row["revision"]):
            pass
    assert original.get(row["id"], actor)["revision"] == row["revision"]


@pytest.mark.parametrize("environment", ["svc_test", "lakebase"])
def test_utan_uttrycklig_konfiguration_oppnas_ingen_bolagsanslutning(environment, identities, monkeypatch):
    settings = replace(identities.alice.state.settings, database=environment)
    factory = Mock(side_effect=AssertionError("Gemensam anslutning får inte användas"))
    assert build_company_missions(settings, SimpleNamespace(_session_factory=factory), None, None) is None
    factory.assert_not_called()
    monkeypatch.setattr("web.database.build_company_missions", Mock(side_effect=AssertionError("Aktivering")))
    app = create_app(service=identities.alice.state.service, settings=settings)
    assert app.state.company_missions is None
    with pytest.raises(WebConfigError):
        create_app(service=identities.alice.state.service, settings=settings, company_ai=client())


@pytest.fixture
def preview_copy():
    return CopyInfo("20261219T100000Z", "2026-12-19T10:00:00", "2026-12-19T11:00:00", 10, 20)


def postgres_factory(role, copy, *, database="svc_test", schemas=("forhandsmiljo",), elevated=False, temp=False):
    class Session:
        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        def execute(self, statement):
            sql = str(statement)
            if "FROM pg_namespace" in sql:
                row = (database, schemas, copy.as_json(), role, role)
                return SimpleNamespace(one_or_none=lambda: row)
            assert "session_user" in sql
            return SimpleNamespace(one=lambda: (role, role, elevated, False, temp))

    @contextmanager
    def scope():
        yield Session()

    return scope


def test_forhandsanslutningen_avvisar_fel_databas_schema_och_kopia(preview_copy):
    for source in (
        postgres_factory("company_missions", preview_copy, database="other"),
        postgres_factory("company_missions", preview_copy, schemas=("forhandsmiljo", "public")),
        postgres_factory("company_missions", replace(preview_copy, restored_at="senare")),
    ):
        with pytest.raises(ServiceConfigError), preview_session_factory(source, preview_copy)():
            pass
    source = postgres_factory("company_missions", preview_copy)
    with preview_session_factory(source, preview_copy)() as session:
        assert session.get_bind().dialect.name == "postgresql"
    with pytest.raises(ServiceConfigError), preview_session_factory(source, preview_copy, login="app_backend")():
        pass


def test_postgres_konstruktorn_har_ingen_gemensam_reservanslutning(preview_copy):
    source = postgres_factory("company_missions", preview_copy)
    with pytest.raises(ServiceConfigError):
        CompanyMissions(source, SimpleNamespace(), None, None, dataset="copy")
    with pytest.raises(ServiceConfigError):
        CompanyMissions(source, SimpleNamespace(), None, None, dataset="copy", environment="svc_test",
                        team_services={})


def test_postgres_byggaren_kraver_kompletta_roller_och_ratt_kopia(preview_copy, password_hash, monkeypatch):
    settings = WebSettings(database="svc_test", operator_password_hash=password_hash,
                           operator_dataset_id=preview_dataset(preview_copy),
                           preview=PreviewNotice(preview_copy, CodeInfo("test", "test", "abc", False)))
    service = ServiceLayer(session_factory=postgres_factory("app_backend", preview_copy))
    connections = CompanyMissionConnections(
        missions=postgres_factory("company_missions", preview_copy),
        aggregates=postgres_factory("company_aggregates", preview_copy),
        teams={name: postgres_factory(f"agent_{name}", preview_copy) for name in ("aktuarie", "compliance")},
        validation=postgres_factory("app_backend", preview_copy),
    )
    constructor = Mock(return_value=object())
    monkeypatch.setattr("agents.company_missions.CompanyMissions", constructor)
    for invalid in (replace(settings, operator_dataset_id="svc_test:current"),
                    replace(settings, preview=None),
                    replace(settings, operator_password_hash=None)):
        with pytest.raises(WebConfigError):
            build_company_missions(invalid, service, None, None, connections=connections)
    with pytest.raises(WebConfigError):
        build_company_missions(settings, service, None, None, connections=replace(connections, teams={}))
    constructor.assert_not_called()
    result = build_company_missions(settings, service, None, None, connections=connections)
    assert result is constructor.return_value
    args, kwargs = constructor.call_args
    assert kwargs["environment"] == "svc_test" and kwargs["dataset"] == preview_dataset(preview_copy)
    assert set(kwargs["team_services"]) == {"aktuarie", "compliance"}
    for factory in (args[0], kwargs["reading_service"]._session_factory,
                    kwargs["team_services"]["aktuarie"]._session_factory,
                    kwargs["team_services"]["compliance"]._validation_session_factory):
        with factory():
            pass
    wrong = replace(connections, missions=postgres_factory("app_backend", preview_copy))
    build_company_missions(settings, service, None, None, connections=wrong)
    with pytest.raises(ServiceConfigError), constructor.call_args.args[0]():
        pass
    elevated = replace(connections, teams={
        **connections.teams, "aktuarie": postgres_factory("agent_aktuarie", preview_copy, elevated=True),
    })
    build_company_missions(settings, service, None, None, connections=elevated)
    with pytest.raises(ServiceConfigError), constructor.call_args.kwargs["team_services"]["aktuarie"]._session_factory():
        pass


def test_postgres_separata_roller_i_disponibelt_lokalt_kluster(preview_copy, password_hash):
    """DDL tillåts endast i ett uttryckligen angivet, disponibelt lokalt kluster."""
    address = os.environ.get("C3_LOCAL_POSTGRES_URL")
    expected_dir = os.environ.get("C3_LOCAL_POSTGRES_DIR")
    if not address or not expected_dir:
        pytest.skip("Eget disponibelt C3-kluster är inte angivet")
    url = make_url(address)
    if url.get_backend_name() != "postgresql" or url.host not in ("127.0.0.1", "::1") or url.database != "svc_test":
        pytest.fail("C3-provet kräver en uttrycklig lokal svc_test-adress")
    expected = Path(expected_dir).resolve()
    temp_root = (Path(__file__).resolve().parents[1] / "tmp").resolve()
    if expected.name != "data" or expected.parent.parent != temp_root or not expected.parent.name.startswith(
            "c3-isolated-postgres-"):
        pytest.fail("C3-klustrets datakatalog måste ligga i repots tillfälliga C3-katalog")
    roles = ("app_backend", "company_missions", "company_aggregates", "agent_aktuarie", "agent_compliance")
    admin = create_engine(url)
    created = False

    def verify(conn):
        database, directory = conn.execute(text("SELECT current_database(), current_setting('data_directory')")).one()
        if database != "svc_test" or Path(directory).resolve() != expected:
            pytest.fail("C3-klustrets identitet stämmer inte. Inga ändringar utfördes.")

    try:
        with admin.begin() as conn:
            verify(conn)
            if conn.scalar(text("SELECT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'forhandsmiljo')")):
                pytest.fail("Förhandsschemat finns redan. Inga ändringar utfördes.")
            if conn.scalar(text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = ANY(:roles))"),
                           {"roles": list(roles)}):
                pytest.fail("C3:s syntetiska roller finns redan. Inga ändringar utfördes.")
            if not conn.scalar(text("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_database d, LATERAL aclexplode(coalesce(d.datacl, acldefault('d', d.datdba))) a
                    WHERE d.datname = current_database() AND a.grantee = 0 AND a.privilege_type = 'TEMPORARY'
                )
            """)):
                pytest.fail("Klusterprovet kräver PUBLIC TEMP i utgångsläget.")
            for role in roles:
                conn.exec_driver_sql(f"CREATE ROLE {role} LOGIN")
            conn.exec_driver_sql("REVOKE TEMPORARY ON DATABASE svc_test FROM PUBLIC")
            conn.exec_driver_sql("CREATE SCHEMA forhandsmiljo AUTHORIZATION app_backend")
            literal = conn.scalar(text("SELECT quote_literal(:value)"), {"value": preview_copy.as_json()})
            conn.exec_driver_sql(f"COMMENT ON SCHEMA forhandsmiljo IS {literal}")
            conn.exec_driver_sql("SET LOCAL search_path TO forhandsmiljo")
            missions.metadata.create_all(conn)
            conn.exec_driver_sql("ALTER TABLE company_missions OWNER TO app_backend")
            conn.exec_driver_sql("CREATE VIEW company_metrics_aggregate AS SELECT 42::integer AS insured_count")
            conn.exec_driver_sql("GRANT USAGE ON SCHEMA forhandsmiljo TO company_missions, company_aggregates, "
                                 "agent_aktuarie, agent_compliance")
            conn.exec_driver_sql("GRANT SELECT, INSERT, UPDATE ON company_missions TO company_missions")
            conn.exec_driver_sql("GRANT SELECT ON company_metrics_aggregate TO company_aggregates")
        created = True
        with ExitStack() as stack:
            def factory(role):
                engine = create_engine(url.set(username=role), connect_args={"options": "-csearch_path=forhandsmiljo"})
                stack.callback(engine.dispose)
                return session_factory_for(engine)

            trusted_factory = factory("app_backend")
            service = ServiceLayer(session_factory=trusted_factory)
            connections = CompanyMissionConnections(
                missions=factory("company_missions"), aggregates=factory("company_aggregates"),
                teams={name: factory(f"agent_{name}") for name in ("aktuarie", "compliance")},
                validation=trusted_factory,
            )
            settings = WebSettings(database="svc_test", operator_password_hash=password_hash,
                                   operator_dataset_id=preview_dataset(preview_copy),
                                   preview=PreviewNotice(preview_copy, CodeInfo("test", "test", "abc", False)))
            pilot = build_company_missions(settings, service, None, None, connections=connections)
            actor = Actor.human("alice")
            row = pilot.store.create(uuid4().hex, actor, {"briefs": [{"key": "1", "goal": "Fråga"}]})
            assert (pilot.store.environment, pilot.store.dataset) == ("svc_test", settings.dataset_ref)
            with pytest.raises(NotFoundError):
                pilot.store.get(row["id"], Actor.human("bob"))
            with pilot.store.edit(row["id"], actor, revision=1) as state:
                state["claim"] = "run-1"
            with pytest.raises(ConflictError), pilot.store.edit(row["id"], actor, revision=1):
                pass
            with pytest.raises(ConflictError), pilot.store.edit(row["id"], actor, revision=2, claim="fel"):
                pass
            with pilot.reading_service._session_factory() as session:
                assert session.scalar(text("SELECT insured_count FROM company_metrics_aggregate")) == 42
            for scope, sql in (
                (pilot.store.factory, "CREATE TEMP TABLE forbidden (id integer)"),
                (pilot.store.factory, "DELETE FROM company_missions"),
                (pilot.reading_service._session_factory, "SELECT * FROM company_missions"),
                (pilot.team_services["aktuarie"]._session_factory, "SELECT * FROM company_missions"),
                (pilot.team_services["compliance"]._session_factory, "SELECT * FROM company_missions"),
            ):
                with pytest.raises(DBAPIError) as error, scope() as session:
                    session.execute(text(sql))
                assert error.value.orig.pgcode == "42501"
    finally:
        if created:
            with admin.begin() as conn:
                verify(conn)
                conn.exec_driver_sql("DROP SCHEMA forhandsmiljo CASCADE")
                conn.exec_driver_sql("GRANT TEMPORARY ON DATABASE svc_test TO PUBLIC")
                for role in reversed(roles):
                    conn.exec_driver_sql(f"DROP ROLE {role}")
        admin.dispose()


def test_arkivets_aldre_adresser_och_filer_foljer_code_change_agaren(identities, monkeypatch):
    ctx = identities
    archive = ctx.alice.state.mission_archive
    private, shared = "FLOW-000001", "FLOW-000002"
    with archive.factory() as session:
        ArchiveBase.metadata.create_all(session.connection())
        session.add_all([
            Flow(flow_id=private, flow_type="rule_change_code", definition_version="1",
                 status="completed", input={"text": "Privat underlag"}, created_by="alice",
                 finished_at=datetime.now(UTC)),
            Flow(flow_id=shared, flow_type="product_report", definition_version="1",
                 status="waiting_gate", input={}, created_by="alice"),
        ])
        session.flush()
        session.add(FlowStep(flow_id=private, step_key="render", position=1, kind="system",
                             title="Leverans", status="completed", team="compliance", run_id="run-1",
                             result_hash="abc", result={"delivery": {"version": 1, "files": {"rapport.md": "abc"}}},
                             artifact_refs=["utkast:compliance/run-1/analys.md"]))
    read_delivery = Mock(return_value=b"Rapport")
    read_draft = Mock(return_value=b"Utkast")
    read_trace = Mock(return_value=run_trace("run-1", []))
    archive.deliveries = SimpleNamespace(read=read_delivery)
    archive.drafts = SimpleNamespace(read_draft=read_draft)
    monkeypatch.setattr("agents.mission_archive.read_run_trace", read_trace)
    listing = ctx.bob_web.get("/central/uppdragsarkiv")
    assert shared in listing.text and private not in listing.text
    for base in ("/central/uppdragsarkiv", "/floden", "/central/fragor",
                 "/team/aktuarie/rapporter", "/team/aktuarie/uppdrag"):
        assert ctx.alice_web.get(f"{base}/{private}").status_code == 200
        assert ctx.bob_web.get(f"{base}/{private}").status_code == 404
    for suffix in ("/leverans/1/rapport.md", "/steg/render/utkast/analys.md", "/steg/render/journal"):
        assert ctx.bob_web.get(f"/central/uppdragsarkiv/{private}{suffix}").status_code == 404
    read_delivery.assert_not_called()
    read_draft.assert_not_called()
    read_trace.assert_not_called()
    assert ctx.alice_web.get(f"/central/uppdragsarkiv/{private}/leverans/1/rapport.md").content == b"Rapport"
    assert ctx.alice_web.get(f"/central/uppdragsarkiv/{private}/steg/render/utkast/analys.md").content == b"Utkast"
    assert ctx.alice_web.get(f"/central/uppdragsarkiv/{private}/steg/render/journal").status_code == 200
