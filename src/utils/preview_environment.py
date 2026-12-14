"""Förhandsmiljön (B-065 D3, AP9): en återställbar kopia av Lakebase i den isolerade databasen `svc_test`.

Här provar Karl utvecklaragentens ändringar innan de förs in. Miljön består av

- **kopian:** schemat `forhandsmiljo` i `SERVICES_TEST_POSTGRES_URL`, inläst från en Lakebase-backup på disk med
  januarirepetitionens metod (`utils.backup.restore_database`). Återställningen läser in backupen i ett nytt schema
  och byter in det först när allt är inläst, så att ett avbrott lämnar den förra kopian orörd. Vilken backup
  kopian kommer från står som JSON i schemats kommentar och visas i miljönotisen.
- **koden:** en worktree (kandidatens branch), startad med `scripts/preview/start_preview.py` på port 8766.
- **nycklarna:** `seal_environment` gör processens miljö till förhandsmiljöns innan något annat läses. Driftens
  databasadresser byts mot en ogiltig adress, driftens hemligheter töms och varje AI- och GitHub-nyckel ersätts
  med förhandsmiljöns egen (`FORHANDSMILJO_<namn>`) eller töms om den saknas. Tomma värden hindrar också
  `load_dotenv()` från att läsa tillbaka driftens värden ur `.env`.

Ingenting här ansluter till Lakebase. En ny kopia kräver en ny backup av Lakebase
(`scripts/maintenance/backup_database.py`), och den tas bara efter Karls OK för just den läsningen.
"""

from __future__ import annotations

import json
import re
import socket
import subprocess
from collections.abc import MutableMapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = "forhandsmiljo"
PORT = 8766
BLOCKED_URL = "postgresql://forhandsmiljo.invalid/ingen-lakebase"
SEALED = "FORHANDSMILJO_FORSEGLAD"
OWN_PREFIX = "FORHANDSMILJO_"
TEST_URL = "SERVICES_TEST_POSTGRES_URL"

#: Driftens databasadresser. Förhandsmiljön får aldrig nå dem, och dess egen adress får aldrig vara någon av dem.
DRIFT_URLS = (
    "DATABASE_URL",
    "AGENT_FORSAKRING_DATABASE_URL",
    "AGENT_AKTUARIE_DATABASE_URL",
    "AGENT_COMPLIANCE_DATABASE_URL",
    "KAPITAL_DRIFTLASARE_DATABASE_URL",
)
#: Driftens övriga hemligheter, som förhandsmiljön inte har någon användning för.
DRIFT_SECRETS = ("DATABRICKS_HOST", "DATABRICKS_TOKEN", "SUPABASE_URL", "SUPABASE_ANON_KEY",
                 "SUPABASE_SERVICE_ROLE_KEY")
#: Nycklar som förhandsmiljön har egna versioner av: team- och utvecklingsnycklarna ingår (`_KAPITAL`, `_UTVECKLING`).
_OWN_KEY = re.compile(r"^(ANTHROPIC_API_KEY|OPENAI_API_KEY)(_[A-Z0-9_]+)?$|^DEVELOPMENT_GITHUB_TOKEN$")
_SCHEMA_NAME = re.compile(r"^[a-z][a-z0-9_]{0,62}$")


class PreviewError(RuntimeError):
    """Förhandsmiljön kan inte startas eller återställas säkert."""


# --- adresser och miljö -----------------------------------------------------------------------------


def same_database(a: str | None, b: str | None) -> bool:
    """Samma server och databas, oavsett användare och lösenord."""
    from sqlalchemy.engine import make_url

    if not (a and b):
        return False
    try:
        ua, ub = make_url(a), make_url(b)
    except Exception:  # noqa: BLE001 – en ogiltig adress är inte driftens databas
        return False
    return (ua.host, ua.port, ua.database) == (ub.host, ub.port, ub.database)


def database_url(environ: MutableMapping[str, str]) -> str:
    """Förhandsmiljöns databas. Stoppar om den saknas eller är driftens."""
    url = (environ.get(TEST_URL) or "").strip()
    if not url:
        raise PreviewError(f"{TEST_URL} saknas i .env – förhandsmiljön har ingen databas")
    for name in DRIFT_URLS:
        if same_database(url, environ.get(name)):
            raise PreviewError(f"{TEST_URL} pekar på samma databas som {name} (drift) – förhandsmiljön vägrar")
    return url


def own_key_name(name: str) -> str | None:
    """Förhandsmiljöns variabel för en nyckel, t.ex. ANTHROPIC_API_KEY → FORHANDSMILJO_ANTHROPIC_API_KEY."""
    return OWN_PREFIX + name if _OWN_KEY.match(name) else None


def seal_environment(environ: MutableMapping[str, str]) -> dict[str, str]:
    """Gör `environ` till förhandsmiljöns. Returnerar vad som hände per variabel (bara namn, aldrig värden).

    Anropas efter att `.env` lästs in. Idempotent. Stoppar innan något ändras om förhandsmiljöns databas saknas eller
    är driftens.
    """
    database_url(environ)
    changes: dict[str, str] = {}
    for name in DRIFT_URLS:
        if environ.get(name) != BLOCKED_URL:
            environ[name] = BLOCKED_URL
            changes[name] = "spärrad"
    for name in DRIFT_SECRETS:
        if environ.get(name):
            changes[name] = "tömd"
        environ[name] = ""
    for name in sorted(environ):
        own = own_key_name(name)
        if own is None:
            continue
        value = (environ.get(own) or "").strip()
        if value:
            if environ.get(name) != value:
                changes[name] = f"ersatt med {own}"
            environ[name] = value
        else:
            if environ.get(name):
                changes[name] = f"tömd ({own} saknas)"
            environ[name] = ""
    # Förhandsmiljöns egna nycklar utan motsvarighet i miljön (t.ex. en GitHub-läsnyckel bara för förhandsmiljön)
    for own in [n for n in environ if n.startswith(OWN_PREFIX) and n != SEALED]:
        name = own[len(OWN_PREFIX):]
        if own_key_name(name) and name not in changes and (environ.get(own) or "").strip() and not environ.get(name):
            environ[name] = environ[own].strip()
            changes[name] = f"satt från {own}"
    environ[SEALED] = "1"
    return changes


def is_sealed(environ: MutableMapping[str, str]) -> bool:
    return environ.get(SEALED) == "1" and all(environ.get(name) == BLOCKED_URL for name in DRIFT_URLS)


# --- kopian ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CopyInfo:
    """Varifrån kopian kommer – sparad som JSON i schemats kommentar."""

    backup: str
    backup_created_at: str | None
    restored_at: str
    tables: int
    rows: int

    def as_json(self) -> str:
        return json.dumps(self.__dict__, ensure_ascii=False, sort_keys=True)

    @classmethod
    def from_json(cls, text: str | None) -> CopyInfo | None:
        try:
            data = json.loads(text or "")
            return cls(backup=str(data["backup"]), backup_created_at=data.get("backup_created_at"),
                       restored_at=str(data["restored_at"]), tables=int(data["tables"]), rows=int(data["rows"]))
        except (ValueError, KeyError, TypeError):
            return None


def _check_schema(name: str) -> str:
    if not _SCHEMA_NAME.match(name):
        raise PreviewError(f"Ogiltigt schemanamn: {name!r}")
    return name


def _schema_exists(conn, schema: str) -> bool:
    from sqlalchemy import text

    return conn.execute(text("SELECT 1 FROM pg_namespace WHERE nspname = :s"), {"s": schema}).first() is not None


def describe_copy(url: str, schema: str = SCHEMA) -> CopyInfo | None:
    """Kopian i förhandsmiljön, eller None om den inte finns. Läser bara `svc_test`."""
    from sqlalchemy import create_engine, text

    _check_schema(schema)
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            comment = conn.execute(
                text("SELECT obj_description(oid, 'pg_namespace') FROM pg_namespace WHERE nspname = :s"),
                {"s": schema},
            ).scalar()
    finally:
        engine.dispose()
    return CopyInfo.from_json(comment)


def missing_tables(url: str, names: tuple[str, ...], schema: str = SCHEMA) -> list[str]:
    """De av `names` som saknas i kopian, t.ex. tabeller från en migration som ännu inte är införd i Lakebase."""
    from sqlalchemy import create_engine, inspect

    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            present = set(inspect(conn).get_table_names(schema=_check_schema(schema)))
    finally:
        engine.dispose()
    return [name for name in names if name not in present]


def latest_backup(root: Path) -> Path:
    """Den senaste Lakebase-backupen (mappnamn ÅÅÅÅMMDDTHHMMSSZ med manifest) under `root`."""
    found = sorted(p for p in root.glob("*") if re.fullmatch(r"\d{8}T\d{6}Z", p.name) and (p / "manifest.json").is_file())
    if not found:
        raise PreviewError(f"Ingen backup med manifest.json i {root}")
    return found[-1]


_OWNED_SEQUENCES = """
SELECT s.relname AS sequence, t.relname AS tab, a.attname AS col
FROM pg_class s
JOIN pg_namespace n ON n.oid = s.relnamespace
JOIN pg_depend d ON d.objid = s.oid AND d.deptype IN ('a', 'i')
JOIN pg_class t ON t.oid = d.refobjid
JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = d.refobjsubid
WHERE s.relkind = 'S' AND n.nspname = %(schema)s
ORDER BY 1
"""


def sync_sequences(conn, schema: str) -> dict[str, int]:
    """Ställer varje sekvens i `schema` efter det högsta återställda värdet i sin kolumn.

    Återställningen skriver id:n ur backupen men flyttar inte sekvenserna, så den första nya raden i en
    tabell med löpnummer (ändringsärendenas händelser) skulle annars krocka med en återställd rad.
    Returnerar nästa värde per sekvens.
    """
    _check_schema(schema)
    synced = {}
    for sequence, tab, col in conn.exec_driver_sql(_OWNED_SEQUENCES, {"schema": schema}).all():
        target = f'"{schema}"."{tab}"'
        next_value = conn.exec_driver_sql(f'SELECT COALESCE(MAX("{col}"), 0) + 1 FROM {target}').scalar_one()
        conn.exec_driver_sql("SELECT setval(%(seq)s::regclass, %(value)s, false)",
                             {"seq": f'"{schema}"."{sequence}"', "value": next_value})
        synced[sequence] = next_value
    return synced


def reset_copy(url: str, backup: Path, *, schema: str = SCHEMA, now: datetime | None = None) -> CopyInfo:
    """Läser in `backup` som ny kopia i `schema`. Den förra kopian byts ut i ett steg och tas sedan bort.

    Backupen kontrolleras mot manifestets kontrollsummor först. Bara `url` (svc_test) ansluts.
    """
    from sqlalchemy import create_engine

    from utils.backup import restore_database, verify_backup

    _check_schema(schema)
    check = verify_backup(backup)
    if not check.ok:
        raise PreviewError(f"Backupen {backup.name} klarar inte kontrollen: {'; '.join(check.problems)}")
    manifest = json.loads((backup / "manifest.json").read_text(encoding="utf-8"))
    now = now or datetime.now(UTC)
    stamp = f"{now:%Y%m%d%H%M%S}"
    staging, old = _check_schema(f"{schema}_ny_{stamp}"), _check_schema(f"{schema}_gammal_{stamp}")
    admin = create_engine(url)
    try:
        with admin.begin() as conn:
            conn.exec_driver_sql(f'CREATE SCHEMA "{staging}"')
        engine = create_engine(url, connect_args={"options": f"-csearch_path={staging}"})
        try:
            restored = restore_database(engine, backup)
            with engine.begin() as conn:
                sync_sequences(conn, staging)
        except BaseException:
            with admin.begin() as conn:
                conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{staging}" CASCADE')
            raise
        finally:
            engine.dispose()
        info = CopyInfo(backup=backup.name, backup_created_at=manifest.get("created_at"),
                        restored_at=now.isoformat(timespec="seconds"), tables=len(restored),
                        rows=sum(restored.values()))
        comment = info.as_json().replace("'", "''")
        with admin.begin() as conn:  # bytet sker i en transaktion
            existed = _schema_exists(conn, schema)
            if existed:
                conn.exec_driver_sql(f'ALTER SCHEMA "{schema}" RENAME TO "{old}"')
            conn.exec_driver_sql(f'ALTER SCHEMA "{staging}" RENAME TO "{schema}"')
            conn.exec_driver_sql(f"COMMENT ON SCHEMA \"{schema}\" IS '{comment}'")
            if existed:
                conn.exec_driver_sql(f'DROP SCHEMA "{old}" CASCADE')
    finally:
        admin.dispose()
    return info


def drop_copy(url: str, schema: str) -> None:
    """Tar bort ett schema i förhandsmiljön (för proven). Den ordinarie kopian tas bort bara genom en ny återställning."""
    from sqlalchemy import create_engine

    if _check_schema(schema) == SCHEMA:
        raise PreviewError("Förhandsmiljöns kopia tas inte bort här – återställ den i stället")
    admin = create_engine(url)
    try:
        with admin.begin() as conn:
            conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
    finally:
        admin.dispose()


# --- koden och servern -------------------------------------------------------------------------------


@dataclass(frozen=True)
class CodeInfo:
    """Vilken kod förhandsmiljön kör: worktreens namn, branch och commit."""

    checkout: str
    branch: str
    commit: str
    dirty: bool


def _git(path: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=path, capture_output=True, text=True, check=True,
                          encoding="utf-8").stdout.strip()


def is_main_checkout(path: Path) -> bool:
    """Sant för huvudkatalogen (drift). Förhandsmiljön körs i en worktree."""
    git_dir = Path(_git(path, "rev-parse", "--path-format=absolute", "--git-dir")).resolve()
    common = Path(_git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    return git_dir == common


def main_checkout(path: Path) -> Path:
    return Path(_git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent


def code_info(path: Path) -> CodeInfo:
    try:
        branch = _git(path, "rev-parse", "--abbrev-ref", "HEAD")
        commit = _git(path, "rev-parse", "--short", "HEAD")
        dirty = bool(_git(path, "status", "--porcelain", "--untracked-files=no"))
        top = Path(_git(path, "rev-parse", "--show-toplevel"))
    except (OSError, subprocess.CalledProcessError):
        return CodeInfo(checkout=path.name, branch="okänd", commit="okänd", dirty=False)
    return CodeInfo(checkout=top.name, branch=branch, commit=commit, dirty=dirty)


def port_in_use(port: int = PORT, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex((host, port)) == 0


@dataclass(frozen=True)
class PreviewNotice:
    """Det miljönotisen visar: kopians ursprung och koden som körs."""

    copy: CopyInfo
    code: CodeInfo

    @property
    def copy_label(self) -> str:
        created = (self.copy.backup_created_at or "")[:16].replace("T", " ")
        return f"backup {self.copy.backup}" + (f" ({created} UTC)" if created else "")

    @property
    def restored_label(self) -> str:
        return self.copy.restored_at[:16].replace("T", " ") + " UTC"

    @property
    def code_label(self) -> str:
        return f"{self.code.branch} @ {self.code.commit}" + (" med ocommittade ändringar" if self.code.dirty else "")


def notice_for(url: str, repo_root: Path, schema: str = SCHEMA) -> PreviewNotice:
    """Miljönotisen för en start. Stoppar om kopian saknas."""
    info = describe_copy(url, schema)
    if info is None:
        raise PreviewError("Förhandsmiljön har ingen kopia av Lakebase – kör scripts/preview/reset_preview.py först")
    return PreviewNotice(copy=info, code=code_info(repo_root))
