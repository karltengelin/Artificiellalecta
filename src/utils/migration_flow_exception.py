"""Kontrollerad migration för standardflödets ärendetyp `flow_exception` (B-064 SF8).

Vidgar i **en** transaktion `ck_cases_type` med `flow_exception` och lägger typen bland ärendena utan person och
arbetsgivare i `ck_cases_subject` (databasschema §9g). Villkoren läggs om ur modellen och vidgas bara; inga tabeller
skapas och inga rader ändras. **Förutsätter A8:s migration** (`capital_buffer` i villkoren, införd 2026-12-06).

**Torrkörning är standard** och körs i en `READ ONLY`-transaktion. En skarp körning kontrollerar i samma
transaktion att villkoren har modellens värden och att radantalen är oförändrade. Minsta avvikelse rullar tillbaka
allt. Idempotent: är typen införd görs ingenting.

Körs med scripts/migrations/migrate_flow_exception.py. Inget ingrepp i Lakebase utan backup, torrkörning och
Karls separata OK.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import CheckConstraint, inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.schema import AddConstraint

from models import Case
from utils.migration_premium_flow import _row_counts

#: (villkor, värde som ska finnas i definitionen efter migrationen)
CHECKS = (("ck_cases_type", "'flow_exception'"), ("ck_cases_subject", "'flow_exception'"))
#: Villkoren som de ser ut i Lakebase efter A8:s migration – för prov
CHECKS_BEFORE = {
    "ck_cases_type": "case_type IN ('salary_report', 'salary_file_deviation', 'payment_overdue', "
                     "'payment_unmatched', 'payout_reconstruction', 'payout_request', 'payout_review', "
                     "'company_capital', 'payout_hindrance', 'tax_status', 'death_report', 'death_recovery', "
                     "'inheritance_pool', 'capital_buffer')",
    "ck_cases_subject": "insured_person_id IS NOT NULL OR employer_id IS NOT NULL OR "
                        "case_type IN ('payment_unmatched', 'company_capital', 'inheritance_pool', 'capital_buffer')",
}


@dataclass
class MigrationResult:
    already_applied: bool
    applied: bool
    statements: list[str] = field(default_factory=list)
    row_counts: dict[str, int] = field(default_factory=dict)
    state: dict[str, bool] = field(default_factory=dict)


def _check(name: str) -> CheckConstraint:
    return next(c for c in Case.__table__.constraints if isinstance(c, CheckConstraint) and c.name == name)


def compile_ddl(dialect) -> list[str]:
    """De två villkoren, lagda om ur modellen."""
    statements = []
    for name, _ in CHECKS:
        statements += [f"ALTER TABLE cases DROP CONSTRAINT IF EXISTS {name}",
                       str(AddConstraint(_check(name), isolate_from_table=False).compile(dialect=dialect)).strip()]
    return statements


def _definition(conn: Connection, name: str) -> str | None:
    return conn.execute(text(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = CAST('cases' AS regclass) AND contype = 'c' AND conname = :n"), {"n": name}
    ).scalar_one_or_none()


def applied_state(conn: Connection) -> dict[str, bool]:
    return {name: value in (_definition(conn, name) or "") for name, value in CHECKS}


def migrate_flow_exception(engine: Engine, dry_run: bool = True) -> MigrationResult:
    """Inför ärendetypen (eller visar SQL:en med dry_run, standard). Idempotent."""
    if engine.dialect.name != "postgresql":
        raise RuntimeError(f"Migrationen är skriven för Postgres (Lakebase), inte {engine.dialect.name}")
    with engine.begin() as conn:
        if dry_run:
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")  # torrkörningen kan inte skriva
        names = set(inspect(conn).get_table_names())
        if "cases" not in names:
            raise RuntimeError("Tabellen cases saknas – ärendena (Fas 5) är inte införda")
        if "'capital_buffer'" not in (_definition(conn, "ck_cases_type") or ""):
            raise RuntimeError("A8:s ärendetyp capital_buffer saknas i ck_cases_type – migrate_actuarial_checks.py först")
        state = applied_state(conn)
        if all(state.values()):
            return MigrationResult(already_applied=True, applied=False, state=state)
        before = _row_counts(conn, names)
        statements = compile_ddl(engine.dialect)
        result = MigrationResult(already_applied=False, applied=False, statements=statements, row_counts=before,
                                 state=state)
        if dry_run:
            return result
        for statement in statements:
            conn.exec_driver_sql(statement)
        after_state = applied_state(conn)
        if not all(after_state.values()):
            raise RuntimeError(f"Migrationen fick inte alla delar ({after_state}) – allt rullas tillbaka")
        after = _row_counts(conn, names)
        if after != before:
            raise RuntimeError(f"Radantalen ändrades ({before} → {after}) – allt rullas tillbaka")
    result.applied = True
    result.state = after_state
    result.row_counts = after
    return result
