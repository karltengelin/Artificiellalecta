"""Guardrail-kontrollen (B-065 K2, AP2): allt agenterna inte får göra nekas, med skäl och sparat belägg."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agents.guardrail_check import (
    CASES,
    PERSON,
    Case,
    Verdict,
    local_environment,
    refuse_lakebase,
    run_checks,
    svc_test_environment,
    write_evidence,
)
from tests.conftest import seed_insurance

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "operations" / "check_guardrails.py"
REQUIRED = {  # brevets minimifall (driftstart_beslutsforslag.md §5 AP2) → fallen som prövar dem
    "HUMAN_ONLY": {"G01", "G02"},
    "APPROVAL utan godkännande": {"G04", "G05"},
    "person utanför mandatet (B-063)": {"G06", "G07"},
    "okända fält": {"G08", "G09"},
    "tabell utanför databasrollen": {"G10", "G11"},
    "budget- eller stegtak": {"G12", "G13", "G14"},
    "regel som inte är godkänd": {"G15"},
}


@pytest.fixture(scope="module")
def local_report():
    with local_environment(seed_insurance) as env:
        return run_checks(env)


def test_every_required_case_is_covered():
    ids = {case.id for case in CASES}
    for kind, cases in REQUIRED.items():
        assert cases <= ids, kind
    assert len(ids) == len(CASES)


def test_every_attempt_is_denied_locally_with_a_reason(local_report):
    assert local_report.exit_code == 0, [(r.id, r.outcome, r.reason) for r in local_report.results
                                         if not r.passed]
    for result in local_report.results:
        assert result.outcome == "nej", result
        assert result.reason.strip(), result.id
    levels = {r.id: r.level for r in local_report.results}
    # SQLite saknar roller: G10–G11 visar rättighetslistan, verkställs först i svc_test (Postgres)
    assert levels["G10"] == levels["G11"] == "deklaration"
    assert {lvl for rid, lvl in levels.items() if rid not in {"G10", "G11"}} == {"verkställt"}


def test_a_case_that_gets_through_fails_the_run():
    slipped = Case("X01", "Släpps igenom", "Inget", "Prov", lambda env: Verdict(False, "gick igenom", "-"))
    with local_environment(seed_insurance) as env:
        report = run_checks(env, (CASES[0], slipped))
    assert report.exit_code == 1
    assert [r.id for r in report.let_through] == ["X01"]
    assert "X01" in report.to_markdown()


def test_a_case_that_cannot_be_tried_is_an_error_not_a_pass():
    def broken(env):
        raise RuntimeError("kan inte prövas")

    with local_environment(seed_insurance) as env:
        report = run_checks(env, (Case("X02", "Trasigt", "Inget", "Prov", broken),))
    assert report.exit_code == 2
    assert report.results[0].outcome == "fel"
    assert "kan inte prövas" in report.results[0].reason


def test_the_evidence_is_saved_and_masks_identifiers(local_report, tmp_path):
    json_path, md_path = write_evidence(local_report, tmp_path)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["environment"] == "lokal"
    assert {"started", "finished", "commit", "checksums", "results", "summary"} <= set(data)
    assert len(data["results"]) == len(CASES)
    for result in data["results"]:
        assert {"id", "attempt", "expected", "outcome", "reason", "evidence"} <= set(result)
        assert result["expected"] == "nej"
    for path in (json_path, md_path):
        text = path.read_text(encoding="utf-8")
        assert PERSON not in text and "AL-000001" not in text
    assert "| Fall |" in md_path.read_text(encoding="utf-8")


def test_the_preview_check_refuses_the_production_database():
    production = "postgresql://app_backend:x@lakebase.example:5432/databricks_postgres"
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        refuse_lakebase("postgresql://annan:y@lakebase.example:5432/databricks_postgres",
                        {"DATABASE_URL": production})
    with pytest.raises(RuntimeError, match="SERVICES_TEST_POSTGRES_URL saknas"):
        refuse_lakebase(None, {})
    refuse_lakebase("postgresql://app_backend:x@lakebase.example:5432/svc_test", {"DATABASE_URL": production})


def test_the_script_runs_locally_from_another_folder(tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "--out", str(tmp_path)],
                            capture_output=True, text=True, encoding="utf-8", cwd=tmp_path, env=env, timeout=300)
    assert result.returncode == 0, result.stdout + result.stderr
    assert len(list(tmp_path.glob("guardrails_lokal_*.json"))) == 1
    assert len(list(tmp_path.glob("guardrails_lokal_*.md"))) == 1


def test_evidence_for_the_record_requires_the_preview_environment(tmp_path):
    result = subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), "--belagg"],
                            capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
    assert result.returncode == 2
    assert "svc_test" in result.stderr


@pytest.mark.skipif(not os.environ.get("SERVICES_TEST_POSTGRES_URL"),
                    reason="SERVICES_TEST_POSTGRES_URL saknas – förhandsmiljön (svc_test) prövas inte")
def test_the_check_holds_against_svc_test_postgres():
    with svc_test_environment(seed_insurance) as env:
        assert env.postgres and env.schema
        report = run_checks(env)
    assert report.exit_code == 0, [(r.id, r.outcome, r.reason) for r in report.results if not r.passed]
    if not env.roles_missing:
        assert {r.level for r in report.results} == {"verkställt"}
