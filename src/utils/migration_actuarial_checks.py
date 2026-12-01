"""Kontrollerad migration för aktuariens kontroller och kvartalsbokslut, A8 steg b–c (B-059, P6-A8-001 A8-6, A8-8
och A8-10).

Inför i **en** transaktion (databasschema.md §9m och §9n):

1. tabellen `actuarial_checks` med index och villkor (steg b);
2. tabellen `valuation_closings` med index och villkor (steg c);
3. ärendetypen `capital_buffer` i `ck_cases_type`, och bland ärendena utan person och arbetsgivare i
   `ck_cases_subject` (vidgas bara).

Inga rader ändras. **Förutsätter paket B steg 7:s migration** (dödsfallstabellerna och ärendetyperna), eftersom
villkoren läggs om ur modellerna. Bara tabellen avgör om migrationen är delvis införd.

**Torrkörning är standard** och körs i en `READ ONLY`-transaktion. En skarp körning kontrollerar i samma
transaktion att tabellen har modellens kolumner, att villkoren har modellens värden, att radantalen är
oförändrade och att ingen agentroll har rättigheter på tabellerna. Läsrätten för `agent_aktuarie` ges efteråt med
scripts/setup/grant_agent_role.py, efter granskning (A8-10). Minsta avvikelse rullar tillbaka allt. Idempotent:
är allt infört görs ingenting.

Körs med scripts/migrations/migrate_actuarial_checks.py. Inget ingrepp i Lakebase utan backup, torrkörning och
Karls separata OK.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import CheckConstraint, inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.schema import AddConstraint, CreateIndex, CreateTable

from models import ActuarialCheck, Case, ValuationClosing
from utils.migration_premium_flow import (
    PRIVILEGES,
    _agent_roles,
    _column_signature,
    _model_columns,
    _row_counts,
    default_privilege_problems,
)

MODELS = (ActuarialCheck, ValuationClosing)
TABLES = tuple(m.__tablename__ for m in MODELS)
#: (tabell, modell, villkor, värde som ska finnas i definitionen efter migrationen)
CHECKS = (
    ("cases", Case, "ck_cases_type", "'capital_buffer'"),
    ("cases", Case, "ck_cases_subject", "'capital_buffer'"),
)
#: Journalen, planerna, anspråken med bolagskontot, värderingskörningarna och steg 7:s ärendetyper
REQUIRED_TABLES = ("insured_persons", "payout_parts", "payout_part_states", "cases", "ledger_batches",
                   "ledger_guarantee_parts", "ledger_capital_entries", "payout_plans", "payout_amounts",
                   "pension_claims", "valuation_bases", "valuation_runs", "death_reports")
#: Villkoren som de ser ut i Lakebase efter steg 7 – för prov
CHECKS_BEFORE = {
    "ck_cases_type": "case_type IN ('salary_report', 'salary_file_deviation', 'payment_overdue', "
                     "'payment_unmatched', 'payout_reconstruction', 'payout_request', 'payout_review', "
                     "'company_capital', 'payout_hindrance', 'tax_status', 'death_report', 'death_recovery', "
                     "'inheritance_pool')",
    "ck_cases_subject": "insured_person_id IS NOT NULL OR employer_id IS NOT NULL OR "
                        "case_type IN ('payment_unmatched', 'company_capital', 'inheritance_pool')",
}


@dataclass
class MigrationResult:
    already_applied: bool
    applied: bool
    statements: list[str] = field(default_factory=list)
    row_counts: dict[str, int] = field(default_factory=dict)
    state: dict[str, bool] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


def _check(model, name: str) -> CheckConstraint:
    return next(c for c in model.__table__.constraints if isinstance(c, CheckConstraint) and c.name == name)


def _add(model, name: str, dialect) -> str:
    return str(AddConstraint(_check(model, name), isolate_from_table=False).compile(dialect=dialect)).strip()


def compile_ddl(dialect) -> list[str]:
    """Tabellen med index och de vidgade villkoren, lagda om ur modellerna."""
    statements = []
    for model in MODELS:
        table = model.__table__
        statements.append(str(CreateTable(table).compile(dialect=dialect)).strip())
        statements += [str(CreateIndex(i).compile(dialect=dialect)).strip()
                       for i in sorted(table.indexes, key=lambda i: i.name)]
    for table, model, name, _ in CHECKS:
        statements += [f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}", _add(model, name, dialect)]
    return statements


def _definition(conn: Connection, table: str, name: str) -> str | None:
    return conn.execute(text(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = CAST(:t AS regclass) AND contype = 'c' AND conname = :n"), {"t": table, "n": name}
    ).scalar_one_or_none()


def applied_state(conn: Connection) -> dict[str, bool]:
    """Vilka av migrationens delar som finns i databasen."""
    names = set(inspect(conn).get_table_names())
    return {**{table: table in names for table in TABLES},
            **{name: value in (_definition(conn, table, name) or "") for table, _, name, value in CHECKS}}


def granted_to_agents(conn: Connection, roles: list[str]) -> list[str]:
    """Rättigheter som en agentroll har på tabellerna (ges först efter migrationen, A8-10)."""
    return [f"{role} på {table}" for role in roles for table in TABLES
            if conn.execute(text("SELECT has_table_privilege(:r, CAST(:t AS regclass), :p)"),
                            {"r": role, "t": table, "p": PRIVILEGES}).scalar_one()]


def _signature_problems(conn: Connection) -> list[str]:
    return [f"{model.__tablename__} har inte modellens kolumner" for model in MODELS
            if _column_signature(conn, model.__tablename__) != _model_columns(model.__table__, conn.dialect)]


def migrate_actuarial_checks(engine: Engine, dry_run: bool = True) -> MigrationResult:
    """Inför aktuariens kontroller (eller visar SQL:en med dry_run, standard). Idempotent."""
    if engine.dialect.name != "postgresql":
        raise RuntimeError(f"Migrationen är skriven för Postgres (Lakebase), inte {engine.dialect.name}")
    with engine.begin() as conn:
        if dry_run:
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")  # torrkörningen kan inte skriva
        names = set(inspect(conn).get_table_names())
        missing = [t for t in REQUIRED_TABLES if t not in names]
        if missing:
            raise RuntimeError(f"Tabellerna {', '.join(missing)} saknas – paket B steg 1–7 inte införda "
                               "(migrate_payout_parts.py … migrate_death_reports.py)?")
        if "'inheritance_pool'" not in (_definition(conn, "cases", "ck_cases_type") or ""):
            raise RuntimeError("Steg 7:s ärendetyper saknas i ck_cases_type – migrate_death_reports.py först")
        state = applied_state(conn)
        if all(state.values()):
            if problems := _signature_problems(conn):
                raise RuntimeError("Aktuariens kontroller är införda men " + "; ".join(problems))
            return MigrationResult(already_applied=True, applied=False, state=state)
        if any(state[t] for t in TABLES):
            raise RuntimeError(f"Migrationen är delvis införd ({', '.join(t for t in TABLES if state[t])} finns) – stäm av innan "
                               "något mer körs")
        before = _row_counts(conn, names)
        roles = _agent_roles(conn)
        problems = default_privilege_problems(conn, roles)
        statements = compile_ddl(engine.dialect)
        result = MigrationResult(already_applied=False, applied=False, statements=statements, row_counts=before,
                                 state=state, problems=problems)
        if dry_run:
            return result
        if problems:
            raise RuntimeError("Hinder före migrationen: " + "; ".join(problems))
        for statement in statements:
            conn.exec_driver_sql(statement)
        after_state = applied_state(conn)
        if not all(after_state.values()):
            raise RuntimeError(f"Migrationen fick inte alla delar ({after_state}) – allt rullas tillbaka")
        if problems := _signature_problems(conn):
            raise RuntimeError("; ".join(problems) + " – allt rullas tillbaka")
        if granted := granted_to_agents(conn, roles):
            raise RuntimeError(f"Agentroller har rättigheter ({', '.join(granted)}) – allt rullas tillbaka")
        after = _row_counts(conn, names)
        if after != before:
            raise RuntimeError(f"Radantalen ändrades ({before} → {after}) – allt rullas tillbaka")
    result.applied = True
    result.state = after_state
    result.row_counts = after
    return result
