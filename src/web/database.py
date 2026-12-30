"""Databasval för handläggar-UI:t – bygger tjänstelagret mot rätt databas.

Den enda modulen i `web` som rör SQLAlchemy. Försäkringsärenden går sedan genom
`ServiceLayer` och manuella ändringsärenden genom `ChangeRequests`.

| Val        | Databas                                                     | Tabeller                              |
|------------|-------------------------------------------------------------|---------------------------------------|
| `demo`     | SQLite-fil (`data/handlaggare_demo.db`, gitignorerad)       | Skapas med demobeståndet om filen saknas; nya tabeller läggs till |
| `svc_test` | Förhandsmiljön: schemat `forhandsmiljo` i `SERVICES_TEST_POSTGRES_URL`, en kopia av Lakebase (B-065, AP9) | Skapas aldrig här – kopian läses in med `scripts/preview/reset_preview.py` |
| `lakebase` | Beståndet via `DATABASE_URL`                                | Skapas aldrig – schemat ändras bara med migrationsskript |
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine

from services import ServiceLayer
from services.change_releases import ChangeReleases
from services.change_requests import ChangeRequests, create_change_tables
from services.db import AGENT_ROLES, SessionFactory, session_factory_for
from services.errors import ServiceConfigError
from utils.preview_environment import SCHEMA as PREVIEW_SCHEMA
from utils.preview_environment import CopyInfo, PreviewError, describe_copy
from utils.preview_environment import database_url as preview_database_url
from web.agent import CaseAgent
from web.config import WebConfigError, WebSettings

SVC_TEST_SCHEMA = PREVIEW_SCHEMA


@dataclass(frozen=True)
class CompanyMissionConnections:
    missions: SessionFactory
    aggregates: SessionFactory
    teams: Mapping[str, SessionFactory]
    validation: SessionFactory


def preview_dataset(copy: CopyInfo) -> str:
    """En återställd kopia får en egen referens även när samma backup läses in igen."""
    digest = sha256(copy.as_json().encode("utf-8")).hexdigest()
    return f"svc_test:{digest[:32]}"


def preview_session_factory(source: SessionFactory, copy: CopyInfo, *, login: str | None = None) -> SessionFactory:
    """Kontrollera databas, sökväg och kopia vid varje anslutning."""
    @contextmanager
    def scope():
        with source() as session:
            if session.get_bind().dialect.name != "postgresql":
                raise ServiceConfigError("Bolagets förhandsanslutning kräver Postgres")
            target = session.execute(text("""
                SELECT current_database(), current_schemas(false),
                       obj_description(oid, 'pg_namespace'), session_user, current_user
                FROM pg_namespace WHERE nspname = current_schema()
            """)).one_or_none()
            if target is None:
                raise ServiceConfigError("Bolagets förhandsschema saknas")
            database, schemas, comment, session_user, current_user = target
            if database != "svc_test" or list(schemas) != [SVC_TEST_SCHEMA] or CopyInfo.from_json(comment) != copy:
                raise ServiceConfigError("Bolagsanslutningen hör till en annan miljö eller datasetkopia")
            if login is not None and (session_user != login or current_user != login):
                raise ServiceConfigError(f"Bolagsanslutningen kräver inloggningen {login}")
            yield session

    return scope


def build_service(settings: WebSettings) -> ServiceLayer:
    return build_services(settings)[0]


def build_services(settings: WebSettings) -> tuple[ServiceLayer, CaseAgent]:
    engine = build_engine(settings)
    session_factory = session_factory_for(engine)
    return _services_for(settings, session_factory)


def _services_for(settings: WebSettings, session_factory):
    service = ServiceLayer(session_factory=session_factory)
    if settings.database == "lakebase":
        from services.db import agent_service_layer

        agent = CaseAgent(agent_service_factory=agent_service_layer, simulated_role=False)
    else:
        # Demo- och testdatabasen: samma anslutning, rollen simuleras (B-033 val H)
        agent = CaseAgent(
            agent_service_factory=lambda: ServiceLayer(
                session_factory=session_factory, validation_session_factory=session_factory,
                agent_role="agent_forsakring",
            ),
            simulated_role=True,
        )
    return service, agent


def build_company_missions(settings, service, requests, releases, *, ai=None, connections=None):
    from agents.company_missions import CompanyMissions
    from capital.report_case import workspace_path

    if settings.database == "demo":
        if connections is not None:
            raise WebConfigError("Separata bolagsanslutningar gäller förhandsmiljön")
    elif connections is None:
        return None
    elif settings.database == "svc_test":
        from agents.company_connections import company_session_factory

        if not isinstance(connections, CompanyMissionConnections) or not isinstance(connections.teams, Mapping):
            raise WebConfigError("Bolagets förhandsanslutningar är ofullständiga")
        copy = settings.preview.copy if settings.preview else None
        if (copy is None or settings.operator_dataset_id != preview_dataset(copy)
                or settings.operator_password_hash is None):
            raise WebConfigError("Bolagets förhandsmiljö kräver operatörsinloggning och kopians dataset-ID")
        if (not callable(connections.missions) or not callable(connections.aggregates)
                or not callable(connections.validation) or not {"aktuarie", "compliance"} <= connections.teams.keys()
                or any(name not in AGENT_ROLES or not callable(factory)
                       for name, factory in connections.teams.items())
                or not callable(service._session_factory)):
            raise WebConfigError("Bolagets förhandsanslutningar är ofullständiga")

        if (service.agent_role is not None or (requests is not None and not isinstance(requests, ChangeRequests))
                or (releases is not None and (not isinstance(releases, ChangeReleases)
                                              or requests is None or releases.requests is not requests))
                or (ai is not None and (requests is None or releases is None))):
            raise WebConfigError("Bolagets betrodda tjänster och ändringsärenden hör inte ihop")

        def guarded(factory, *, login=None):
            return preview_session_factory(factory, copy, login=login)

        trusted_factory = guarded(service._session_factory, login="app_backend")
        # Kontrollera den betrodda tjänstens mål innan uppdraget byggs.
        with trusted_factory():
            pass
        mission_factory = company_session_factory("missions", factory=guarded(connections.missions))
        validation = guarded(connections.validation, login="app_backend")
        trusted = ServiceLayer(
            session_factory=trusted_factory, validation_session_factory=validation,
            registry=service.registry, register=service.register, rules=service.rules,
        )
        if requests is not None:
            requests = ChangeRequests(trusted_factory)
            if releases is not None:
                releases = ChangeReleases(requests, releases.delivery, sandbox=releases.sandbox)
        team_services = {
            name: ServiceLayer(
                session_factory=company_session_factory(name, factory=guarded(factory)),
                validation_session_factory=validation, agent_role=AGENT_ROLES[name][0],
                registry=service.registry, register=service.register, rules=service.rules,
            ) for name, factory in connections.teams.items()
        }
        reading_service = ServiceLayer(
            session_factory=company_session_factory("aggregates", factory=guarded(connections.aggregates)),
            registry=service.registry, register=service.register, rules=service.rules,
        )
        return CompanyMissions(
            mission_factory, trusted, requests, releases, dataset=settings.dataset_ref,
            environment=settings.database, team_services=team_services, reading_service=reading_service, ai=ai,
        )
    else:
        raise WebConfigError("Bolagsanslutningar för Lakebase kräver separat införandebeslut")

    factory = service._session_factory
    with factory() as session:
        connection = session.connection()
        sqlite = connection.dialect.name == "sqlite"
        present = sqlite and inspect(connection).has_table("company_missions")
    if not sqlite or (ai is None and not present):
        return None
    capital_path = workspace_path(settings.demo_path) if settings.database == "demo" else None
    return CompanyMissions(factory, service, requests, releases, dataset=settings.dataset_ref, ai=ai,
                           capital_path=capital_path)


def build_actuary_service(settings, service):
    from services.db import agent_service_layer

    if settings.database == "lakebase":
        return agent_service_layer("aktuarie")
    return ServiceLayer(session_factory=service._session_factory,
                        validation_session_factory=service._session_factory, agent_role="agent_aktuarie")


def build_engine(settings: WebSettings) -> Engine:
    if settings.database == "demo":
        return demo_engine(settings.demo_path, keep_schema=settings.keep_schema)
    if settings.database == "svc_test":
        return svc_test_engine()
    return lakebase_engine()


def demo_engine(path: Path, *, keep_schema: bool = False) -> Engine:
    """Lokal SQLite-fil. Transaktionerna köas (BEGIN IMMEDIATE), som i tests/conftest.py.

    keep_schema: en befintlig fil öppnas som den är, utan nya tabeller – så att en provbild utan paket B:s
    steg 4–7 visar det som i Lakebase före migrationerna (paket B steg 8, Z13).
    """
    from utils.demo_data import create_demo_database

    created = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False, "timeout": 15})

    @event.listens_for(engine, "connect")
    def _autocommit_driver(dbapi_connection, _record):
        dbapi_connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def _begin_immediate(connection):
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    if created:
        if keep_schema:
            raise FileNotFoundError(f"{path} finns inte – ett oförändrat schema kräver en befintlig fil")
        create_demo_database(engine)
    elif not keep_schema:
        add_missing_tables(engine)
    # Ändringsärendena även när schemat i övrigt hålls oförändrat (keep_schema)
    create_change_tables(engine)
    return engine


#: Databaser där utvecklingsytan visas (B-065 D3). Tabellerna finns i Lakebase sedan 2026-12-19; ytan i drift är ett eget val.
DEVELOPMENT_DATABASES = ("demo", "svc_test")


def add_missing_tables(engine: Engine) -> None:
    """Nya tabeller (t.ex. `cases`, Fas 5) i en befintlig demo- eller testdatabas. Används aldrig
    mot Lakebase – där gäller migrationsskripten."""
    from utils.demo_data import add_missing_demo_tables

    add_missing_demo_tables(engine)


def svc_test_engine() -> Engine:
    """Förhandsmiljön: kopian av Lakebase i den isolerade testdatabasen – aldrig Lakebase-beståndet.

    Inga tabeller skapas och inget bestånd läggs till. Saknas kopian stoppar starten med en hänvisning till
    återställningsskriptet; en ändring som behöver nya tabeller prövar sin migration mot kopian uttryckligen.
    """
    try:
        url = preview_database_url(os.environ)
        if describe_copy(url) is None:
            raise PreviewError(
                "Förhandsmiljön har ingen kopia av Lakebase – kör scripts/preview/reset_preview.py först"
            )
    except PreviewError as exc:
        raise WebConfigError(str(exc)) from None
    # pool_pre_ping: serverlös Postgres stänger vilande anslutningar
    return create_engine(
        url, pool_pre_ping=True, connect_args={"options": f"-csearch_path={SVC_TEST_SCHEMA}"}
    )


def lakebase_engine() -> Engine:
    """Beståndet. Inga tabeller skapas och inget seedas härifrån."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise WebConfigError("DATABASE_URL saknas – lägg in Lakebase-anslutningen i .env")
    return create_engine(url, pool_pre_ping=True)
