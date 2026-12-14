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
from pathlib import Path

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.engine import Engine

from models.change_request import CHANGE_TABLES
from services import ServiceLayer
from services.db import session_factory_for
from utils.preview_environment import SCHEMA as PREVIEW_SCHEMA
from utils.preview_environment import PreviewError, describe_copy
from utils.preview_environment import database_url as preview_database_url
from web.agent import CaseAgent
from web.config import WebConfigError, WebSettings

SVC_TEST_SCHEMA = PREVIEW_SCHEMA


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


def build_company_missions(settings, service, requests, releases, *, ai=None):
    from agents.company_missions import CompanyMissions
    from capital.report_case import workspace_path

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
    CHANGE_TABLES[0].metadata.create_all(engine, tables=list(CHANGE_TABLES))
    return engine


#: Databaser där utvecklingsytan visas (B-065 D3). Lakebase först när ärendena förs in där med migrationen.
DEVELOPMENT_DATABASES = ("demo", "svc_test")


def has_change_tables(session_factory) -> bool:
    """Om ändringsärendenas tabeller finns. En kopia i förhandsmiljön från en backup tagen före
    migrationen får dem vid nästa återställning eller med `migrate_change_requests.py --forhandsmiljo`."""
    with session_factory() as session:
        names = set(inspect(session.connection()).get_table_names())
    return {table.name for table in CHANGE_TABLES} <= names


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
