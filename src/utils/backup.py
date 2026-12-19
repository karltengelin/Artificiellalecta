"""Backup och återställning av hela databasen till/från filer.

En backup är en mapp med en JSONL-fil per tabell plus `manifest.json`
(tidpunkt, tabeller, antal rader). Den är oberoende av databasleverantör –
samma backup kan läsas in i Lakebase eller i en testdatabas.

Backupen läser tabellerna som de faktiskt ser ut i databasen, inte som
modellerna beskriver dem – så att den fungerar även när koden ligger före
databasen, t.ex. inför en migration.

Återställning görs bara till tomma tabeller, så att inget skrivs över. Rader
som pekar på en annan rad i samma tabell (rättelser, nya versioner) läses in
efter den rad de pekar på. I Postgres ställs löpnumrens sekvenser efter de
återställda raderna, så att nästa insert får nästa lediga id.
Manifestet har en kontrollsumma (SHA-256) per fil, så att en trasig eller avkortad backup upptäcks
innan någon behöver den. `run_scheduled_backup` tar en backup, kontrollerar den, kopierar den till en
valfri andra plats och gallrar bara de backuper som schemat själv har tagit (manuella rörs aldrig).

Skripten: scripts/maintenance/backup_database.py, restore_database.py, scheduled_backup.py och
verify_backup.py.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import Table, func, insert, inspect, select
from sqlalchemy import column as sa_column
from sqlalchemy import table as sa_table
from sqlalchemy.engine import Engine
from sqlalchemy.sql.sqltypes import JSON

from models import Base

MANIFEST = "manifest.json"
STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
_STAMP = re.compile(r"^\d{8}T\d{6}Z$")


def _to_json(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (Decimal, uuid.UUID)):
        return str(value)
    return value


def _live_queries(conn) -> list[tuple[str, Any]]:
    """En SELECT per tabell i databasen, i modellernas beroendeordning.

    Kolumner som finns i modellen läses med modellens typ (UUID, JSON, Decimal);
    kolumner och tabeller som bara finns i databasen läses otypat.
    """
    inspector = inspect(conn)
    live = set(inspector.get_table_names())
    models = {t.name: t for t in Base.metadata.sorted_tables}
    names = [n for n in models if n in live] + sorted(live - set(models))
    queries = []
    for name in names:
        model = models.get(name)
        source = model if model is not None else sa_table(name)
        columns = [
            model.c[c["name"]] if model is not None and c["name"] in model.c else sa_column(c["name"])
            for c in inspector.get_columns(name)
        ]
        queries.append((name, select(*columns).select_from(source)))
    return queries


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup_database(engine: Engine, target_root: Path, *, meta: dict[str, Any] | None = None) -> Path:
    """Skriver alla tabeller till en ny tidsstämplad mapp under target_root.

    `meta` hamnar i manifestet (t.ex. `{"scheduled": True}`). En avbruten backup städas bort, så att
    ingen halv mapp blir kvar. Manifestet skrivs sist och är beviset på att backupen blev färdig.
    """
    stamp = datetime.now(UTC).strftime(STAMP_FORMAT)
    target = target_root / stamp
    target.mkdir(parents=True, exist_ok=False)
    counts: dict[str, int] = {}
    try:
        with engine.connect() as conn:
            if engine.dialect.name == "postgresql":
                # En enda ögonblicksbild över alla tabeller, så att samtidiga skrivningar inte ger en
                # backup där en tabell är nyare än en annan.
                conn.execution_options(isolation_level="REPEATABLE READ")
            for name, query in _live_queries(conn):
                rows = 0
                with (target / f"{name}.jsonl").open("w", encoding="utf-8") as f:
                    for row in conn.execute(query).mappings():
                        f.write(json.dumps({k: _to_json(v) for k, v in row.items()}, ensure_ascii=False) + "\n")
                        rows += 1
                counts[name] = rows
        files = {
            f"{name}.jsonl": {"sha256": _sha256(target / f"{name}.jsonl"), "bytes": (target / f"{name}.jsonl").stat().st_size}
            for name in counts
        }
        manifest = {
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "tables": list(counts),
            "row_counts": counts,
            "files": files,
            "meta": dict(meta or {}),
        }
        (target / MANIFEST).write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return target


@dataclass(frozen=True)
class BackupCheck:
    folder: Path
    ok: bool
    problems: tuple[str, ...]
    tables: int
    rows: int
    bytes: int
    checksummed: bool  # False för äldre backuper som saknar kontrollsummor i manifestet


def verify_backup(folder: Path) -> BackupCheck:
    """Läser hela backupen: filerna finns, kontrollsummorna stämmer och raderna är giltig JSON.

    Antalet rader per tabell jämförs med manifestet. Rör ingen databas.
    """
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        tables = list(manifest["tables"])
        expected_counts = dict(manifest["row_counts"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return BackupCheck(folder, False, (f"manifest.json går inte att läsa ({type(exc).__name__})",), 0, 0, 0, False)
    files = manifest.get("files")
    problems: list[str] = []
    rows = size_total = 0
    for name in tables:
        path = folder / f"{name}.jsonl"
        if not path.is_file():
            problems.append(f"{name}: filen saknas")
            continue
        size = path.stat().st_size
        size_total += size
        if files is not None:
            entry = files.get(path.name)
            if entry is None:
                problems.append(f"{name}: saknas i manifestets filförteckning")
            elif entry.get("bytes") != size or entry.get("sha256") != _sha256(path):
                problems.append(f"{name}: filen avviker från kontrollsumman")
        count = 0
        valid = True
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                try:
                    json.loads(line)
                except ValueError:
                    problems.append(f"{name}: rad {count + 1} är inte giltig JSON")
                    valid = False
                    break
                count += 1
        if valid and count != expected_counts.get(name):
            problems.append(f"{name}: {count} rader men manifestet anger {expected_counts.get(name)}")
        rows += count
    return BackupCheck(folder, not problems, tuple(problems), len(tables), rows, size_total, files is not None)


@dataclass(frozen=True)
class DrillResult:
    ok: bool
    restored: dict[str, int]
    skipped: tuple[str, ...]  # tabeller i backupen som saknas i modellerna och därför inte återställs
    mismatches: tuple[str, ...]


def restore_drill(folder: Path) -> DrillResult:
    """Provåterställer backupen till en tillfällig SQLite i minnet och jämför radantalen. Rör ingen databas."""
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool

    manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    try:
        restored = restore_database(engine, folder)
    finally:
        engine.dispose()
    skipped = tuple(name for name in manifest["tables"] if name not in restored)
    mismatches = tuple(name for name, count in restored.items() if count != manifest["row_counts"].get(name))
    return DrillResult(not mismatches, restored, skipped, mismatches)


def _scheduled_backups(root: Path) -> list[tuple[datetime, Path]]:
    found = []
    if not root.is_dir():
        return found
    for child in root.iterdir():
        if not (child.is_dir() and _STAMP.match(child.name)):
            continue
        try:
            manifest = json.loads((child / MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(manifest, dict) and manifest.get("meta", {}).get("scheduled") is True:
            found.append((datetime.strptime(child.name, STAMP_FORMAT).replace(tzinfo=UTC), child))
    return sorted(found, reverse=True)  # nyast först


def prune_scheduled_backups(root: Path, *, keep: int = 1, dry_run: bool = False) -> list[Path]:
    """Gallrar schemalagda backuper och returnerar de som togs bort (eller skulle tas bort).

    Behåller de `keep` senaste, så att en ny backup ersätter den förra. Bara mappar med
    `meta.scheduled` i manifestet kan gallras: manuella backuper (t.ex. före en migration) och
    mappar utan manifest rörs aldrig.
    """
    if keep < 1:
        raise ValueError("Minst en backup måste behållas.")
    removed = [path for _, path in _scheduled_backups(root)[keep:]]  # nyast först
    if not dry_run:
        for path in removed:
            shutil.rmtree(path)
    return removed


@dataclass(frozen=True)
class ScheduledResult:
    folder: Path
    check: BackupCheck
    mirror: Path | None
    mirror_check: BackupCheck | None
    pruned: tuple[Path, ...]

    @property
    def ok(self) -> bool:
        return self.check.ok and (self.mirror_check is None or self.mirror_check.ok)


def run_scheduled_backup(
    engine: Engine, root: Path, *, mirror: Path | None = None, keep: int = 1,
) -> ScheduledResult:
    """Backup, kontroll, valfri kopia till en annan plats och gallring – i den ordningen.

    Den nya backupen ersätter den förra, men först när både den och kopian är kontrollerade. Då finns
    alltid en fungerande backup kvar, även om något går fel.
    """
    folder = backup_database(engine, root, meta={"scheduled": True})
    check = verify_backup(folder)
    mirror_folder = mirror_check = None
    if check.ok and mirror is not None:
        mirror.mkdir(parents=True, exist_ok=True)
        mirror_folder = mirror / folder.name
        shutil.copytree(folder, mirror_folder)
        mirror_check = verify_backup(mirror_folder)
    result = ScheduledResult(folder, check, mirror_folder, mirror_check, ())
    if not result.ok:
        return result
    pruned = prune_scheduled_backups(root, keep=keep)
    if mirror is not None:
        pruned += prune_scheduled_backups(mirror, keep=keep)
    return ScheduledResult(folder, check, mirror_folder, mirror_check, tuple(pruned))


def _from_json(table: Table, record: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for column in table.columns:
        if column.name not in record:
            continue
        value = record[column.name]
        if value is not None and not isinstance(column.type, JSON):
            try:
                python_type = column.type.python_type
            except NotImplementedError:
                python_type = None
            if python_type is datetime:
                value = datetime.fromisoformat(value)
            elif python_type is date:
                value = date.fromisoformat(value)
            elif python_type is Decimal:
                value = Decimal(str(value))
            elif python_type is uuid.UUID:
                value = uuid.UUID(value)
        out[column.name] = value
    return out


def _self_reference_order(table: Table, rows: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Rader i omgångar där varje rad bara pekar på rader i tidigare omgångar (samma tabell)."""
    columns = [fk.parent.name for fk in table.foreign_keys if fk.column.table is table]
    if not columns or not rows:
        return [rows] if rows else []
    key = table.primary_key.columns.values()[0].name
    done: set = set()
    left = rows
    batches = []
    while left:
        ready = [r for r in left if all(r.get(c) is None or r[c] in done for c in columns)]
        if not ready:
            raise RuntimeError(f"{table.name}: rader pekar på rader som saknas i backupen")
        batches.append(ready)
        done.update(r[key] for r in ready)
        left = [r for r in left if r[key] not in done]
    return batches


def sync_sequences(conn, tables) -> dict[str, int]:
    """Ställer löpnumrens sekvenser (Postgres) efter det högsta id:t i varje tabell.

    Återställningen skriver id:n ur backupen, vilket inte flyttar sekvensen. Utan det här får den
    första nya raden id 1 och krockar med en återställd rad (ändringsärendenas händelser). Returnerar
    nästa värde per sekvens. Gör ingenting i andra databaser.
    """
    if conn.dialect.name != "postgresql":
        return {}
    quote = conn.dialect.identifier_preparer.quote
    synced: dict[str, int] = {}
    for table in tables:
        for col in table.primary_key.columns:
            sequence = conn.exec_driver_sql("SELECT pg_get_serial_sequence(%(t)s, %(c)s)",
                                            {"t": quote(table.name), "c": col.name}).scalar()
            if sequence is None:
                continue
            next_value = conn.execute(select(func.coalesce(func.max(col), 0) + 1)).scalar_one()
            conn.exec_driver_sql("SELECT setval(%(s)s, %(v)s, false)", {"s": sequence, "v": next_value})
            synced[sequence] = next_value
    return synced


def restore_database(engine: Engine, source: Path) -> dict[str, int]:
    """Läser in en backup till en databas där tabellerna är tomma. Skapar saknade tabeller och
    ställer löpnumrens sekvenser efter de återställda raderna."""
    manifest = json.loads((source / MANIFEST).read_text(encoding="utf-8"))
    Base.metadata.create_all(engine)
    tables = {t.name: t for t in Base.metadata.sorted_tables}
    restored: dict[str, int] = {}
    with engine.begin() as conn:
        not_empty = [
            name for name in manifest["tables"]
            if name in tables and conn.execute(select(func.count()).select_from(tables[name])).scalar()
        ]
        if not_empty:
            raise RuntimeError(
                f"Återställning avbruten – tabellerna är inte tomma: {', '.join(not_empty)}"
            )
        for name in manifest["tables"]:  # sparad i beroendeordning (föräldrar först)
            table = tables.get(name)
            path = source / f"{name}.jsonl"
            if table is None or not path.exists():
                continue
            rows = [
                _from_json(table, json.loads(line))
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            for batch in _self_reference_order(table, rows):
                conn.execute(insert(table), batch)
            restored[name] = len(rows)
        sync_sequences(conn, [tables[name] for name in restored])
    return restored
