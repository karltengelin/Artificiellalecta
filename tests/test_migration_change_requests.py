"""Ändringsärendena i Postgres (projekt 11, B-065 AP9, D3).

Migrationen är torrkörning som standard, bara Postgres, samma schema som create_all och inga ändrade rader.
Tjänsten serialiserar sina transaktioner i Postgres som demomotorns BEGIN IMMEDIATE gör i SQLite, och
ärendena följer med i backup och återställning, så att förhandsmiljöns kopia får dem.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.dialects import postgresql

from models import Base
from services.change_requests import (
    DEVELOPER,
    ChangeQueueRun,
    ChangeRequestDraft,
    ChangeRequests,
    ReviewReferences,
)
from services.contract import Actor
from services.errors import ConflictError
from tests.test_services_postgres import TEST_URL, isolated_schema
from utils.agent_roles import AKTUARIE, FORSAKRING
from utils.backup import backup_database, restore_database
from utils.migration_change_requests import TABLES, compile_ddl, migrate_change_requests
from utils.preview_environment import sync_sequences
from web.database import has_change_tables

needs_postgres = pytest.mark.skipif(not TEST_URL, reason="SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")
OPERATOR = Actor.human("karl")
DRAFT = ChangeRequestDraft(kind="defect", title="Fel i fiktiv offert", need="Rabatten ska dras av.")
REVIEW = ReviewReferences(code_ref="commit abc123", test_ref="testprotokoll 2 av 2")


def scope(*allowed, run_id=None):
    return ChangeQueueRun(actor=DEVELOPER, run_id=run_id or uuid4(), requested_by=OPERATOR.id,
                          allowed_requests=frozenset(allowed))


def test_ddl_ar_modellernas_och_bara_postgres():
    statements = compile_ddl(postgresql.dialect())
    assert statements[0].startswith("CREATE TABLE change_requests")
    assert any(s.startswith("CREATE TABLE change_release_events") for s in statements)
    assert any("ix_change_request_events_request_action_id" in s for s in statements)
    assert any("JSONB" in s for s in statements)
    with pytest.raises(RuntimeError, match="Postgres"):
        migrate_change_requests(create_engine("sqlite://"))


def test_agentrollerna_far_inga_ratter_pa_arendena():
    for role in (FORSAKRING, AKTUARIE):
        assert not set(TABLES) & set(role.select)


@needs_postgres
def test_migrationen_mot_postgres_ar_idempotent_och_rubbar_inga_rader():
    with isolated_schema() as db:
        Base.metadata.create_all(db.engine, tables=[t for t in Base.metadata.sorted_tables if t.name not in TABLES])
        assert not has_change_tables(db.session_factory)
        dry = migrate_change_requests(db.engine)
        assert not dry.applied and dry.statements
        assert not set(TABLES) & set(inspect(db.engine).get_table_names())
        applied = migrate_change_requests(db.engine, dry_run=False)
        assert applied.applied and applied.row_counts == dry.row_counts
        assert has_change_tables(db.session_factory)
        assert migrate_change_requests(db.engine, dry_run=False).already_applied


@needs_postgres
def test_delvis_inford_migration_stoppar():
    with isolated_schema() as db:
        Base.metadata.create_all(db.engine, tables=[t for t in Base.metadata.sorted_tables
                                                    if t.name not in TABLES[1:]])
        with pytest.raises(RuntimeError, match="Bara change_requests finns"):
            migrate_change_requests(db.engine, dry_run=False)


@needs_postgres
def test_arendets_flode_och_omforsok_i_postgres():
    with isolated_schema() as db:
        Base.metadata.create_all(db.engine)
        store = ChangeRequests(db.session_factory)
        case_id = uuid4()
        created = store.create(OPERATOR, case_id, DRAFT)
        assert store.create(OPERATOR, case_id, DRAFT) == created  # samma underlag i JSONB
        with pytest.raises(ConflictError):
            store.create(OPERATOR, case_id, DRAFT.model_copy(update={"title": "Ett annat fel"}))
        run = scope(case_id)
        (queued,) = store.list_new(run)
        assert store.claim(run, queued.id).status == "in_progress"
        store.handoff(run, case_id, REVIEW)
        store.handoff(run, case_id, REVIEW)  # omförsök med samma underlag
        item = store.get(OPERATOR, case_id)
        assert (item.status, item.review, item.agent_run_id) == ("waiting_review", REVIEW, run.run_id)
        assert [event.action for event in item.history][:2] == ["status", "review"]


@needs_postgres
def test_samtidiga_ansprak_ger_en_korning_i_postgres(monkeypatch):
    """Utan transaktionslåset läser båda körningarna `new` och tar båda ärendet."""
    with isolated_schema() as db:
        Base.metadata.create_all(db.engine)
        store = ChangeRequests(db.session_factory)
        case_id = uuid4()
        store.create(OPERATOR, case_id, DRAFT)
        read_row = ChangeRequests._agent_row

        def slow_row(self, session, run, request_id):
            row = read_row(self, session, run, request_id)
            time.sleep(0.5)  # båda hinner läsa om inget lås håller tillbaka den andra
            return row

        monkeypatch.setattr(ChangeRequests, "_agent_row", slow_row)

        def claim():
            try:
                return store.claim(scope(case_id), case_id).status
            except ConflictError:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = sorted(executor.map(lambda _: claim(), range(2)))
        assert outcomes == ["conflict", "in_progress"]
        monkeypatch.undo()
        claims = [e for e in store.get(OPERATOR, case_id).history if e.action == "agent_claim"]
        assert len(claims) == 1


@needs_postgres
def test_arendena_foljer_med_i_backup_och_aterstallning(tmp_path):
    """Förhandsmiljöns kopia återställs från Lakebase-backupen; ärendena ska med och få typerna tillbaka.

    Återställningen flyttar inte löpnumrens sekvenser. Förhandsmiljöns återställning ställer dem efteråt
    (`sync_sequences`); utan det krockar den första nya händelsen med en återställd rad.
    """
    with isolated_schema() as source, isolated_schema() as copy:
        Base.metadata.create_all(source.engine)
        store = ChangeRequests(source.session_factory)
        case_id = uuid4()
        store.create(OPERATOR, case_id, DRAFT)
        assert store.move(OPERATOR, case_id, "new", "in_progress")
        backup = backup_database(source.engine, tmp_path)
        restored = restore_database(copy.engine, backup)
        assert restored["change_requests"] == 1 and restored["change_request_events"] >= 2
        with copy.engine.begin() as conn:
            synced = sync_sequences(conn, copy.name)
        assert synced["change_request_events_id_seq"] == restored["change_request_events"] + 1
        copied = ChangeRequests(copy.session_factory).get(OPERATOR, case_id)
        original = store.get(OPERATOR, case_id)
        assert copied == original and copied.draft == DRAFT
        # Nya händelser i kopian får nästa id, inte en krock med de återställda
        assert ChangeRequests(copy.session_factory).move(OPERATOR, case_id, "in_progress", "new")


@needs_postgres
def test_aterstallning_fran_aldre_backup_skapar_tomma_arendetabeller(tmp_path):
    """En backup från före migrationen ger tomma tabeller i kopian, så utvecklingsytan fungerar där."""
    with isolated_schema() as source, isolated_schema() as copy:
        Base.metadata.create_all(source.engine, tables=[t for t in Base.metadata.sorted_tables
                                                        if t.name not in TABLES])
        backup = backup_database(source.engine, tmp_path)
        restore_database(copy.engine, backup)
        assert has_change_tables(copy.session_factory)
        assert ChangeRequests(copy.session_factory).list(OPERATOR) == []
