"""Paket D steg 4 från verifierad webbväg till harness, domän och mänskligt beslut."""

import json
from dataclasses import replace
from decimal import Decimal
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from agents.capital_assignment import CapitalAssignment
from agents.ecosystem import Ecosystem
from agents.errors import RunRequestError
from agents.gateways import Gateways
from agents.gateways.common import GatewayError
from agents.gateways.tools import GATEWAY_TOOLS
from agents.journal import read_journal
from agents.profile import compile_profile
from agents.run import RunRequest
from agents.skills import SkillRegistry
from ai import AIClient, AIConfig
from ai.tracing import MemoryTraceSink
from ai.providers.fake import FakeProvider, text_result, tool_call_result
from capital.agent_tools import ANALYZE, DELEGATE, LEAD, MARKET, PORTFOLIO, POSITION, SPECIALIST, THESIS, CapitalAgentTools
from capital.gateway import ReadRequest
from capital.orders import CapitalOrders, OrderDecision, OrderRequest
from capital.report_case import ATLAS_ASSUMPTIONS, ATLAS_FIXTURE, ATLAS_QUESTION, ATLAS_SCOPE, atlas_access
from capital.workspace import Position, Review, Thesis
from services import Actor, AccessDeniedError, ConflictError, ServiceLayer
from web.app import create_app
from web.config import WebSettings
from web.routes.capital import workspace_path

OPERATOR = atlas_access("karl", "operator")
ANALYST = atlas_access("karl", "analyst")
MANAGER = atlas_access("karl", "portfolio_manager")
SOURCE_OWNER = atlas_access("karl", "source_owner")
SYNTHETIC_THESIS = Thesis(observation="Provrapportens utsikter är oförändrade. Se provtabellen.",
                         thesis="Kassaflödet håller i rapportprovet.", counterargument="Produktmixen kan försämras.",
                         trigger="Pröva kassaflödet igen vid nästa rapport.")
ROOT = "/team/kapital"
ORIGIN = {"Origin": "https://testserver"}
PASSWORD = "lokalt-testlösenord"


def scripted(*steps):
    fake = FakeProvider(steps)
    config = AIConfig.from_dict({
        "providers": {"alpha": {"type": "fake", "api_key_env": "ALPHA_KEY"}},
        "models": {"alpha:small": {"price": {"input": 10.0, "output": 20.0},
                                   "capabilities": {"tools": True, "structured_output": True}}},
        "roles": {"standard": {"model": "alpha:small"}, "deep": {"model": "alpha:small"}},
    })
    return fake, AIClient(config, sink=MemoryTraceSink(), provider_overrides={"alpha": fake}, environ={})


def call(name, data=None, reason=None, *, ident=None):
    return tool_call_result(name, {"data": data or {}, "reason": reason}, call_id=ident or uuid4().hex)


def output(request, name):
    calls = {call.id for message in request.messages for call in message.tool_calls if call.name == name}
    return next(
        json.loads(result.content)["output"]
        for message in reversed(request.messages) for result in message.tool_results if result.call_id in calls
    )


def answer(ref=None, *, prepared=True):
    return text_result(json.dumps({
        "status": "prepared" if prepared else "needs_human", "summary": "Beredningen återlämnas.",
        "draft_ref": ref,
    }))


def save_thesis(request):
    reference = output(request, ANALYZE)["data"]["reference"]
    return call(THESIS, SYNTHETIC_THESIS.model_dump() | {"analysis_version": reference["analysis_version"]},
                "Spara specialistens analysutkast.")


def save_position(request):
    evidence = output(request, PORTFOLIO)["data"]["report_analysis"]
    return call(POSITION, {
        "analysis_id": evidence["id"], "action": "watch",
        "reason": "Genomlysningen i rapportfallet är otillräcklig. Pröva bara målvikterna i den syntetiska portföljen.",
        "follow_up": "Följ ny genomlysning och kassaflödet.", "follow_up_on": "2027-01-30",
        "order": {"day": "2026-10-26", "mode": "rebalance", "reason": "Pröva syntetiska målvikter."},
    }, "Spara teamledarens utkast.")


def handoff(name, *, prepared=True):
    return lambda request: answer(output(request, name)["draft_ref"], prepared=prepared)


def publish_synthetic(workspace):
    """Separat provversion. Rapporter och identitetskällor med mänsklig källrätt ersätts."""
    data = json.loads(ATLAS_FIXTURE.read_text(encoding="utf-8"))
    data["supersedes"] = workspace.source_head(OPERATOR).version_id
    data["correction_reason"] = "Syntetisk verifieringsversion för agentkontraktet."
    data["effective_at"] = "2026-10-22T12:01:00+02:00"
    data["exposures"] = []
    data["sources"] = {key: value for key, value in data["sources"].items() if value["origin"] == "synthetic"}
    for instrument in data["instruments"].values():
        instrument["source"] = "synthetic-market"
    for index, report in enumerate(data["reports"]):
        report.update(
            source="synthetic-market", locator="Syntetisk provtabell", outlook="Oförändrade provutsikter.",
            tone_evidence="Syntetisk rapportkommentar.", operating_profit_msek=str(100 + index * 10),
            prior_year_operating_profit_msek="90", operating_cash_flow_msek=str(90 + index * 10),
            prior_year_operating_cash_flow_msek="80", quarterly_eps_sek="2.00",
        )
    return workspace.publish(json.dumps(data).encode(), SOURCE_OWNER)


def setup(tmp_path, ai, *, synthetic=True):
    assignment = CapitalAssignment(tmp_path / "demo.capital.db", ServiceLayer(), ai_factory=lambda: ai)
    workspace = assignment.workspace
    workspace.seed(SOURCE_OWNER)
    if synthetic:
        publish_synthetic(workspace)
    item = workspace.start(ATLAS_QUESTION, ANALYST)
    return assignment, item, assignment.claim(item.id, item.revision, OPERATOR)


def test_samma_berakningar_skiljda_profiler_och_manskligt_orderbeslut(tmp_path):
    fake, ai = scripted(
        call(DELEGATE), call(MARKET), call(ANALYZE), save_thesis, handoff(THESIS),
        call(DELEGATE), call(PORTFOLIO), save_position, handoff(POSITION),
    )
    assignment, item, run_id = setup(tmp_path, ai)
    assignment.process(item.id, run_id, OPERATOR)
    workspace = assignment.workspace
    item = workspace.open(item.id, OPERATOR)
    assert item.agent_run.details["state"] == "ready", item.agent_run.details
    assert item.analysis.actor_id == SPECIALIST and item.agent_position.actor_id == LEAD
    reference, numbers = workspace.preview(workspace.current_request(OPERATOR), ATLAS_ASSUMPTIONS, OPERATOR)
    actual = output(fake.requests[3], ANALYZE)["data"]
    assert actual["reference"] == reference.model_dump(mode="json")
    for key in ("operating_profit_change_msek", "operating_cash_flow_change_msek", "forward_pe_base",
                "forward_pe_downside", "net_return", "comparison_return"):
        assert Decimal(actual["metrics"][key]) == numbers[key]
    assert (numbers["forward_pe_base"], numbers["forward_pe_downside"]) == (Decimal("30.33"), Decimal("36.40"))
    assert {tool.name for tool in fake.requests[0].tools} == {DELEGATE, MARKET, PORTFOLIO, POSITION}
    assert {tool.name for tool in fake.requests[1].tools} == {MARKET, ANALYZE, THESIS}
    parent, _ = read_journal(workspace.journal_dir / f"{run_id}.jsonl")
    child, _ = read_journal(workspace.journal_dir / f"{item.analysis.details['run_id']}.jsonl")
    assert child[0]["parent_run_id"] == child[0]["root_run_id"] == run_id
    assert sum(row["type"] == "delegation_started" for row in parent) == 1
    assert any(row["type"] == "delegation_returned" and row["reused"] for row in parent)
    assert parent[-1]["delegation"]["root_usage"]["cost_usd"] == pytest.approx(
        parent[-1]["usage"]["cost_usd"] + child[-1]["usage"]["cost_usd"]
    )
    assert not assignment.orders.view(OPERATOR)["groups"]

    position = Position.model_validate({key: item.agent_position.details[key] for key in Position.model_fields})
    proposal = workspace.propose(item.id, item.revision, item.analysis.checksum, position, MANAGER)
    workspace.review(item.id, proposal.checksum, proposal.checksum, Review(outcome="approved", note="Granskat."), OPERATOR)
    draft = item.agent_position.details["order"]
    order = assignment.orders.propose(OrderRequest(request_id=uuid4().hex, work_id=item.id, **draft["request"]), MANAGER)
    assert order.contents["terms"] == draft["terms"]
    assert order.contents["projection"] == draft["projection"]
    decision = assignment.orders.decide(OrderDecision(proposal_id=order.checksum, outcome="approved", note="Granskat."),
                                        OPERATOR)
    assert decision.actor_id == OPERATOR.actor_id


def test_vantan_efter_utkast_bevarar_berakning_kallor_och_spar_vid_overtagande(tmp_path):
    _, ai = scripted(call(DELEGATE), call(ANALYZE), save_thesis, handoff(THESIS, prepared=False))
    assignment, item, run_id = setup(tmp_path, ai)
    assignment.process(item.id, run_id, OPERATOR)
    workspace = CapitalOrders(tmp_path / "demo.capital.db").workspace
    waiting = workspace.open(item.id, OPERATOR)
    assert waiting.agent_run.details["state"] == "needs_human"
    assert waiting.analysis.details["thesis"] == SYNTHETIC_THESIS.model_dump()
    _, reference, values = workspace.evidence(item.id, waiting.analysis.checksum, OPERATOR)
    assert reference.request.version_id == waiting.events[0].basis
    assert values["forward_pe_base"] == Decimal("30.33")
    trace = (workspace.journal_dir / f"{run_id}.jsonl").read_bytes()
    with pytest.raises(ConflictError, match="Ta över"):
        workspace.save_analysis(item.id, waiting.revision, reference.request, reference.assumptions, SYNTHETIC_THESIS, ANALYST)
    with pytest.raises(AccessDeniedError):
        workspace.takeover(item.id, waiting.revision, ANALYST)
    taken = workspace.takeover(item.id, waiting.revision, OPERATOR)
    updated = workspace.save_analysis(item.id, taken.checksum, reference.request,
                                      reference.assumptions, SYNTHETIC_THESIS, ANALYST)
    assert updated.actor_id == OPERATOR.actor_id
    assert workspace.open(item.id, OPERATOR).events[:len(waiting.events)] == waiting.events
    assert (workspace.journal_dir / f"{run_id}.jsonl").read_bytes() == trace
    assignment.process(item.id, run_id, OPERATOR)
    assert workspace.open(item.id, OPERATOR).revision == updated.checksum


def test_resursbyte_och_direkt_specialistbestallning_stoppas(tmp_path):
    fake, ai = scripted(call(DELEGATE, {"source_version": "0" * 64}))
    assignment, item, run_id = setup(tmp_path, ai)
    attempt = assignment.workspace.open(item.id, OPERATOR).agent_run
    source = ReadRequest.model_validate(attempt.details["request"])
    gateways = Gateways(capital=CapitalAgentTools(assignment.orders, item.id, OPERATOR.actor_id, run_id, source))
    with pytest.raises(GatewayError) as denied:
        GATEWAY_TOOLS[PORTFOLIO].invoke(gateways.context("kapital", "other", agent=SPECIALIST, parent_run_id=run_id), {})
    assert denied.value.security
    with pytest.raises(GatewayError):
        GATEWAY_TOOLS[MARKET].invoke(gateways.context("kapital", "other", agent=LEAD), {})
    lead = replace(atlas_access(LEAD, "portfolio_pod"), actor_type="agent", uses=frozenset({"model"}))
    with pytest.raises(AccessDeniedError):
        assignment.workspace.gateway.read(source, lead, use="model")
    eco = Ecosystem.load()
    with pytest.raises(RunRequestError):
        compile_profile(eco, SkillRegistry.build(eco, assignment.service.registry), assignment.service,
                        request=RunRequest(task_id="test", target_team="kapital", agent=SPECIALIST, goal="Direkt"))
    assignment.process(item.id, run_id, OPERATOR)
    result = assignment.workspace.open(item.id, OPERATOR)
    assert result.agent_run.details["state"] == "blocked" and result.analysis is None and len(fake.requests) == 1


def test_omstart_efter_avbrott_kraver_aktivt_overtagande(tmp_path):
    fake, ai = scripted()
    assignment, item, run_id = setup(tmp_path, ai)
    workspace = assignment.workspace
    workspace.start_agent_worker(item.id, OPERATOR, run_id)
    claimed = workspace.open(item.id, OPERATOR)
    reopened = CapitalAssignment(tmp_path / "demo.capital.db", ServiceLayer(), ai_factory=lambda: ai)
    reopened.process(item.id, run_id, OPERATOR)
    assert not fake.requests
    assert reopened.workspace.open(item.id, OPERATOR) == claimed
    taken = reopened.workspace.takeover(item.id, claimed.revision, OPERATOR)
    workspace.finish_agent(item.id, OPERATOR, run_id, state="ready", message="Ett försenat svar.")
    assert workspace.open(item.id, OPERATOR).revision == taken.checksum
    with pytest.raises(ConflictError):
        workspace.agent_item(item.id, OPERATOR.actor_id, run_id)


def test_budgetstopp_bevarar_sparad_tes(tmp_path):
    exhausted = text_result(answer(prepared=False).text, output_tokens=20000)
    _, ai = scripted(call(DELEGATE), call(ANALYZE), save_thesis, exhausted, answer(prepared=False))
    assignment, item, run_id = setup(tmp_path, ai)
    assignment.process(item.id, run_id, OPERATOR)
    workspace = assignment.workspace
    item = workspace.open(item.id, OPERATOR)
    assert item.agent_run.details["state"] == "needs_human"
    assert item.analysis.details["thesis"] == SYNTHETIC_THESIS.model_dump()
    trace, _ = read_journal(workspace.journal_dir / f"{item.analysis.details['run_id']}.jsonl")
    assert trace[-1]["status"] == "limit_reached"


def test_webben_later_operatorn_ta_over_originalkallorna_utan_modelloverforing(tmp_path, monkeypatch):
    def blocked(request):
        data = output(request, ANALYZE)["data"]
        assert data["status"] == "market_only"
        assert "Rapportanalysen kräver källor som får användas av modellen" in data["reason"]
        assert "8728" not in str(data) and "atlas-q3" not in str(data)
        return answer(prepared=False)

    fake, ai = scripted(call(DELEGATE), call(ANALYZE), blocked)
    monkeypatch.setattr("web.routes.capital.CapitalAssignment",
                        lambda path, service: CapitalAssignment(path, service, ai_factory=lambda: ai))
    password_hash = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(PASSWORD)
    settings = WebSettings(demo_path=tmp_path / "demo.db", allowed_hosts=("testserver",), portal_login=True,
                           operator_password_hash=password_hash, handler_password_hash=password_hash)
    with TestClient(create_app(service=ServiceLayer(), settings=settings), base_url="https://testserver") as client:
        assert client.get(ROOT + "/uppdrag/okand", follow_redirects=False).status_code == 303
        login = client.get("/logga-in")
        response = client.post("/logga-in", headers=ORIGIN, follow_redirects=False, data={
            "username": "karl", "password": PASSWORD, "csrf_token": login.context["session_csrf"],
        })
        assert response.status_code == 303
        board = client.get(ROOT)
        work = client.post(ROOT + "/uppdrag", headers=ORIGIN, follow_redirects=False, data={
            "csrf_token": board.context["operator_csrf"], "request_id": board.context["report_request_id"],
        })
        path = work.headers["location"]

        def action(name, **fields):
            page = client.get(path)
            return client.post(path + "/" + name, headers=ORIGIN, follow_redirects=False, data={
                "csrf_token": page.context["operator_csrf"], "revision": page.context["item"].revision, **fields,
            })

        assert action("agent").status_code == 303
        waiting = client.get(path)
        assert "Väntar på operatören" in waiting.text and "Aktieanalytikeragent" in waiting.text
        assert "Körspår" in waiting.text
        assert len(fake.requests) == 3
        assert action("ta-over").status_code == 303
        board = client.get(path)
        assert "har tagit över uppdraget" in board.text and "calculate_equity_analysis" in board.text
        archived = CapitalOrders(workspace_path(settings.demo_path)).workspace.open(board.context["item"].id, OPERATOR)
        assert archived.events[0].basis == board.context["report_view"].version.version_id
        assert board.context["metrics"]["forward_pe_base"] == Decimal("30.33")
        for key in ("forward_pe_base", "forward_pe_downside", "net_return", "comparison_return"):
            assert Decimal(output(fake.requests[2], ANALYZE)["data"]["metrics"][key]) == board.context["metrics"][key]

COMPANY_OPERATOR = Actor.human("karl")
COMPANY_URL = "/central/fragor"


def company_tool(action, **data):
    return call("coordinate_company_work", {"action": action, **data}, "Samordna kapitaluppdraget")


def company_answer():
    return text_result(json.dumps({"status": "waiting", "summary": "Kapitalteamet bereder frågan.",
                                   "source_handles": [], "assignment_refs": []}))


@pytest.fixture
def demo(tmp_path):
    password_hash = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(PASSWORD)
    settings = WebSettings(demo_path=tmp_path / "demo.db", allowed_hosts=("testserver",),
                           operator_password_hash=password_hash)
    _, ai = scripted()
    app = create_app(settings=settings, company_ai=ai)
    with TestClient(app, base_url="https://testserver", follow_redirects=False) as web:
        login = web.get("/logga-in")
        assert web.post("/logga-in", headers=ORIGIN, data={
            "username": "karl", "password": PASSWORD, "csrf_token": login.context["session_csrf"],
        }).status_code == 303
        yield CompanyDemo(web, app.state.company_missions)


class CompanyDemo:
    def __init__(self, web, pilot):
        self.web = web
        self.pilot = pilot

    @property
    def session_csrf(self):
        return self.web.get(COMPANY_URL).context["operator_csrf"]

    @property
    def row(self):
        return self.pilot.store.get(self.url.rsplit("/", 1)[-1], COMPANY_OPERATOR)

    @property
    def state(self):
        return self.row["state"]

    def start(self, goal):
        response = self.web.post(COMPANY_URL, headers=ORIGIN, data={
            "goal": goal, "key": uuid4().hex, "csrf_token": self.session_csrf,
        })
        assert response.status_code == 303
        self.url = response.headers["location"]

    def action(self, action):
        assert self.web.post(f"{self.url}/{action}", headers=ORIGIN, data={
            "revision": self.row["revision"], "csrf_token": self.session_csrf,
        }).status_code == 303

    def process(self, *steps):
        _, self.pilot.ai = scripted(*steps)
        self.action("kor")


def test_kapitaluppdrag_fran_centralen_matchar_direkt_bestallning(demo, monkeypatch):
    demo.start(ATLAS_QUESTION)
    capital = demo.pilot.capital.workspace(COMPANY_OPERATOR)
    publish_synthetic(capital)
    order_report = company_tool("order", target_team="kapital", key="rapport", source=ATLAS_SCOPE.case_id, goal=ATLAS_QUESTION)
    demo.process(company_tool("catalog"), order_report,
                 company_tool("order", target_team="kapital", key="rapport",
                              source=ATLAS_SCOPE.case_id, goal=ATLAS_QUESTION), company_answer())
    item = demo.state["assignments"]["rapport"]
    assert item["status"] == "queued"
    assert len(demo.state["assignments"]) == 1

    def model():
        return scripted(call(DELEGATE), call(ANALYZE), save_thesis, handoff("save_equity_draft"),
                        call(PORTFOLIO), save_position, handoff("save_portfolio_draft"))

    _, demo.pilot.ai = model()
    demo.action("kor")
    item = demo.state["assignments"]["rapport"]
    assert item["status"] == "completed", item
    receipt = item["result"]["receipt"]
    link = f"/team/kapital/uppdrag/{item['id']}"
    page = demo.web.get(demo.url)
    assert f'href="{link}"' in page.text
    assert receipt in page.text
    assert demo.web.get(link).status_code == 200
    start, *_ = read_journal(capital.journal_dir / f"{item['run']}.jsonl")[0]
    assert start["root_run_id"] == demo.state["root_run"]
    assert start["parent_run_id"] == item["ordered_by_run"]
    runs = read_journal(capital.journal_dir / f"{item['run']}.jsonl")[0]
    child_id = next(event["child_run_id"] for event in runs if event["type"] == "delegation_started")
    child = read_journal(capital.journal_dir / f"{child_id}.jsonl")[0][0]
    assert child["parent_run_id"] == item["run"] and child["depth"] == 2
    assert demo.state["runs"][-1]["usage"] == runs[-1]["delegation"]["root_usage"]

    _, ai = model()
    monkeypatch.setattr("web.routes.capital.CapitalAssignment",
                        lambda path, service: CapitalAssignment(path, service, ai_factory=lambda: ai))
    response = demo.web.post("/team/kapital/uppdrag", headers=ORIGIN, data={
        "csrf_token": demo.session_csrf, "question": ATLAS_QUESTION, "request_id": uuid4().hex,
    })
    direct = response.headers["location"]
    assert demo.web.post(f"{direct}/agent", headers=ORIGIN,
                         data={"csrf_token": demo.session_csrf, "revision": ""}).status_code == 303
    reader = OPERATOR
    left = capital.open(item["id"], reader)
    right = capital.open(direct.rsplit("/", 1)[-1], reader)
    assert left.analysis.details["reference"] == right.analysis.details["reference"]
    assert capital.evidence(left.id, left.analysis.checksum, reader)[2] == (
        capital.evidence(right.id, right.analysis.checksum, reader)[2]
    )
    for shown in ("30,33", "36,40"):
        assert shown in page.text and shown in demo.web.get(direct).text


def test_kapitalvantan_och_overtagande_syns_i_centralen(demo):
    demo.start(ATLAS_QUESTION)
    demo.process(company_tool("order", target_team="kapital", key="rapport", source=ATLAS_SCOPE.case_id,
                      goal=ATLAS_QUESTION), company_answer())
    fake, demo.pilot.ai = scripted(call(DELEGATE), call(ANALYZE), answer(prepared=False),
                                   answer(prepared=False))
    demo.action("kor")
    item = demo.state["assignments"]["rapport"]
    assert item["status"] == "needs_human", item
    assert "Väntar på operatören" in demo.web.get(demo.url).text
    capital = demo.pilot.capital.workspace(COMPANY_OPERATOR)
    reader = OPERATOR
    work = capital.open(item["id"], reader)
    assert work.analysis is None
    assert all("tone_evidence" not in repr(request.messages) for request in fake.requests)
    response = demo.web.post(f"/team/kapital/uppdrag/{work.id}/ta-over", headers=ORIGIN,
                             data={"csrf_token": demo.session_csrf, "revision": work.revision})
    assert response.status_code == 303
    assert "Övertaget" in demo.web.get(demo.url).text

def test_kapitalbeslut_kraver_ny_bestallning_efter_kallbyte(demo):
    demo.start(ATLAS_QUESTION)
    order = {"target_team": "kapital", "key": "rapport", "source": ATLAS_SCOPE.case_id, "goal": ATLAS_QUESTION}
    demo.process(company_tool("order", **order), company_answer())
    original = demo.state["assignments"]["rapport"]
    workspace = demo.pilot.capital.workspace(COMPANY_OPERATOR)
    version = publish_synthetic(workspace)

    fake, demo.pilot.ai = scripted()
    demo.action("kor")
    linked = demo.state["assignments"]["rapport"]
    assert linked["id"] == original["id"] and linked["status"] == "needs_information"
    assert not fake.requests
    page = demo.web.get(demo.url)
    assert "Ny källversion" in page.text and original["inputs"]["request"]["version_id"] in page.text
    assert f"/team/kapital/uppdrag/{linked['id']}" in page.text

    update = demo.web.post(f"{demo.url}/precisera", headers=ORIGIN, data={
        "csrf_token": demo.session_csrf, "revision": demo.row["revision"], "key": uuid4().hex,
        "goal": "Använd den korrigerade och låsta versionen av Atlas Copcos rapportunderlag.",
    })
    assert update.status_code == 303
    demo.process(company_tool("order", **(order | {"key": "rapport-v2"})), company_answer())
    new = demo.state["assignments"]["rapport-v2"]
    assert new["id"] != original["id"] and new["inputs"]["request"]["version_id"] == version.version_id


def test_centralen_nekar_direkt_specialist_och_kan_visa_oklart_utfall(demo, monkeypatch):
    demo.start(ATLAS_QUESTION)
    order = {"target_team": "kapital", "key": "rapport", "source": ATLAS_SCOPE.case_id, "goal": ATLAS_QUESTION}
    fake, demo.pilot.ai = scripted(company_tool("order", **(order | {"target_team": SPECIALIST})), company_answer())
    demo.action("kor")
    assert not demo.state["assignments"] and len(fake.requests) == 2

    demo.start(ATLAS_QUESTION)
    demo.process(company_tool("order", **order), company_answer())
    monkeypatch.setattr(CapitalAssignment, "process", lambda *args, **kwargs: None)
    demo.action("kor")
    item = demo.state["assignments"]["rapport"]
    assert item["status"] == "reconciliation_required"
    assert "Behöver avstämning" in demo.web.get(demo.url).text
    response = demo.web.post(f"{demo.url}/kor", headers=ORIGIN, data={
        "csrf_token": demo.session_csrf, "revision": demo.row["revision"],
    })
    assert response.status_code == 409
    work = demo.pilot.capital.workspace(COMPANY_OPERATOR).open(item["id"], OPERATOR)
    response = demo.web.post(f"/team/kapital/uppdrag/{work.id}/ta-over", headers=ORIGIN,
                             data={"csrf_token": demo.session_csrf, "revision": work.revision})
    assert response.status_code == 303
    assert "Övertaget" in demo.web.get(demo.url).text

def test_saknad_kapitalrapport_visas_utan_modellanrop(demo):
    demo.start(ATLAS_QUESTION)
    capital = demo.pilot.capital.workspace(COMPANY_OPERATOR)
    missing = json.loads(ATLAS_FIXTURE.read_bytes())
    missing.update(reports=[], effective_at="2026-10-22T12:02:00+02:00",
                   supersedes=capital.source_head(OPERATOR).version_id,
                   correction_reason="Prov för saknad rapport.")
    capital.publish(json.dumps(missing).encode(), SOURCE_OWNER)
    demo.process(company_tool("order", target_team="kapital", key="rapport",
                              source=ATLAS_SCOPE.case_id, goal=ATLAS_QUESTION), company_answer())
    fake, demo.pilot.ai = scripted()
    demo.action("kor")
    item = demo.state["assignments"]["rapport"]
    assert item["status"] == "needs_information" and not fake.requests
    page = demo.web.get(demo.url)
    assert "Bolagsrapporten är ännu otillgänglig" in page.text
    assert f"/team/kapital/uppdrag/{item['id']}" in page.text
