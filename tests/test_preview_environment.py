"""Förhandsmiljön (B-065 AP9): förseglad miljö, kopian av Lakebase i svc_test, start ur en worktree och miljönotisen."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import uuid
from dataclasses import replace
from pathlib import Path

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from utils import preview_environment as pe
from web.config import WebConfigError, WebSettings

ROOT = Path(__file__).resolve().parents[1]
LAKEBASE = "postgresql://drift:hemligt@lakebase.example:5432/databricks_postgres"
SVC_TEST = "postgresql://prov:hemligt@lakebase.example:5432/svc_test"
COPY = pe.CopyInfo(backup="20261210T200656Z", backup_created_at="2026-12-10T20:07:22+00:00",
                   restored_at="2026-12-13T10:00:00+00:00", tables=63, rows=120000)
CODE = pe.CodeInfo(checkout="ap9-prov", branch="claude/kandidat", commit="abc1234", dirty=False)


def drift_environment(**extra) -> dict[str, str]:
    env = {name: LAKEBASE for name in pe.DRIFT_URLS}
    env.update({
        "SERVICES_TEST_POSTGRES_URL": SVC_TEST, "DATABRICKS_TOKEN": "dapi-drift", "ANTHROPIC_API_KEY": "sk-drift",
        "ANTHROPIC_API_KEY_KAPITAL": "sk-kapital", "OPENAI_API_KEY": "sk-openai", "DEVELOPMENT_GITHUB_TOKEN": "gh-drift",
        "OPERATOR_ID": "karl",
    })
    env.update(extra)
    return env


# --- förseglingen -------------------------------------------------------------------------------------


def test_sealing_blocks_drift_and_replaces_every_key():
    env = drift_environment(FORHANDSMILJO_ANTHROPIC_API_KEY="sk-forhand")
    changes = pe.seal_environment(env)
    assert all(env[name] == pe.BLOCKED_URL for name in pe.DRIFT_URLS)
    assert env["DATABRICKS_TOKEN"] == "" and env["SUPABASE_SERVICE_ROLE_KEY"] == ""
    assert env["ANTHROPIC_API_KEY"] == "sk-forhand"
    assert env["ANTHROPIC_API_KEY_KAPITAL"] == "" and env["OPENAI_API_KEY"] == ""
    assert env["DEVELOPMENT_GITHUB_TOKEN"] == ""
    assert env["SERVICES_TEST_POSTGRES_URL"] == SVC_TEST and env["OPERATOR_ID"] == "karl"
    assert pe.is_sealed(env)
    # Redovisningen innehåller namn, aldrig värden
    assert changes["ANTHROPIC_API_KEY"] == "ersatt med FORHANDSMILJO_ANTHROPIC_API_KEY"
    assert not any(secret in " ".join(changes.values()) for secret in ("sk-", "gh-", "dapi", "hemligt"))
    assert pe.seal_environment(env) == {}  # idempotent


def test_all_company_connections_are_sealed():
    from agents.company_connections import COMPANY_CONNECTIONS

    names = {name for _, name in COMPANY_CONNECTIONS.values()}
    assert names <= set(pe.DRIFT_URLS)
    env = drift_environment()
    pe.seal_environment(env)
    assert all(env[name] == pe.BLOCKED_URL for name in names)


def test_own_github_read_key_is_used_without_a_drift_counterpart():
    env = drift_environment(FORHANDSMILJO_DEVELOPMENT_GITHUB_TOKEN="gh-las")
    del env["DEVELOPMENT_GITHUB_TOKEN"]
    pe.seal_environment(env)
    assert env["DEVELOPMENT_GITHUB_TOKEN"] == "gh-las"


def test_dotenv_cannot_bring_back_drift_values(tmp_path, monkeypatch):
    dotenv = tmp_path / ".env"
    dotenv.write_text(f"DATABASE_URL={LAKEBASE}\nANTHROPIC_API_KEY=sk-drift\nDATABRICKS_TOKEN=dapi\n", encoding="utf-8")
    env = drift_environment()
    pe.seal_environment(env)
    monkeypatch.setattr(os, "environ", env)
    load_dotenv(dotenv)
    assert env["DATABASE_URL"] == pe.BLOCKED_URL and env["ANTHROPIC_API_KEY"] == "" and env["DATABRICKS_TOKEN"] == ""


@pytest.mark.parametrize("name", pe.DRIFT_URLS)
def test_preview_refuses_a_database_that_is_drift(name):
    other_user = LAKEBASE.replace("drift:hemligt", "annan:roll")
    env = drift_environment(SERVICES_TEST_POSTGRES_URL=other_user)
    env = {k: (v if k in (name, "SERVICES_TEST_POSTGRES_URL") else "") for k, v in env.items()}
    with pytest.raises(pe.PreviewError, match=name):
        pe.seal_environment(env)
    assert env[name] == LAKEBASE  # inget ändrat före stoppet


def test_preview_requires_its_own_database():
    with pytest.raises(pe.PreviewError, match="saknas"):
        pe.seal_environment({"DATABASE_URL": LAKEBASE})


# --- kopian och koden ---------------------------------------------------------------------------------


def test_copy_info_round_trips_and_rejects_foreign_comments():
    assert pe.CopyInfo.from_json(COPY.as_json()) == COPY
    assert pe.CopyInfo.from_json(None) is None
    assert pe.CopyInfo.from_json('{"annat": 1}') is None


def test_latest_backup_ignores_folders_that_are_not_backups(tmp_path):
    for name in ("20261209T052212Z", "20261210T200656Z", "certa-aktiv-svc-test", "20261211T000000Z"):
        (tmp_path / name).mkdir()
    for name in ("20261209T052212Z", "20261210T200656Z", "certa-aktiv-svc-test"):
        (tmp_path / name / "manifest.json").write_text("{}", encoding="utf-8")
    assert pe.latest_backup(tmp_path).name == "20261210T200656Z"  # 1211 saknar manifest
    with pytest.raises(pe.PreviewError):
        pe.latest_backup(tmp_path / "saknas")


def test_schema_names_are_checked():
    with pytest.raises(pe.PreviewError):
        pe.describe_copy(SVC_TEST, 'forhandsmiljo"; DROP SCHEMA public; --')
    with pytest.raises(pe.PreviewError, match="återställ"):
        pe.drop_copy(SVC_TEST, pe.SCHEMA)


def git(path, *args):
    subprocess.run(["git", "-c", "user.name=prov", "-c", "user.email=prov@example.invalid", *args], cwd=path,
                   check=True, capture_output=True)


@pytest.fixture
def repository(tmp_path):
    main = tmp_path / "huvud"
    (main / "scripts" / "web").mkdir(parents=True)
    (main / "src" / "utils").mkdir(parents=True)
    (main / "scripts" / "web" / "start_ui.py").write_text("", encoding="utf-8")
    (main / "src" / "utils" / "preview_environment.py").write_text("", encoding="utf-8")
    git(main, "init", "-q", "-b", "main")
    git(main, "add", ".")
    git(main, "commit", "-q", "-m", "start")
    git(main, "worktree", "add", "-q", "-b", "claude/kandidat", str(tmp_path / "kandidat"))
    return main, tmp_path / "kandidat"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "preview" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_preview_runs_in_a_worktree_never_in_the_main_checkout(repository):
    main, worktree = repository
    start = load_script("start_preview")
    assert pe.is_main_checkout(main) and not pe.is_main_checkout(worktree)
    assert pe.main_checkout(worktree).resolve() == main.resolve()
    with pytest.raises(pe.PreviewError, match="huvudkatalogen"):
        start.check_worktree(main)
    start.check_worktree(worktree)
    info = pe.code_info(worktree)
    assert (info.checkout, info.branch, info.dirty) == ("kandidat", "claude/kandidat", False)
    (worktree / "src" / "utils" / "preview_environment.py").unlink()
    assert pe.code_info(worktree).dirty
    with pytest.raises(pe.PreviewError, match="AP9"):
        start.check_worktree(worktree)
    command = start.command_for(worktree, 8766)
    assert command[-4:] == ["--db", "svc_test", "--port", "8766"]
    assert command[3] == str(worktree / "scripts" / "web" / "start_ui.py")


def test_notice_requires_a_copy(monkeypatch, tmp_path):
    monkeypatch.setattr(pe, "describe_copy", lambda url, schema=pe.SCHEMA: None)
    with pytest.raises(pe.PreviewError, match="reset_preview"):
        pe.notice_for(SVC_TEST, tmp_path)
    monkeypatch.setattr(pe, "describe_copy", lambda url, schema=pe.SCHEMA: COPY)
    notice = pe.notice_for(SVC_TEST, ROOT)
    assert notice.copy_label == "backup 20261210T200656Z (2026-12-10 20:07 UTC)"
    assert notice.restored_label == "2026-12-13 10:00 UTC"


# --- webben -------------------------------------------------------------------------------------------


def test_the_web_refuses_the_preview_without_a_copy(monkeypatch):
    from web import database

    for name in pe.DRIFT_URLS:
        monkeypatch.setenv(name, LAKEBASE)
    monkeypatch.setenv("SERVICES_TEST_POSTGRES_URL", SVC_TEST)
    monkeypatch.setattr(database, "describe_copy", lambda url: None)
    with pytest.raises(WebConfigError, match="reset_preview"):
        database.svc_test_engine()
    monkeypatch.setenv("SERVICES_TEST_POSTGRES_URL", LAKEBASE.replace("drift", "annan"))
    with pytest.raises(WebConfigError, match="DATABASE_URL"):
        database.svc_test_engine()


def test_the_notice_belongs_to_the_preview_only():
    notice = pe.PreviewNotice(copy=COPY, code=CODE)
    with pytest.raises(WebConfigError, match="svc_test"):
        WebSettings(database="demo", preview=notice)
    assert WebSettings(database="svc_test", preview=notice).database_label == "FÖRHANDSMILJÖ – kopia av Lakebase"


def test_every_page_shows_the_preview_notice(web):
    from web import create_app

    notice = pe.PreviewNotice(copy=COPY, code=replace(CODE, dirty=True))
    settings = replace(web.app.state.settings, database="svc_test", preview=notice)
    with TestClient(create_app(service=web.service, settings=settings)) as client:
        page = client.get("/sok")
    assert page.status_code == 200
    assert "data-preview-notice" in page.text and "shell-body--preview" in page.text
    assert "backup 20261210T200656Z (2026-12-10 20:07 UTC)" in page.text
    assert "claude/kandidat @ abc1234 med ocommittade ändringar i ap9-prov" in page.text
    assert "Ändringar här når aldrig Lakebase" in page.text
    with TestClient(web.app) as demo:
        assert "data-preview-notice" not in demo.get("/sok").text


def test_the_login_page_shows_the_preview_notice_before_sign_in(web):
    from argon2 import PasswordHasher

    from web import create_app

    hashed = PasswordHasher().hash("endast-en-syntetisk-testlosenfras")
    base = replace(web.app.state.settings, portal_login=True, operator_password_hash=hashed)
    for database, shown in (("svc_test", True), ("demo", False)):
        app = create_app(service=web.service, settings=replace(base, database=database))
        with TestClient(app, base_url="https://testserver") as client:
            page = client.get("/")
        assert page.template.name == "portal_login.html"
        assert ("data-preview-notice" in page.text) is shown


def test_starting_the_web_in_the_preview_seals_the_process(monkeypatch):
    from web import __main__ as entry

    env = drift_environment(HANDLAGGARE_DB="svc_test", KAPITAL_ORDERPROV="true")
    monkeypatch.setattr(os, "environ", env)
    # Provet gäller bara den syntetiska miljön, aldrig den riktiga .env.
    monkeypatch.setattr("web.config.load_dotenv", None)
    monkeypatch.setattr("utils.preview_environment.notice_for", lambda url, root: pe.PreviewNotice(COPY, CODE))
    parser = entry.argparse.ArgumentParser()
    unsealed = WebSettings.from_env()
    assert not unsealed.capital_order_test
    settings = entry.preview_settings(unsealed, parser)
    assert settings.capital_order_test and settings.capital_order_test_url == SVC_TEST
    assert not replace(settings, database="lakebase", preview=None).capital_order_test
    assert pe.is_sealed(env) and env["ANTHROPIC_API_KEY"] == ""
    assert settings.database == "svc_test" and settings.preview.copy == COPY
    assert settings.development_github_token is None and settings.capital_read_database_url is None


# --- mot svc_test -------------------------------------------------------------------------------------


@pytest.mark.skipif(not os.environ.get("SERVICES_TEST_POSTGRES_URL"),
                    reason="SERVICES_TEST_POSTGRES_URL saknas – förhandsmiljön (svc_test) prövas inte")
def test_reset_replaces_the_copy_in_one_step_against_svc_test(tmp_path):
    from sqlalchemy import inspect, text

    from utils.backup import backup_database
    from utils.demo_data import create_demo_database

    url = pe.database_url(dict(os.environ))
    from services.change_requests import ChangeRequestDraft, ChangeRequests
    from services.contract import Actor
    from services.db import session_factory_for

    source = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    create_demo_database(source)
    operator, case_id = Actor.human("karl"), uuid.uuid4()
    draft = ChangeRequestDraft(kind="defect", title="Fel i fiktiv offert", need="Rabatten ska dras av.")
    ChangeRequests(session_factory_for(source)).create(operator, case_id, draft)
    assert ChangeRequests(session_factory_for(source)).move(operator, case_id, "new", "in_progress")
    first = backup_database(source, tmp_path / "a")
    with source.begin() as conn:
        conn.exec_driver_sql("DELETE FROM approval_requests")
    second = backup_database(source, tmp_path / "b")
    source.dispose()

    schema = f"forhandsmiljo_prov_{uuid.uuid4().hex[:6]}"
    try:
        info = pe.reset_copy(url, first, schema=schema)
        assert pe.describe_copy(url, schema) == info and info.backup == first.name and info.rows > 0
        engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM approval_requests")).scalar() == 2
        # Ändringsärendena följer med, och sekvenserna är ställda: nästa händelse krockar inte
        copied = ChangeRequests(session_factory_for(engine))
        assert copied.get(operator, case_id).status == "in_progress"
        assert copied.move(operator, case_id, "in_progress", "new")
        engine.dispose()
        again = pe.reset_copy(url, second, schema=schema)
        assert pe.describe_copy(url, schema).backup == second.name and again.rows == info.rows - 2
        engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM approval_requests")).scalar() == 0
        engine.dispose()
        admin = create_engine(url)
        leftovers = [s for s in inspect(admin).get_schema_names() if s.startswith(f"{schema}_")]
        admin.dispose()
        assert leftovers == []  # varken det nya eller det gamla schemat ligger kvar
    finally:
        pe.drop_copy(url, schema)


@pytest.mark.skipif(not os.environ.get("SERVICES_TEST_POSTGRES_URL"),
                    reason="SERVICES_TEST_POSTGRES_URL saknas – förhandsmiljön (svc_test) prövas inte")
def test_the_web_reads_the_copy_in_svc_test(monkeypatch):
    """Webben mot den verkliga kopian i schemat forhandsmiljo, med förseglad miljö och ett syntetiskt provkonto."""
    from argon2 import PasswordHasher
    from sqlalchemy import text

    from web import create_app
    from web import database as web_database

    env = dict(os.environ)
    url = pe.database_url(env)
    copy = pe.describe_copy(url)
    if copy is None:
        pytest.skip("Förhandsmiljön har ingen kopia – kör scripts/preview/reset_preview.py")
    pe.seal_environment(env)
    monkeypatch.setattr(os, "environ", env)
    password = "endast-en-syntetisk-testlosenfras"
    settings = WebSettings(database="svc_test", allowed_hosts=("testserver",), portal_login=True,
                           operator_password_hash=PasswordHasher().hash(password),
                           preview=pe.PreviewNotice(copy=copy, code=pe.code_info(ROOT)))
    engine = web_database.svc_test_engine()
    try:
        with engine.connect() as conn:
            insured = conn.execute(text("SELECT count(*) FROM insured_persons")).scalar()
        assert insured > 0
        service, agent = web_database._services_for(settings, web_database.session_factory_for(engine))
        app = create_app(service=service, settings=settings, case_agent=agent)
        with TestClient(app, base_url="https://testserver") as client:
            token = client.get("/logga-in").context["session_csrf"]
            signed = client.post("/logga-in", headers={"Origin": "https://testserver"}, follow_redirects=False,
                                 data={"username": settings.operator_id, "password": password, "csrf_token": token})
            assert signed.status_code == 303
            page = client.get("/forsakrade")
            development = client.get("/central/utveckling")
        assert page.status_code == 200
        assert f"från backup {copy.backup}" in page.text and "Ändringar här når aldrig Lakebase" in page.text
        # Utvecklingsytan finns i kopian när ändringsärendenas tabeller gör det (B-065 AP9)
        from models.change_request import CHANGE_TABLES

        has_tables = not pe.missing_tables(url, tuple(table.name for table in CHANGE_TABLES))
        assert development.status_code == (200 if has_tables else 404)
        assert (app.state.change_releases is None) and (app.state.change_requests is not None) == has_tables
    finally:
        engine.dispose()
