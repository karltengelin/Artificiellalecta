"""Läs modellens öppning och bolagsregister via en avgränsad Lakebase-vy."""

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from capital.lakebase_status import ROLE, CapitalStatusUnavailable, reader
from capital.model_portfolio import validate_opening
from services.errors import InvalidInputError

VIEW = "kapital_modellportfolj"
_SELECT = """
SELECT p.scenario_code, p.scenario_basis, p.funding_basis, p.opening_cash_sek,
       h.instrument_key AS instrument, h.name, h.allocation_bucket AS bucket,
       t.quantity, t.execution_price AS price, t.gross_sek AS gross, t.cost_sek AS cost
FROM portfolios AS p
JOIN portfolio_holdings AS h ON h.portfolio_id = p.id
JOIN trades AS t ON t.portfolio_holding_id = h.id
WHERE p.scenario_basis->>'kind' = 'certa-modellportfolj-v1'
  AND t.status = 'executed' AND t.side = 'buy'
  AND t.approval_basis @> '{"opening_inventory": true}'::jsonb
"""


def install_read_view(connection, *, grant=False):
    """DDL som körs separat från webbappen och den bokförande funktionen."""
    if grant:
        connection.execute(text("SET LOCAL search_path = public, pg_catalog"))
    view = f"public.{VIEW}" if grant else VIEW
    connection.execute(text(f"CREATE OR REPLACE VIEW {view} AS " + _SELECT))
    if grant:
        connection.execute(text(f"REVOKE ALL ON {view} FROM PUBLIC"))
        connection.execute(text(f"GRANT SELECT ON {view} TO {ROLE}"))


def select_opening(connection, scenario, *, public=False):
    relation = f"public.{VIEW}" if public else VIEW
    rows = connection.execute(text(f"""
        SELECT * FROM {relation} WHERE scenario_code = :scenario ORDER BY instrument LIMIT 65
    """), {"scenario": scenario}).mappings().all()
    if not rows or len(rows) > 64:
        raise CapitalStatusUnavailable("Modellportföljens öppning saknas eller överskrider läsgränsen.")
    first = rows[0]
    opening = validate_opening(first["scenario_basis"], first["funding_basis"], first["opening_cash_sek"], rows)
    if opening.model.scenario != scenario:
        raise CapitalStatusUnavailable("Modellportföljens identitet stämmer inte.")
    return opening


def read_model(database_url, scenario):
    try:
        with reader(database_url) as connection:
            return select_opening(connection, scenario, public=True)
    except (SQLAlchemyError, InvalidInputError, KeyError, TypeError, ValueError, ArithmeticError):
        raise CapitalStatusUnavailable from None
