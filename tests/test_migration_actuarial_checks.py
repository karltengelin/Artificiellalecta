"""Migrationen för aktuariens kontroller och kvartalsbokslut (A8 steg b–c, B-059, P6-A8-001 A8-6, A8-8 och A8-10).

Mot en isolerad Postgres (svc_test, eget schema per test) som Lakebase ser ut efter paket B steg 7: utan
`actuarial_checks` och `valuation_closings` och med ärendevillkoren utan `capital_buffer`. Kontrollens och
bokslutets operationer ska då blockeras, och bolagskontot visar stressgapet som förut. Migrationen ska ge exakt
samma schema som create_all utan att röra några rader eller ge agentrollerna rättigheter, och torrkörningen ska
inte kunna skriva.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.dialects import postgresql

from models import Base
from services import Actor, OperationContext, ProductRuleCatalog, ServiceLayer
from services import capital_buffer as buffer
from services import capital_ledger as cl
from services import valuation_bases as vb
from services.errors import BlockedError
from tests.conftest import seed_insurance
from tests.test_migration_payout_parts import _signature
from tests.test_services_postgres import TEST_URL, isolated_schema
from utils.migration_actuarial_checks import (
    CHECKS,
    CHECKS_BEFORE,
    TABLES,
    compile_ddl,
    migrate_actuarial_checks,
)

NOT_IN_LAKEBASE = {"portfolios", "portfolio_holdings", "trades"}
HUMAN = OperationContext(actor=Actor.human("karl"), reason="Migrationen (prov)")
needs_postgres = pytest.mark.skipif(not TEST_URL, reason="SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")


def _as_after_step7(engine) -> None:
    """Tar bort A8 steg b:s delar så att schemat ser ut som i Lakebase efter paket B steg 7."""
    with engine.begin() as conn:
        for table in reversed(TABLES):
            conn.exec_driver_sql(f"DROP TABLE {table}")
        tables = {name: table for table, _, name, _ in CHECKS}
        for name, definition in CHECKS_BEFORE.items():
            conn.exec_driver_sql(f"ALTER TABLE {tables[name]} DROP CONSTRAINT {name}")
            conn.exec_driver_sql(f"ALTER TABLE {tables[name]} ADD CONSTRAINT {name} CHECK ({definition})")


def _lakebase_like(schema) -> ServiceLayer:
    Base.metadata.create_all(schema.engine, tables=[t for t in Base.metadata.sorted_tables
                                                    if t.name not in NOT_IN_LAKEBASE])
    seed_insurance(schema.session_factory)
    with schema.session_factory() as s:
        vb.add_missing_defaults(s)
        s.commit()
    service = ServiceLayer(session_factory=schema.session_factory, rules=ProductRuleCatalog())
    review = service.execute("preview_ledger_opening", HUMAN, {}).output.payload
    assert review["passed"], review["problems"]
    service.execute("open_capital_ledger", HUMAN, {"reviewed_checksum": review["review_checksum"]})
    _as_after_step7(schema.engine)
    return service


def test_migrationen_kraver_postgres():
    with pytest.raises(RuntimeError, match="Postgres"):
        migrate_actuarial_checks(create_engine("sqlite://"))


def test_ddl_ror_bara_kontrollerna_och_arendena():
    statements = compile_ddl(postgresql.dialect())
    assert all(any(t in s for t in (*TABLES, "cases")) for s in statements)
    assert sum(s.startswith("CREATE TABLE") for s in statements) == 2
    assert not any(s.lstrip().upper().startswith(("GRANT", "DROP TABLE", "DELETE", "UPDATE", "INSERT"))
                   for s in statements)
    joined = "\n".join(statements)
    assert joined.count("'capital_buffer'") >= 3  # tabellens slag och båda ärendevillkoren
    assert "uq_actuarial_checks_one_reviewed" in joined and "'inheritance_pool'" in joined
    assert "uq_valuation_closings_one_approved" in joined and "REFERENCES valuation_runs" in joined


def test_villkoren_fore_ar_steg_7_utan_bufferten():
    for name, definition in CHECKS_BEFORE.items():
        assert "capital_buffer" not in definition and "inheritance_pool" in definition, name


@needs_postgres
def test_migrationen_infor_kontrollerna_och_blir_identisk_med_create_all():
    with isolated_schema() as lakebase_like, isolated_schema() as fresh:
        Base.metadata.create_all(fresh.engine)
        service = _lakebase_like(lakebase_like)
        with lakebase_like.session_factory() as s:
            assert not buffer.checks_present(s)
            assert buffer.stress_gap_text(s, cl.opening_batch(s).period_end) == buffer.NOT_REVIEWED
        for name in ("get_capital_buffer_check", "get_valuation_close"):
            with pytest.raises(BlockedError, match="migrate_actuarial_checks"):
                service.execute(name, HUMAN, {})

        dry = migrate_actuarial_checks(lakebase_like.engine)  # torrkörning är standard
        assert not dry.applied and not dry.already_applied and dry.problems == []
        assert not set(TABLES) & set(inspect(lakebase_like.engine).get_table_names())

        done = migrate_actuarial_checks(lakebase_like.engine, dry_run=False)
        assert done.applied and done.row_counts == dry.row_counts and all(done.state.values())
        assert migrate_actuarial_checks(lakebase_like.engine, dry_run=False).already_applied  # idempotent
        assert migrate_actuarial_checks(lakebase_like.engine).already_applied
        for table in (*TABLES, "cases"):
            assert _signature(lakebase_like.engine, lakebase_like.name, table) == \
                _signature(fresh.engine, fresh.name, table), table
        with lakebase_like.session_factory() as s:
            cl.verify_opening(s, cl.opening_batch(s))  # det ingående läget är orört
            assert buffer.checks_present(s)


@needs_postgres
def test_delvis_inford_migration_och_saknat_steg_7_stoppar():
    with isolated_schema() as schema:
        Base.metadata.create_all(schema.engine, tables=[t for t in Base.metadata.sorted_tables
                                                        if t.name not in NOT_IN_LAKEBASE])
        with schema.engine.begin() as conn:
            for name, definition in CHECKS_BEFORE.items():
                conn.exec_driver_sql(f"ALTER TABLE cases DROP CONSTRAINT {name}")
                conn.exec_driver_sql(f"ALTER TABLE cases ADD CONSTRAINT {name} CHECK ({definition})")
        with pytest.raises(RuntimeError, match="delvis"):
            migrate_actuarial_checks(schema.engine, dry_run=False)
    with isolated_schema() as schema:
        Base.metadata.create_all(schema.engine, tables=[
            t for t in Base.metadata.sorted_tables
            if t.name not in {*NOT_IN_LAKEBASE, *TABLES, "death_reports", "death_settlements",
                              "pension_claim_reversals", "estate_authorities"}])
        with pytest.raises(RuntimeError, match="steg 1–7"):
            migrate_actuarial_checks(schema.engine)
