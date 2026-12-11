"""Migrationen för standardflödets ärendetyp `flow_exception` och varvet mot Postgres (B-064 SF7–SF8).

Mot en isolerad Postgres (svc_test, eget schema per test) som Lakebase ser ut efter A8:s migration, alltså med
ärendevillkoren utan `flow_exception`. Torrkörningen ska gå före migrationen och inte kunna skriva; ett skarpt
varv ska vägras tills migrationen är gjord. Migrationen ska ge samma villkor som create_all utan att röra rader.
Låset ska stoppa ett andra varv.
"""

from __future__ import annotations

import json
from datetime import date

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.dialects import postgresql

from models import Base, Case, SalaryFile
from services import standard_flow as sf
from services.operations.common import business_day
from services.operations.salary_files import file_checksum
from tests.conftest import seed_insurance
from tests.test_migration_payout_parts import _signature
from tests.test_services_postgres import TEST_URL, isolated_schema
from utils.migration_flow_exception import (
    CHECKS,
    CHECKS_BEFORE,
    compile_ddl,
    migrate_flow_exception,
)

NOT_IN_LAKEBASE = {"portfolios", "portfolio_holdings", "trades"}
needs_postgres = pytest.mark.skipif(not TEST_URL, reason="SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")


def _as_after_a8(engine) -> None:
    with engine.begin() as conn:
        for name, definition in CHECKS_BEFORE.items():
            conn.exec_driver_sql(f"ALTER TABLE cases DROP CONSTRAINT {name}")
            conn.exec_driver_sql(f"ALTER TABLE cases ADD CONSTRAINT {name} CHECK ({definition})")


def _lakebase_like(schema) -> None:
    Base.metadata.create_all(schema.engine, tables=[t for t in Base.metadata.sorted_tables
                                                    if t.name not in NOT_IN_LAKEBASE])
    seed_insurance(schema.session_factory)
    _as_after_a8(schema.engine)


def test_migrationen_kraver_postgres():
    with pytest.raises(RuntimeError, match="Postgres"):
        migrate_flow_exception(create_engine("sqlite://"))


def test_ddl_ror_bara_arendevillkoren():
    statements = compile_ddl(postgresql.dialect())
    assert len(statements) == 2 * len(CHECKS) and all("cases" in s for s in statements)
    assert not any(s.lstrip().upper().startswith(("GRANT", "CREATE", "DROP TABLE", "DELETE", "UPDATE", "INSERT"))
                   for s in statements)
    assert "\n".join(statements).count("'flow_exception'") == 2


def test_villkoren_fore_ar_a8_utan_flodet():
    for name, definition in CHECKS_BEFORE.items():
        assert "flow_exception" not in definition and "capital_buffer" in definition, name


@needs_postgres
def test_migrationen_blir_identisk_med_create_all_och_ar_idempotent():
    with isolated_schema() as lakebase_like, isolated_schema() as fresh:
        Base.metadata.create_all(fresh.engine)
        _lakebase_like(lakebase_like)
        assert not sf.exceptions_present(lakebase_like.engine)
        dry = migrate_flow_exception(lakebase_like.engine)
        assert not dry.applied and not any(dry.state.values())
        assert not sf.exceptions_present(lakebase_like.engine)  # torrkörningen skrev ingenting
        done = migrate_flow_exception(lakebase_like.engine, dry_run=False)
        assert done.applied and done.row_counts == dry.row_counts and all(done.state.values())
        assert migrate_flow_exception(lakebase_like.engine, dry_run=False).already_applied
        assert _signature(lakebase_like.engine, lakebase_like.name, "cases") == \
            _signature(fresh.engine, fresh.name, "cases")


@needs_postgres
def test_saknad_a8_stoppar():
    with isolated_schema() as schema:
        Base.metadata.create_all(schema.engine, tables=[t for t in Base.metadata.sorted_tables
                                                        if t.name not in NOT_IN_LAKEBASE])
        with schema.engine.begin() as conn:
            conn.exec_driver_sql("ALTER TABLE cases DROP CONSTRAINT ck_cases_type")
            conn.exec_driver_sql("ALTER TABLE cases ADD CONSTRAINT ck_cases_type CHECK "
                                 "(case_type IN ('salary_report', 'salary_file_deviation'))")
        with pytest.raises(RuntimeError, match="capital_buffer"):
            migrate_flow_exception(schema.engine)


@needs_postgres
def test_varvet_mot_postgres_torrkorning_las_och_skarpt(tmp_path):
    with isolated_schema() as schema:
        _lakebase_like(schema)
        inbox = sf.Inbox(tmp_path / "inkorg")
        inbox.ensure()
        # Seedens arbetsgivare har ingen premiebetalande: en fil utan rader för oktober går till granskning
        period, received, ref = date(2026, 10, 1), date(2026, 11, 5), "LON-2026-10"
        rows = [{"personal_id_number": "199001011234", "period_month": "2026-10-01",
                 "pensionable_salary_sek": "80000", "kind": "new", "corrects_version": None}]
        payload = {"employer_org_number": "5560000001", "period_month": period.isoformat(), "file_reference": ref,
                   "received_date": received.isoformat(), "rows": rows,
                   "checksum": file_checksum("5560000001", period, ref, received, rows)}
        (inbox.directory("salary") / "lon.json").write_text(json.dumps(payload), encoding="utf-8")
        (inbox.directory("bank") / "skrap.json").write_text("{}", encoding="utf-8")
        flow = sf.StandardFlow(schema.engine, inbox, run_id="SF-pg")

        with business_day(date(2026, 11, 5)):
            plan = flow.run(dry_run=True)  # före migrationen: räknas men skrivs inte
            assert plan.salary_received == 1 and plan.cases["flow_exception/intake_error"] == 1
            with schema.session_factory() as s:
                assert s.scalars(select(SalaryFile)).all() == [] and s.scalars(select(Case)).all() == []
            with pytest.raises(RuntimeError, match="flow_exception"):
                flow.run()

            migrate_flow_exception(schema.engine, dry_run=False)
            with schema.engine.connect() as holder:  # ett annat varv håller låset
                holder.exec_driver_sql(f"SELECT pg_advisory_lock({sf.LOCK[0]}, {sf.LOCK[1]})")
                with pytest.raises(sf.FlowLocked):
                    flow.run()
                holder.exec_driver_sql(f"SELECT pg_advisory_unlock({sf.LOCK[0]}, {sf.LOCK[1]})")
                holder.commit()

            report = flow.run(backup=lambda: tmp_path / "backup")
        assert report.salary_received == 1 and report.backup == str(tmp_path / "backup")
        with schema.session_factory() as s:
            kinds = sorted((c.case_type, c.details["reason"]) for c in s.scalars(select(Case)))
        assert kinds == [("flow_exception", "intake_error"), ("salary_file_deviation", "file_review")]
