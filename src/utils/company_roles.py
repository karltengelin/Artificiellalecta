"""Postgres-rättigheter för bolagsuppdrag och skyddade bolagsmått."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from utils.agent_roles import RoleGrants, _check_identifier

MISSION_ROLE = "company_missions"
AGGREGATE_ROLE = "company_aggregates"
METRICS_VIEW = "company_metrics_aggregate"

COMPANY_ROLE_GRANTS = {
    "company_missions": RoleGrants(
        role=MISSION_ROLE, select=("company_missions",), insert=("company_missions",),
        update=("company_missions",), returning_columns=(),
    ),
    "company_aggregates": RoleGrants(
        role=AGGREGATE_ROLE, select=(METRICS_VIEW,), insert=(), returning_columns=(),
    ),
}


def inspect_company_privileges(conn: Connection, grants: RoleGrants, schema: str = "public") -> list[str]:
    """Kontrollera effektiva rättigheter, även sådana som kommer från PUBLIC."""
    _check_identifier(schema)
    _check_identifier(grants.role)
    problems = []
    role = conn.execute(text("SELECT rolcanlogin, rolreplication FROM pg_roles WHERE rolname = :r"),
                        {"r": grants.role}).one_or_none()
    if not role:
        return [f"Rollen {grants.role} finns inte"]
    if not role.rolcanlogin or role.rolreplication:
        problems.append(f"{grants.role} måste vara en inloggning utan replikeringsrättighet")
    if temporary_tables_allowed(conn, grants.role):
        problems.append(f"{grants.role} får skapa temporära tabeller. PUBLIC TEMP kräver separat beslut")
    if conn.scalar(text("SELECT has_database_privilege(:r, current_database(), 'CREATE')"), {"r": grants.role}):
        problems.append(f"{grants.role} får skapa scheman i databasen")
    schemas = conn.execute(text("""
        SELECT nspname FROM pg_namespace
        WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'
          AND has_schema_privilege(:r, oid, 'CREATE')
    """), {"r": grants.role}).scalars()
    problems.extend(f"{grants.role} får skapa objekt i {name}" for name in schemas)
    rows = conn.execute(text("""
        SELECT n.nspname, c.relname, p.privilege,
               has_table_privilege(:r, c.oid, p.privilege) AS allowed,
               CASE WHEN p.privilege IN ('SELECT', 'INSERT', 'UPDATE', 'REFERENCES')
                    THEN has_any_column_privilege(:r, c.oid, p.privilege) ELSE false END AS column_allowed
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        CROSS JOIN unnest(ARRAY['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'TRUNCATE', 'REFERENCES', 'TRIGGER'])
            AS p(privilege)
        WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f')
          AND n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
          AND (n.nspname = :s OR has_schema_privilege(:r, n.oid, 'USAGE'))
    """), {"r": grants.role, "s": schema}).all()
    for namespace, table, privilege, allowed, column_allowed in rows:
        expected = namespace == schema and table in {
            "SELECT": grants.select, "INSERT": grants.insert, "UPDATE": grants.update,
        }.get(privilege, ())
        if bool(allowed) != expected or (column_allowed and not expected):
            problems.append(f"{namespace}.{table}: oväntad {privilege}-rättighet")
    sequences = conn.execute(text("""
        SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind = 'S' AND n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
          AND has_schema_privilege(:r, n.oid, 'USAGE')
          AND CASE WHEN c.relkind = 'S' THEN has_sequence_privilege(:r, c.oid, 'USAGE, SELECT, UPDATE')
                   ELSE false END
    """), {"r": grants.role}).all()
    problems.extend(f"Oväntad sekvensrättighet på {ns}.{name}" for ns, name in sequences)
    functions = conn.execute(text("""
        SELECT n.nspname, p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE p.prosecdef AND n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
          AND has_schema_privilege(:r, n.oid, 'USAGE') AND has_function_privilege(:r, p.oid, 'EXECUTE')
    """), {"r": grants.role}).all()
    problems.extend(f"Åtkomlig SECURITY DEFINER-rutin {ns}.{name} behöver granskas" for ns, name in functions)
    return problems


def temporary_tables_allowed(conn: Connection, role: str) -> bool:
    """TEMP kan komma från PUBLIC och kan inte nekas per enskild roll."""
    _check_identifier(role)
    return bool(conn.scalar(text("SELECT has_database_privilege(:r, current_database(), 'TEMPORARY')"), {"r": role}))


def metrics_view_sql(schema: str = "public") -> str:
    """Samma mått och småcellsskydd som get_company_metrics, för 12 månader."""
    _check_identifier(schema)
    q = f'"{schema}"'
    return f"""
CREATE OR REPLACE VIEW {q}."{METRICS_VIEW}" WITH (security_barrier = true) AS
WITH months AS (
    SELECT m::date AS period_from, (m + interval '1 month')::date AS period_to
    FROM generate_series(
        date_trunc('month', CURRENT_DATE) - interval '11 months',
        date_trunc('month', CURRENT_DATE), interval '1 month'
    ) AS m
), population AS (
    SELECT count(*) AS n FROM {q}.insured_persons
), invalid AS (
    SELECT EXISTS (
        SELECT 1 FROM {q}.premium_transactions
        WHERE status = 'paid' AND transaction_type IN ('premium', 'adjustment')
          AND (paid_date IS NULL OR paid_date > CURRENT_DATE)
    ) AS bad
), paid AS (
    SELECT date_trunc('month', t.paid_date)::date AS month,
           sum(t.amount_sek) AS amount, count(DISTINCT p.insured_person_id) AS persons
    FROM {q}.premium_transactions t
    JOIN {q}.policy_benefits b ON b.id = t.benefit_id
    JOIN {q}.policies p ON p.id = b.policy_id
    WHERE t.status = 'paid' AND t.transaction_type IN ('premium', 'adjustment')
      AND t.paid_date >= (date_trunc('month', CURRENT_DATE) - interval '11 months')::date
      AND t.paid_date < (date_trunc('month', CURRENT_DATE) + interval '1 month')::date
    GROUP BY 1
)
SELECT CURRENT_DATE AS as_of_date, m.period_from, m.period_to,
       CASE WHEN n > 0 AND n < 10 THEN NULL ELSE n END AS insured_count,
       (n > 0 AND n < 10) AS insured_suppressed,
       CASE WHEN bad OR (n > 0 AND n < 10) OR (persons > 0 AND persons < 10)
            THEN NULL ELSE amount END AS paid_sek,
       CASE WHEN bad THEN 'failed'
            WHEN (n > 0 AND n < 10) OR (persons > 0 AND persons < 10)
            THEN 'suppressed' ELSE 'available' END AS paid_state
FROM months m CROSS JOIN population CROSS JOIN invalid
CROSS JOIN LATERAL (
    SELECT coalesce(paid.amount, 0) AS amount, coalesce(paid.persons, 0) AS persons
    FROM (SELECT 1) singleton LEFT JOIN paid ON paid.month = m.period_from
) totals
""".strip()
