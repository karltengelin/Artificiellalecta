"""ClaudeCli och kodarfabriken (B-060, B-065 D7/AP9). Inga riktiga modellanrop: CLI:t ersätts av en dubbel."""

import json
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
from uuid import UUID, uuid4

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from agents import development_claude, development_codex
from agents.development import (
    CoderUsage,
    CodingError,
    CodingResult,
    CodingTask,
    run_development_case,
)
from agents.development import TestEvidence as Evidence
from agents.development_claude import ClaudeCli
from agents.development_coder import (
    CoderChoice,
    CoderConfigError,
    build_coder,
    choice_from,
    isolated_env,
)
from agents.development_codex import CodexCli
from agents.journal import read_journal
from ai.costs import normalize_cli_event
from scripts.demo import run_development_case as demo_script
from scripts.demo.run_development_case import DRAFT, FILE, SOURCE, verify_quote
from scripts.demo.run_sandbox_policy import ScriptedCoder
from services.change_requests import DEVELOPER, ChangeQueueRun
from web.app import create_app
from web.config import WebSettings

KEY = "sk-ant-utveckling-syntetisk"
BASE = "/central/utveckling"
ORIGIN = {"Origin": "https://testserver"}
PASSWORD = "en-fiktiv-losenfras-for-b060"


@pytest.fixture(scope="module")
def password_hash():
    return PasswordHasher().hash(PASSWORD)


@pytest.fixture
def settings(tmp_path, password_hash):
    return WebSettings(demo_path=tmp_path / "demo.db", allowed_hosts=("testserver",),
                       handler_id="legacy-handler", operator_id="karl", operator_password_hash=password_hash)


def client_for(app):
    return TestClient(app, base_url="https://testserver", follow_redirects=False)


def login(client):
    page = client.get("/logga-in")
    response = client.post("/logga-in", headers=ORIGIN, data={
        "username": "karl", "password": PASSWORD, "csrf_token": page.context["session_csrf"]})
    assert response.status_code == 303


def new_case(client):
    page = client.get(BASE + "/ny")
    form = {"request_id": str(page.context["request_id"]), "csrf_token": page.context["operator_csrf"],
            **DRAFT.model_dump(mode="json", exclude_none=True)}
    detail = client.post(BASE, headers=ORIGIN, data=form).headers["location"]
    return UUID(form["request_id"]), detail


def demo_scope(case_id):
    return ChangeQueueRun(actor=DEVELOPER, run_id=uuid4(), requested_by="karl", allowed_requests={case_id})


def environment(tmp_path, **extra):
    profile = tmp_path / "profil"
    profile.mkdir(exist_ok=True)
    claude = tmp_path / "claude.exe"
    claude.write_text("", encoding="utf-8")
    return {
        "SystemRoot": "C:\\Windows", "PATH": str(tmp_path), "TEMP": str(tmp_path), "USERPROFILE": str(tmp_path),
        "ANTHROPIC_API_KEY": "sk-drift", "ANTHROPIC_API_KEY_KAPITAL": "sk-kapital", "OPENAI_API_KEY": "sk-openai",
        "ANTHROPIC_API_KEY_UTVECKLING": KEY, "DATABASE_URL": "postgresql://lakebase/drift",
        "DEVELOPMENT_GITHUB_TOKEN": "gh-las", "CLAUDE_CODE_OAUTH_TOKEN": "oauth-drift",
        "DEVELOPMENT_CLAUDE_CONFIG_DIR": str(profile), "DEVELOPMENT_CLAUDE_EXECUTABLE": str(claude),
        **extra,
    }


def task(summary="Pris 1000, rabatt 200: väntade 800, fick [(1200,)]."):
    return CodingTask(case_id=UUID(int=1), goal=DRAFT.need, acceptance=DRAFT.acceptance, base_commit="abc",
                      files={FILE: SOURCE}, feedback=Evidence(passed=False, summary=summary))


def envelope(proposal, cost=0.05, **fields):
    return json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "",
                       "structured_output": proposal.model_dump(), "total_cost_usd": cost,
                       "modelUsage": {"claude-sonnet-syntetisk": {"inputTokens": 10}}, **fields})


# --- Valet: inget standardvärde, flaggor åsidosätter .env --------------------------------------

def test_choice_requires_coder_and_auth_without_defaults():
    with pytest.raises(CoderConfigError, match="DEVELOPMENT_CODER"):
        choice_from({})
    with pytest.raises(CoderConfigError, match="DEVELOPMENT_CODER_AUTH"):
        choice_from({"DEVELOPMENT_CODER": "claude"})
    with pytest.raises(CoderConfigError):
        choice_from({"DEVELOPMENT_CODER": "scripted", "DEVELOPMENT_CODER_AUTH": "subscription"})
    choice = choice_from({"DEVELOPMENT_CODER": "codex", "DEVELOPMENT_CODER_AUTH": "api_key"},
                         coder="claude", auth="subscription")
    assert choice == CoderChoice("claude", "subscription", 1.0)
    assert choice.label == "Claude · licens · tak 1.00 USD per ärende"


@pytest.mark.parametrize("budget", ["0", "-1", "11", "nan", "inf", "en dollar"])
def test_budget_must_be_positive_and_capped(budget):
    with pytest.raises(CoderConfigError):
        choice_from({"DEVELOPMENT_CODER": "claude", "DEVELOPMENT_CODER_AUTH": "subscription",
                     "DEVELOPMENT_CASE_BUDGET_USD": budget})
    assert choice_from({"DEVELOPMENT_CODER": "claude", "DEVELOPMENT_CODER_AUTH": "subscription",
                        "DEVELOPMENT_CASE_BUDGET_USD": "2.5"}).budget_usd == 2.5


# --- Miljön styr betalvägen --------------------------------------------------------------------

def test_subscription_env_never_contains_a_provider_key(tmp_path):
    env = isolated_env(CoderChoice("claude", "subscription"), environment(tmp_path))
    assert env["CLAUDE_CONFIG_DIR"] == str(tmp_path / "profil")
    assert not any(name for name in env if "KEY" in name or "TOKEN" in name or "DATABASE" in name)
    assert set(env) <= {"SystemRoot", "PATH", "TEMP", "USERPROFILE", "CLAUDE_CONFIG_DIR"}


def test_subscription_requires_a_logged_in_profile(tmp_path):
    environ = environment(tmp_path, DEVELOPMENT_CLAUDE_CONFIG_DIR=str(tmp_path / "saknas"))
    with pytest.raises(CoderConfigError, match="claude auth login"):
        isolated_env(CoderChoice("claude", "subscription"), environ)


def test_api_key_uses_only_the_development_key(tmp_path):
    env = isolated_env(CoderChoice("claude", "api_key"), environment(tmp_path))
    assert env["ANTHROPIC_API_KEY"] == KEY
    assert [name for name in env if "KEY" in name or "TOKEN" in name] == ["ANTHROPIC_API_KEY"]
    codex = isolated_env(CoderChoice("codex", "api_key"),
                         environment(tmp_path, OPENAI_API_KEY_UTVECKLING="sk-openai-utveckling"))
    assert codex["OPENAI_API_KEY"] == codex["CODEX_API_KEY"] == "sk-openai-utveckling"
    assert "ANTHROPIC_API_KEY" not in codex


def test_api_key_never_falls_back_to_the_licence(tmp_path):
    environ = environment(tmp_path)
    del environ["ANTHROPIC_API_KEY_UTVECKLING"]
    with pytest.raises(CoderConfigError, match="faller aldrig tillbaka"):
        isolated_env(CoderChoice("claude", "api_key"), environ)


def test_subscription_requires_the_operator_to_start_the_run(tmp_path):
    environ = environment(tmp_path)
    with pytest.raises(CoderConfigError, match="operatören själv"):
        build_coder(CoderChoice("claude", "subscription"), environ, started_by_operator=False)
    assert isinstance(build_coder(CoderChoice("claude", "api_key"), environ, started_by_operator=False), ClaudeCli)
    assert isinstance(build_coder(CoderChoice("claude", "subscription"), environ, started_by_operator=True), ClaudeCli)


def test_executable_must_be_found(tmp_path):
    environ = environment(tmp_path, DEVELOPMENT_CLAUDE_EXECUTABLE="", PATH=str(tmp_path / "tom"))
    with pytest.raises(CoderConfigError, match="DEVELOPMENT_CLAUDE_EXECUTABLE"):
        build_coder(CoderChoice("claude", "subscription"), environ, started_by_operator=True)
    codex = tmp_path / "codex.exe"
    codex.write_text("", encoding="utf-8")
    environ = environment(tmp_path, DEVELOPMENT_CODEX_EXECUTABLE=str(codex), DEVELOPMENT_CODEX_HOME=str(tmp_path))
    assert isinstance(build_coder(CoderChoice("codex", "subscription"), environ, started_by_operator=True), CodexCli)


def test_preview_environment_keys_reach_the_coder(tmp_path):
    """I förhandsmiljön är utvecklingsnyckeln den egna FORHANDSMILJO_-nyckeln (AP9)."""
    from utils.preview_environment import seal_environment

    environ = environment(tmp_path, SERVICES_TEST_POSTGRES_URL="postgresql://svc_test/test",
                          FORHANDSMILJO_ANTHROPIC_API_KEY_UTVECKLING="sk-forhand")
    seal_environment(environ)
    assert isolated_env(CoderChoice("claude", "api_key"), environ)["ANTHROPIC_API_KEY"] == "sk-forhand"


# --- Anropet: inga verktyg, ingen session, kostnadstak per anrop ------------------------------

def test_command_has_no_tools_sessions_or_mcp(tmp_path):
    coder = ClaudeCli(tmp_path / "claude.exe", isolated_env={}, auth="subscription", budget_usd=1.0)
    args = coder.command(0.75)
    assert args[1:4] == ["-p", "--output-format", "json"]
    assert args[args.index("--tools") + 1] == ""
    assert {"--no-session-persistence", "--strict-mcp-config"} <= set(args)
    assert json.loads(args[args.index("--mcp-config") + 1]) == {"mcpServers": {}}
    assert args[args.index("--max-budget-usd") + 1] == "0.7500"
    assert json.loads(args[args.index("--json-schema") + 1])["required"] == ["plan", "path", "before", "after"]
    assert "--bare" not in args
    keyed = ClaudeCli(tmp_path / "claude.exe", isolated_env={}, auth="api_key", budget_usd=1.0, model="sonnet")
    assert keyed.command(1.0)[1] == "--bare" and keyed.command(1.0)[-2:] == ["--model", "sonnet"]
    with pytest.raises(ValueError):
        ClaudeCli(tmp_path / "claude.exe", isolated_env={}, auth="subscription", budget_usd=0)
    with pytest.raises(ValueError):
        ClaudeCli(Path("claude"), isolated_env={}, auth="subscription", budget_usd=1)


def fake_cli(monkeypatch, *outputs):
    calls = []

    def local_cli(args, *, input, cwd, env, timeout, **kwargs):
        calls.append({"args": args, "env": env, "input": input})
        output = outputs[len(calls) - 1]
        if callable(output):
            output = output(CodingTask.model_validate_json(input.split("\n\n", 1)[1]), cwd, timeout)
        code, stdout = output if isinstance(output, tuple) else (0, output)
        return CompletedProcess(args, code, stdout, "")

    monkeypatch.setattr(development_claude, "run", local_cli)
    return calls


def scripted(cost):
    return lambda task, cwd, timeout: envelope(ScriptedCoder().propose(task, cwd, timeout), cost=cost)


def test_invalid_envelopes_are_blocked_and_still_counted(tmp_path, monkeypatch):
    proposal = ScriptedCoder().propose(task(), tmp_path, 10)
    fake_cli(monkeypatch, envelope(proposal, is_error=True, cost=0.2), (1, envelope(proposal)),
             envelope(proposal, cost=None))
    coder = ClaudeCli(tmp_path / "claude.exe", isolated_env={}, auth="subscription", budget_usd=1.0)
    for _ in range(2):
        with pytest.raises(CodingError):
            coder.propose(task(), tmp_path, 10)
    assert coder.propose(task(), tmp_path, 10) == proposal
    assert coder.usage.calls == 3 and coder.usage.cost_usd == pytest.approx(0.25)
    assert coder.usage.unknown_calls == 1 and coder.usage.reserved_usd == pytest.approx(0.75)
    assert coder.last_cost_record.basis == "unknown"
    with pytest.raises(CodingError, match="Kostnadstaket"):
        coder.propose(task(), tmp_path, 10)


@pytest.mark.parametrize("failure", ["timeout", "invalid"])
def test_cli_lost_response_retains_unknown_reservation(tmp_path, monkeypatch, failure):
    def broken(args, **kwargs):
        if failure == "timeout":
            raise TimeoutExpired(args, 1)
        return CompletedProcess(args, 1, "inte json", "")

    monkeypatch.setattr(development_claude, "run", broken)
    coder = ClaudeCli(tmp_path / "claude.exe", isolated_env={}, auth="api_key", budget_usd=1)
    with pytest.raises((TimeoutExpired, CodingError)):
        coder.propose(task(), tmp_path, 1)
    assert coder.usage.calls == 1 and coder.usage.unknown_calls == 1
    assert coder.usage.reserved_usd == 1 and coder.usage.cost_usd == 0
    assert coder.last_cost_record.amount is None


def test_codex_event_stream_records_tokens_and_unknown_cost(tmp_path, monkeypatch):
    proposal = ScriptedCoder().propose(task(), tmp_path, 10)
    events = [
        {"type": "item.completed", "item": {"type": "agent_message", "text": proposal.model_dump_json()}},
        {"type": "turn.completed", "usage": {"input_tokens": 100, "cached_input_tokens": 40,
                                               "output_tokens": 20, "reasoning_output_tokens": 5}},
    ]
    def local_cli(args, **kwargs):
        assert "--json" in args
        return CompletedProcess(args, 0, "\n".join(map(json.dumps, events)), "")

    monkeypatch.setattr(development_codex, "run", local_cli)
    coder = CodexCli(tmp_path / "codex.exe", isolated_env={}, auth="api_key", budget_usd=1)
    assert coder.propose(task(), tmp_path, 10) == proposal
    assert coder.last_cost_record.basis == "unknown" and coder.usage.unknown_calls == 1
    assert coder.last_cost_record.usage["cached_input_tokens"] == 40
    assert coder.last_cost_record.usage["reasoning_tokens"] == 5
    assert coder.last_cost_record.billing_route == "api"


def test_claude_run_records_usage_and_keeps_keys_out(settings, tmp_path, monkeypatch):
    app = create_app(settings=settings)
    app.state.development_runs = tmp_path / "runs"
    store = app.state.change_requests
    calls = fake_cli(monkeypatch, scripted(0.12), scripted(0.08))
    environ = environment(tmp_path)
    coder = build_coder(CoderChoice("claude", "api_key", 1.0), environ, started_by_operator=False)
    with client_for(app) as client:
        login(client)
        case_id, detail = new_case(client)
        scope = demo_scope(case_id)
        result = run_development_case(store, scope, case_id, coder=coder, files={FILE: SOURCE},
                                      verify=verify_quote, directory=tmp_path / "runs")
        assert result.outcome == "tests_passed"
        assert result.coder == CoderUsage(provider="claude", auth="api_key", model="claude-sonnet-syntetisk",
                                          calls=2, cost_usd=0.2, budget_usd=1.0, estimated=True)
        # Andra anropet fick bara det som återstod av taket.
        budgets = [call["args"][call["args"].index("--max-budget-usd") + 1] for call in calls]
        assert budgets == ["1.0000", "0.8800"]
        assert all(call["env"]["ANTHROPIC_API_KEY"] == KEY and "DATABASE_URL" not in call["env"] for call in calls)

        trace, _ = read_journal(tmp_path / "runs" / f"{scope.run_id}.jsonl")
        usage = [event for event in trace if event["type"] == "development_coder_usage"]
        assert [event["cost_usd"] for event in usage] == [0.12, 0.2] and usage[-1]["auth"] == "api_key"
        attempts = [normalize_cli_event(event) for event in trace if event["type"] == "development_coder_attempt"]
        assert len(attempts) == 2 and attempts[0].attempt_id != attempts[1].attempt_id
        assert [str(a.amount) for a in attempts] == ["0.12", "0.08"]
        assert all(a.basis == "price_estimate" and a.run_id == str(scope.run_id) for a in attempts)
        stored = (tmp_path / "runs" / str(scope.run_id) / "result.json").read_text(encoding="utf-8")
        journal = (tmp_path / "runs" / f"{scope.run_id}.jsonl").read_text(encoding="utf-8")
        for secret in (KEY, "sk-drift", "oauth-drift", "gh-las"):
            assert secret not in stored and secret not in journal
        assert CodingResult.model_validate_json(stored).coder == result.coder

        page = client.get(detail)
        assert page.context["coder_usage"] == result.coder
        assert "Kodare · Claude med API-nyckel · claude-sonnet-syntetisk · 2 anrop · prisuppskattning 0.2000 USD" in page.text


def test_budget_stops_the_case_before_a_new_call(settings, tmp_path, monkeypatch):
    app = create_app(settings=settings)
    store = app.state.change_requests
    calls = fake_cli(monkeypatch, scripted(0.5), scripted(0.5))
    coder = ClaudeCli(tmp_path / "claude.exe", isolated_env={}, auth="subscription", budget_usd=0.5)
    with client_for(app) as client:
        login(client)
        case_id, _ = new_case(client)
        result = run_development_case(store, demo_scope(case_id), case_id, coder=coder, files={FILE: SOURCE},
                                      verify=verify_quote, directory=tmp_path)
    assert len(calls) == 1 and result.outcome == "blocked"
    assert result.coder.cost_usd == 0.5 and result.coder.estimated


# --- Demoskriptet kör vald kodare, aldrig den skriptade -----------------------------------------

def test_demo_script_refuses_without_a_choice(monkeypatch, capsys):
    monkeypatch.setattr(demo_script, "load_dotenv", lambda: None)
    for name in ("DEVELOPMENT_CODER", "DEVELOPMENT_CODER_AUTH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("sys.argv", ["run_development_case.py", "--operator-id", "karl"])
    with pytest.raises(SystemExit) as stopped:
        demo_script.main()
    assert stopped.value.code == 2 and "DEVELOPMENT_CODER" in capsys.readouterr().err
    assert not hasattr(demo_script, "ScriptedCoder")


def test_demo_script_keeps_release_in_demo_and_seals_the_preview(monkeypatch, capsys):
    """--db svc_test registrerar i förhandsmiljöns kopia: förseglad miljö, aldrig driftens databas."""
    monkeypatch.setattr(demo_script, "load_dotenv", lambda: None)
    monkeypatch.setattr("sys.argv", ["run_development_case.py", "--db", "svc_test", "--prepare-release"])
    with pytest.raises(SystemExit) as stopped:
        demo_script.main()
    assert stopped.value.code == 2 and "bara i demo" in capsys.readouterr().err
    drift = "postgresql://drift:x@drift.example/bolaget"
    monkeypatch.setenv("DATABASE_URL", drift)
    monkeypatch.setenv("SERVICES_TEST_POSTGRES_URL", drift.replace("drift:x", "prov:y"))
    monkeypatch.setattr("sys.argv", ["run_development_case.py", "--db", "svc_test",
                                     "--coder", "claude", "--auth", "subscription"])
    with pytest.raises(SystemExit) as stopped:
        demo_script.main()
    assert stopped.value.code == 2 and "(drift)" in capsys.readouterr().err
