"""Migrationen för teamens samtal (projekt 12 steg 5, B-063 H7).

Torrkörning som standard, bara Postgres, samma schema som create_all och inga ändrade rader. Agentrollerna
får inga rättigheter på tabellerna: samtalen skrivs av webbens betrodda kod.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.dialects import postgresql

from models import Base
from tests.test_services_postgres import TEST_URL, isolated_schema
from utils.agent_roles import AKTUARIE, FORSAKRING
from utils.migration_team_conversations import TABLES, compile_ddl, migrate_team_conversations


def test_ddl_ar_modellernas_och_bara_postgres():
    statements = compile_ddl(postgresql.dialect())
    assert statements[0].startswith("CREATE TABLE team_conversations")
    assert any(s.startswith("CREATE TABLE team_turns") for s in statements)
    assert any("uq_team_turn_active" in s and "WHERE status IN ('queued','running')" in s for s in statements)
    with pytest.raises(RuntimeError, match="Postgres"):
        migrate_team_conversations(create_engine("sqlite://"))


def test_agentrollerna_far_inga_ratter_pa_samtalen():
    for role in (FORSAKRING, AKTUARIE):
        assert not set(TABLES) & set(role.select)
    # B-063 H5: försäkringsteamet läser fakturor och betalningar för arbetslistorna
    assert {"invoices", "bank_events", "payment_allocations"} <= set(FORSAKRING.select)


@pytest.mark.skipif(not TEST_URL, reason="SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")
def test_migrationen_mot_postgres_ar_idempotent_och_rubbar_inga_rader():
    with isolated_schema() as db:
        Base.metadata.create_all(db.engine, tables=[t for t in Base.metadata.sorted_tables if t.name not in TABLES])
        dry = migrate_team_conversations(db.engine)
        assert not dry.applied and dry.statements
        assert not set(TABLES) & set(inspect(db.engine).get_table_names())
        applied = migrate_team_conversations(db.engine, dry_run=False)
        assert applied.applied and applied.row_counts == dry.row_counts
        assert migrate_team_conversations(db.engine, dry_run=False).already_applied
