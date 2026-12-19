"""Backup och återställning: allt som skrivs ut ska kunna läsas in igen oförändrat."""

import json
import os

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.pool import StaticPool

from models import Base, PolicyState, PremiumTransaction
from utils.backup import backup_database, restore_database

pytestmark = pytest.mark.filterwarnings("ignore:Dialect sqlite:sqlalchemy.exc.SAWarning")


def empty_engine():
    return create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})


def counts(engine):
    with engine.connect() as conn:
        return {t.name: conn.execute(select(func.count()).select_from(t)).scalar() for t in Base.metadata.sorted_tables}


def test_backup_och_aterstallning_ger_samma_data(insurance_db, tmp_path):
    folder = backup_database(insurance_db.engine, tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["row_counts"] == counts(insurance_db.engine)

    target = empty_engine()
    restored = restore_database(target, folder)
    assert restored == {k: v for k, v in manifest["row_counts"].items()}
    assert counts(target) == counts(insurance_db.engine)

    with target.connect() as conn:
        amounts = sorted(conn.execute(select(PremiumTransaction.amount_sek)).scalars())
        states = conn.execute(select(PolicyState.state).order_by(PolicyState.valid_from)).scalars().all()
    with insurance_db.engine.connect() as conn:
        assert amounts == sorted(conn.execute(select(PremiumTransaction.amount_sek)).scalars())
    assert states == ["premium_paying", "paid_up"]


def test_aterstallning_vagrar_skriva_over_data(insurance_db, tmp_path):
    folder = backup_database(insurance_db.engine, tmp_path)
    with pytest.raises(RuntimeError, match="inte tomma"):
        restore_database(insurance_db.engine, folder)


def test_backup_laser_databasens_faktiska_schema(tmp_path):
    # T.ex. Lakebase före en migration: en modelltabell saknas och en annan saknar en ny kolumn
    engine = empty_engine()
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE base_amounts (year INTEGER PRIMARY KEY, income_base_amount_sek NUMERIC)")
        conn.exec_driver_sql("INSERT INTO base_amounts VALUES (2026, 83400)")
    folder = backup_database(engine, tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["tables"] == ["base_amounts"]
    assert manifest["row_counts"] == {"base_amounts": 1}


def test_aterstallning_lagger_in_rattelser_efter_det_de_pekar_pa(insurance_db, tmp_path):
    from datetime import date
    from decimal import Decimal

    from sqlalchemy import event

    from models import SalaryReport

    with insurance_db.session_factory() as s:
        original = s.scalars(select(PremiumTransaction).where(PremiumTransaction.transaction_type == "premium")).first()
        s.add(PremiumTransaction(benefit_id=original.benefit_id, period_month=original.period_month,
                                 transaction_type="adjustment", amount_sek=Decimal(10),
                                 corrects_transaction_id=original.id))
        first = SalaryReport(insured_person_id=insurance_db.ids.person, employer_id=insurance_db.ids.employer,
                             period_month=date(2025, 6, 1), version=1, pensionable_salary_sek=Decimal(1),
                             source="manual", received_date=date(2025, 7, 1))
        s.add(first)
        s.flush()
        s.add(SalaryReport(insured_person_id=insurance_db.ids.person, employer_id=insurance_db.ids.employer,
                           period_month=date(2025, 6, 1), version=2, supersedes_id=first.id,
                           pensionable_salary_sek=Decimal(2), source="manual", received_date=date(2025, 7, 2)))
    folder = backup_database(insurance_db.engine, tmp_path)
    for name in ("premium_transactions", "salary_reports"):  # värsta ordningen: pekarna först
        path = folder / f"{name}.jsonl"
        path.write_text("\n".join(reversed(path.read_text(encoding="utf-8").splitlines())) + "\n", encoding="utf-8")

    target = empty_engine()

    @event.listens_for(target, "connect")
    def _foreign_keys(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys = ON")

    restored = restore_database(target, folder)
    assert (restored["premium_transactions"], restored["salary_reports"]) == (6, 2)
    assert counts(target) == counts(insurance_db.engine)


# --- Kontroll, provåterställning, gallring och schemalagd körning ---

def fake_scheduled(root, when, *, scheduled=True):
    """En minimal backupmapp med manifest, tidsstämplad som en riktig körning."""
    import json as _json

    folder = root / when.strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    manifest = {"created_at": when.isoformat(), "tables": [], "row_counts": {}, "files": {},
                "meta": {"scheduled": True} if scheduled else {}}
    (folder / "manifest.json").write_text(_json.dumps(manifest), encoding="utf-8")
    return folder


def test_manifestet_har_kontrollsumma_per_fil_och_backupen_kontrolleras(insurance_db, tmp_path):
    from utils.backup import verify_backup

    folder = backup_database(insurance_db.engine, tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest["files"]) == {f"{name}.jsonl" for name in manifest["tables"]}
    check = verify_backup(folder)
    assert check.ok and check.checksummed and check.rows == sum(manifest["row_counts"].values())


def test_kontrollen_hittar_ändrad_avkortad_och_saknad_fil(insurance_db, tmp_path):
    from utils.backup import verify_backup

    folder = backup_database(insurance_db.engine, tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    names = [name for name, count in manifest["row_counts"].items() if count]
    changed, cut, missing = names[:3]

    path = folder / f"{changed}.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace("0", "1", 1), encoding="utf-8")
    path = folder / f"{cut}.jsonl"
    path.write_text(path.read_text(encoding="utf-8")[:-15], encoding="utf-8")
    (folder / f"{missing}.jsonl").unlink()

    check = verify_backup(folder)
    assert not check.ok
    text = " ".join(check.problems)
    assert f"{missing}: filen saknas" in text
    assert f"{cut}: filen avviker" in text


def test_kontrollen_klarar_äldre_backuper_utan_kontrollsummor(insurance_db, tmp_path):
    from utils.backup import verify_backup

    folder = backup_database(insurance_db.engine, tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    del manifest["files"], manifest["meta"]
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    check = verify_backup(folder)
    assert check.ok and not check.checksummed


def test_kontrollen_underkänner_mapp_utan_manifest(tmp_path):
    from utils.backup import verify_backup

    (tmp_path / "20261206T000000Z").mkdir()
    assert not verify_backup(tmp_path / "20261206T000000Z").ok


def test_provåterställning_ger_samma_radantal_och_rör_ingen_databas(insurance_db, tmp_path):
    from utils.backup import restore_drill

    folder = backup_database(insurance_db.engine, tmp_path)
    drill = restore_drill(folder)
    assert drill.ok and not drill.mismatches
    assert drill.restored == json.loads((folder / "manifest.json").read_text(encoding="utf-8"))["row_counts"]


def test_provåterställning_rapporterar_tabeller_som_saknas_i_modellerna(tmp_path):
    from utils.backup import restore_drill

    engine = empty_engine()
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE bara_i_databasen (id INTEGER PRIMARY KEY)")
        conn.exec_driver_sql("INSERT INTO bara_i_databasen VALUES (1)")
    drill = restore_drill(backup_database(engine, tmp_path))
    assert drill.skipped == ("bara_i_databasen",)


def test_gallringen_behåller_bara_den_senaste_schemalagda_backupen(tmp_path):
    from datetime import UTC, datetime

    from utils.backup import prune_scheduled_backups

    folders = [fake_scheduled(tmp_path, datetime(2026, month, 1, 7, 10, tzinfo=UTC)) for month in (10, 11, 12)]
    removed = prune_scheduled_backups(tmp_path)
    assert removed == [folders[1], folders[0]]  # nyast först; den senaste (december) finns kvar
    assert [p.name for p in tmp_path.iterdir()] == [folders[2].name]


def test_gallringen_kan_behålla_flera(tmp_path):
    from datetime import UTC, datetime

    from utils.backup import prune_scheduled_backups

    for month in (10, 11, 12):
        fake_scheduled(tmp_path, datetime(2026, month, 1, 7, 10, tzinfo=UTC))
    prune_scheduled_backups(tmp_path, keep=2)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["20261101T071000Z", "20261201T071000Z"]


def test_gallringen_rör_aldrig_manuella_backuper_eller_mappar_utan_manifest(tmp_path):
    from datetime import UTC, datetime

    from utils.backup import prune_scheduled_backups

    manual = fake_scheduled(tmp_path, datetime(2026, 1, 1, 8, 0, tzinfo=UTC), scheduled=False)
    halv = tmp_path / "20260102T080000Z"
    halv.mkdir()
    egen = tmp_path / "anteckningar"
    egen.mkdir()
    for day in (3, 4, 5):
        fake_scheduled(tmp_path, datetime(2026, 1, day, 8, 0, tzinfo=UTC))
    prune_scheduled_backups(tmp_path)
    assert manual.is_dir() and halv.is_dir() and egen.is_dir()
    assert (tmp_path / "20260105T080000Z").is_dir()
    assert not (tmp_path / "20260103T080000Z").exists() and not (tmp_path / "20260104T080000Z").exists()


def test_gallring_torrkörning_tar_inte_bort_något(tmp_path):
    from datetime import UTC, datetime

    from utils.backup import prune_scheduled_backups

    for day in (3, 4, 5):
        fake_scheduled(tmp_path, datetime(2026, 1, day, 8, 0, tzinfo=UTC))
    removed = prune_scheduled_backups(tmp_path, dry_run=True)
    assert len(removed) == 2 and len(list(tmp_path.iterdir())) == 3


def test_gallringen_kräver_att_minst_en_backup_behålls(tmp_path):
    from utils.backup import prune_scheduled_backups

    with pytest.raises(ValueError):
        prune_scheduled_backups(tmp_path, keep=0)


def test_schemalagd_körning_tar_kontrollerar_kopierar_och_märker_backupen(insurance_db, tmp_path):
    from utils.backup import run_scheduled_backup

    result = run_scheduled_backup(insurance_db.engine, tmp_path / "lokal", mirror=tmp_path / "kopia")
    assert result.ok and result.mirror is not None and result.mirror.name == result.folder.name
    manifest = json.loads((result.folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["meta"] == {"scheduled": True}
    assert result.mirror_check.ok and result.mirror_check.rows == result.check.rows


def test_schemalagd_körning_gallrar_inte_när_kontrollen_misslyckas(insurance_db, tmp_path, monkeypatch):
    from datetime import UTC, datetime

    from utils import backup
    from utils.backup import BackupCheck, run_scheduled_backup

    gammal = fake_scheduled(tmp_path, datetime(2026, 1, 1, 8, 0, tzinfo=UTC))
    monkeypatch.setattr(backup, "verify_backup",
                        lambda folder: BackupCheck(folder, False, ("trasig",), 0, 0, 0, True))
    result = run_scheduled_backup(insurance_db.engine, tmp_path)
    assert not result.ok and result.pruned == () and gammal.is_dir()


def test_avbruten_backup_lämnar_ingen_halv_mapp(insurance_db, tmp_path, monkeypatch):
    from utils import backup

    def boom(path):
        raise OSError("disken full")

    monkeypatch.setattr(backup, "_sha256", boom)
    with pytest.raises(OSError):
        backup_database(insurance_db.engine, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_sekvenserna_ställs_bara_i_postgres(insurance_db):
    from utils.backup import sync_sequences

    with insurance_db.engine.begin() as conn:
        assert sync_sequences(conn, Base.metadata.sorted_tables) == {}


@pytest.mark.skipif(not os.environ.get("SERVICES_TEST_POSTGRES_URL"),
                    reason="SERVICES_TEST_POSTGRES_URL saknas – ingen isolerad Postgres")
def test_insert_efter_återställning_får_nästa_lediga_id_i_postgres(tmp_path):
    """AP6: återställningen skriver id:n ur backupen och ställer sedan sekvensen efter dem."""
    from uuid import uuid4

    from models.change_request import (
        change_release_events,
        change_request_events,
        change_requests_table,
    )
    from tests.test_services_postgres import isolated_schema

    with isolated_schema() as source, isolated_schema() as target:
        Base.metadata.create_all(source.engine)
        case_id = str(uuid4())
        with source.engine.begin() as conn:
            conn.execute(change_requests_table.insert().values(
                id=case_id, requested_by="karl", status="new", created_at="2026-12-19T10:00:00+00:00",
                draft={"kind": "defect"}))
            for action in ("status", "github", "status"):
                conn.execute(change_request_events.insert().values(
                    request_id=case_id, actor_id="karl", occurred_at="2026-12-19T10:00:00+00:00", action=action))
        restored = restore_database(target.engine, backup_database(source.engine, tmp_path))
        assert restored["change_request_events"] == 3 and restored["change_release_events"] == 0
        with target.engine.begin() as conn:
            new_id = conn.execute(change_request_events.insert().values(
                request_id=case_id, actor_id="karl", occurred_at="2026-12-19T11:00:00+00:00", action="status",
            ).returning(change_request_events.c.id)).scalar_one()
            first_release = conn.execute(change_release_events.insert().values(
                request_id=case_id, actor_id="karl", occurred_at="2026-12-19T11:00:00+00:00", action="approved",
                payload={},
            ).returning(change_release_events.c.id)).scalar_one()
        assert (new_id, first_release) == (4, 1)
