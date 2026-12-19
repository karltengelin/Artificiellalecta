"""Separata, verifierade Postgres-anslutningar för bolagsuppdrag."""

from contextlib import contextmanager

from sqlalchemy import text

from services.db import AGENT_ROLES, SessionFactory, database_session_factory
from services.errors import ServiceConfigError
from utils.company_roles import AGGREGATE_ROLE, MISSION_ROLE

COMPANY_CONNECTIONS = {
    "missions": (MISSION_ROLE, "COMPANY_MISSIONS_DATABASE_URL"),
    "aggregates": (AGGREGATE_ROLE, "COMPANY_AGGREGATES_DATABASE_URL"),
    **AGENT_ROLES,
}


def company_session_factory(name: str, *, factory: SessionFactory | None = None) -> SessionFactory:
    """Kräv en egen inloggning. Ingen reservanslutning används."""
    if name not in COMPANY_CONNECTIONS:
        raise ServiceConfigError(f"Okänd bolagsanslutning: {name}")
    role, env = COMPANY_CONNECTIONS[name]
    source = factory if factory is not None else database_session_factory(env)

    @contextmanager
    def scope():
        with source() as session:
            if session.get_bind().dialect.name != "postgresql":
                raise ServiceConfigError("Bolagsanslutningen kräver Postgres")
            login, current, elevated, member, temporary = session.execute(text("""
                SELECT session_user, current_user,
                       rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls OR rolreplication,
                       EXISTS (SELECT 1 FROM pg_auth_members WHERE member = r.oid),
                       has_database_privilege(current_user, current_database(), 'TEMPORARY')
                FROM pg_roles r WHERE rolname = current_user
            """)).one()
            if login != role or current != role or elevated or member:
                raise ServiceConfigError(f"Anslutningen måste vara en begränsad Postgres-inloggning som {role}")
            if name in ("missions", "aggregates") and temporary:
                raise ServiceConfigError(f"{role} har TEMP-rättighet som kräver separat beslut")
            yield session

    return scope
