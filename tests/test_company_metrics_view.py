"""Skyddad bolagsläsning med ett disponibelt lokalt Postgres-kluster."""

import os
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from services import Actor, OperationContext, ServiceLayer
from services.company_metrics_view import company_view_service
from services.db import session_factory_for
from services.errors import AccessDeniedError, InvalidInputError, ServiceConfigError
from services.operations import common
from utils.company_roles import metrics_view_sql


def test_ovriga_lasningar_nekas_utan_anslutning():
    def forbidden():
        raise AssertionError("Reservanslutning")

    service = company_view_service(forbidden, ServiceLayer())
    with pytest.raises(AccessDeniedError):
        service.execute("get_portfolio_snapshot", OperationContext(actor=Actor.human("karl")), {})


def test_postgres_vyn_motsvarar_befintlig_berakning():
    address = os.environ.get("COMPANY_VIEW_LOCAL_POSTGRES_URL")
    directory = os.environ.get("COMPANY_VIEW_LOCAL_POSTGRES_DIR")
    if not address or not directory:
        pytest.skip("Eget disponibelt Postgres-kluster saknas")
    url = make_url(address)
    expected = Path(directory).resolve()
    root = (Path(__file__).resolve().parents[1] / "tmp").resolve()
    if (url.get_backend_name() != "postgresql" or url.host not in ("127.0.0.1", "::1")
            or url.database != "svc_test" or expected.name != "data" or expected.parent.parent != root
            or not expected.parent.name.startswith("company-view-isolated-")):
        pytest.fail("En uttrycklig lokal disponibel databas krävs")
    admin = create_engine(url)
    scoped = create_engine(url, connect_args={"options": "-csearch_path=company_view_test"})
    reader = create_engine(url.set(username="company_view_reader"),
                           connect_args={"options": "-csearch_path=company_view_test"})
    created = False

    def verify(conn):
        db, data = conn.execute(text("SELECT current_database(), current_setting('data_directory')")).one()
        if db != "svc_test" or Path(data).resolve() != expected:
            pytest.fail("Klusteridentiteten stämmer inte")

    try:
        with admin.begin() as conn:
            verify(conn)
            if conn.scalar(text("SELECT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname='company_view_test')")) or conn.scalar(
                    text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='company_view_reader')")):
                pytest.fail("Testets schema eller roll finns redan")
            for sql in (
                "CREATE ROLE company_view_reader LOGIN",
                "CREATE SCHEMA company_view_test",
                "SET LOCAL search_path TO company_view_test",
                "CREATE TABLE insured_persons (id integer primary key)",
                "CREATE TABLE policies (id integer primary key, insured_person_id integer)",
                "CREATE TABLE policy_benefits (id integer primary key, policy_id integer)",
                "CREATE TABLE premium_transactions (id integer primary key, benefit_id integer, "
                "amount_sek numeric, status text, transaction_type text, paid_date date)",
                metrics_view_sql("company_view_test"),
                "GRANT USAGE ON SCHEMA company_view_test TO company_view_reader",
                "GRANT SELECT ON company_metrics_aggregate TO company_view_reader",
            ):
                conn.exec_driver_sql(sql)
        created = True
        baseline = ServiceLayer(session_factory=session_factory_for(scoped))
        protected = company_view_service(session_factory_for(reader), baseline)
        ctx = OperationContext(actor=Actor.human("karl"))
        today = common.today()
        month = today.replace(day=1)
        for count in (0, 1, 9, 10):
            with scoped.begin() as conn:
                for table in ("premium_transactions", "policy_benefits", "policies", "insured_persons"):
                    conn.exec_driver_sql(f"DELETE FROM {table}")
                for i in range(1, count + 1):
                    for table, values in (("insured_persons", f"{i}"), ("policies", f"{i},{i}"),
                                          ("policy_benefits", f"{i},{i}")):
                        conn.exec_driver_sql(f"INSERT INTO {table} VALUES ({values})")
                    conn.execute(text("INSERT INTO premium_transactions VALUES (:i,:i,100,'paid','premium',:day)"),
                                 {"i": i, "day": today})
            for period in (month, (month - timedelta(days=1)).replace(day=1)):
                data = {"month": period}
                actual = protected.execute("get_company_metrics", ctx, data).output
                reference = baseline.execute("get_company_metrics", ctx, data).output
                assert actual.model_dump(exclude={"read_at"}) == reference.model_dump(exclude={"read_at"})
        with scoped.begin() as conn:
            conn.exec_driver_sql("UPDATE premium_transactions SET paid_date=NULL WHERE id=1")
        assert protected.execute("get_company_metrics", ctx, {"month": month}).output.paid_state == "failed"
        with scoped.begin() as conn:
            conn.execute(text("UPDATE premium_transactions SET paid_date=:day WHERE id=1"),
                         {"day": today + timedelta(days=1)})
        assert protected.execute("get_company_metrics", ctx, {"month": month}).output.paid_state == "failed"
        with pytest.raises(DBAPIError), reader.begin() as conn:
            conn.exec_driver_sql("SELECT * FROM insured_persons")
        with pytest.raises(DBAPIError), reader.begin() as conn:
            conn.exec_driver_sql("DELETE FROM company_metrics_aggregate")
        with pytest.raises(InvalidInputError):
            protected.execute("get_company_metrics", ctx, {"month": date(month.year + 1, 1, 1)})
        with pytest.raises(ServiceConfigError), common.business_day(today + timedelta(days=1)):
            protected.execute("get_company_metrics", ctx, {"month": month})
    finally:
        reader.dispose()
        scoped.dispose()
        if created:
            with admin.begin() as conn:
                verify(conn)
                conn.exec_driver_sql("DROP SCHEMA company_view_test CASCADE")
                conn.exec_driver_sql("DROP ROLE company_view_reader")
        admin.dispose()
