"""Postgres-schemat för bolagsuppdrag och bolagsmått."""

from sqlalchemy import MetaData, inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.schema import CreateIndex, CreateTable

from agents.company_store import missions
from utils.agent_roles import _check_identifier
from utils.company_roles import METRICS_VIEW, metrics_view_sql


def mission_table(schema: str):
    _check_identifier(schema)
    table = missions.to_metadata(MetaData(), schema=schema)
    for index in table.indexes:
        index.name = f"ix_company_missions_{'_'.join(column.name for column in index.columns)}"
    return table


def company_schema_statements(schema: str = "public") -> list[str]:
    table = mission_table(schema)
    return [str(CreateTable(table).compile(dialect=_postgres_dialect())).strip(),
            *(str(CreateIndex(index).compile(dialect=_postgres_dialect())) for index in table.indexes),
            metrics_view_sql(schema)]


def _postgres_dialect():
    from sqlalchemy.dialects import postgresql

    return postgresql.dialect()


def migrate_company_missions(conn: Connection, schema: str = "public") -> None:
    """Körs i anroparens transaktion. Roller och rättigheter sätts separat."""
    if conn.dialect.name != "postgresql":
        raise ValueError("Bolagsschemat kräver Postgres")
    table = mission_table(schema)
    inspector = inspect(conn)
    owner = conn.scalar(text("SELECT current_user"))
    existing = dict(conn.execute(text(
        "SELECT c.relname, pg_get_userbyid(c.relowner) FROM pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = :s"
    ), {"s": schema}).all())
    for name in (table.name, METRICS_VIEW):
        if name in existing and existing[name] != owner:
            raise ValueError(f"{schema}.{name} ägs av {existing[name]}, inte {owner}")
    if table.name in existing:
        columns = inspector.get_columns(table.name, schema=schema)
        if {c["name"] for c in columns} != set(table.c.keys()):
            raise ValueError("Befintlig uppdragstabell har ett annat schema")
        if any(c["nullable"] != table.c[c["name"]].nullable for c in columns):
            raise ValueError("Befintlig uppdragstabell har andra nullvillkor")
        if any(c["type"].compile(dialect=conn.dialect) != table.c[c["name"]].type.compile(dialect=conn.dialect)
               for c in columns):
            raise ValueError("Befintlig uppdragstabell har andra datatyper")
        if inspector.get_pk_constraint(table.name, schema=schema)["constrained_columns"] != ["id"]:
            raise ValueError("Befintlig uppdragstabell har en annan primärnyckel")
    table.create(conn, checkfirst=True)
    for index in table.indexes:
        index.create(conn, checkfirst=True)
    conn.exec_driver_sql(metrics_view_sql(schema))
