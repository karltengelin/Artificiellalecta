"""Kapitalets aggregerade driftstatus via en separat Lakebase-läsare."""

from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

ROLE = "kapital_driftlasare"
SOURCE = "public.kapital_driftstatus"
STATUS_TOOL = "read_capital_lakebase_status"
RESOURCES = ("portfolios", "portfolio_holdings", "trades")


class CapitalStatusUnavailable(RuntimeError):
    pass


@contextmanager
def reader(database_url: str):
    """Öppna en verifierad läsarroll i en skrivskyddad transaktion."""
    try:
        url = make_url(database_url)
        if url.get_backend_name() != "postgresql" or url.username != ROLE:
            raise CapitalStatusUnavailable
        engine = create_engine(url, connect_args={"connect_timeout": 5}, poolclass=NullPool, hide_parameters=True)
        try:
            with engine.connect() as conn, conn.begin():
                conn.execute(text("SET TRANSACTION READ ONLY"))
                conn.execute(text("SET LOCAL statement_timeout = '5s'"))
                if conn.execute(text("SELECT session_user, current_user")).one() != (ROLE, ROLE):
                    raise CapitalStatusUnavailable
                yield conn
        finally:
            engine.dispose()
    except (SQLAlchemyError, ImportError, ValueError):
        raise CapitalStatusUnavailable from None

def read_status(database_url: str) -> dict[str, int]:
    """Läs enbart den fasta statusvyn."""
    with reader(database_url) as conn:
        rows = conn.execute(text("SELECT resurs, radantal FROM public.kapital_driftstatus LIMIT 4")).all()
    counts = dict(rows)
    if len(rows) != len(RESOURCES) or counts.keys() != set(RESOURCES):
        raise CapitalStatusUnavailable
    if any(type(count) is not int or count < 0 for count in counts.values()):
        raise CapitalStatusUnavailable
    return {resource: counts[resource] for resource in RESOURCES}
