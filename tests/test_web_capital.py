"""Paket D steg 2: manuellt rapportarbete via verifierad Certa-session."""

import json
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from agents import capital_lakebase
from ai import AIClient, AIConfig
from ai.providers.fake import FakeProvider, text_result, tool_call_result
from ai.tracing import MemoryTraceSink
from capital import active_orders, monitoring
from capital.agent_tools import MARKET
from capital.approved_period import PERIOD_TOOL
from capital.dialogue_sources import READS, WATCH
from capital.lakebase_status import STATUS_TOOL, CapitalStatusUnavailable, read_status
from capital.model_portfolio import ACTIVE_INPUT, Company, DEFAULT_INPUT, ModelInput, TABLES, load_model, publish_opening, read_opening
from capital.report_case import ATLAS_FIXTURE, ATLAS_QUESTION, atlas_access
from capital.watch import CapitalWatch, WatchInput
from capital.workspace import CapitalWorkspace
from models import Base, Portfolio, PortfolioHolding, TeamConversation, TeamTurn, Trade
from services import AccessDeniedError, Actor, ConflictError, ServiceLayer
from services.db import session_factory_for
from utils.checksums import canonical_hash
from web import capital_research
from web.app import create_app
from web.config import WebSettings
from web.routes import capital_lakebase as lakebase_page
from web.routes.capital import workspace_path

ROOT = "/team/kapital"
DIALOGUE = ROOT + "/samtal"
ORIGIN = {"Origin": "https://testserver"}
PASSWORD = "lokalt-syntetiskt-testlosenord"
CAPITAL_USER = "provkapital"
MONTH_FIXTURE = ATLAS_FIXTURE.with_name("capital_month_2026_11.json")
MONTH_CHECKSUM = "889ae31f78978a513668d17e5ddfbcb3d02a658c79b393c814b3f79e22da056f"
THESIS = {
    "observation": "Organiska order steg i årstakt samtidigt som utsikterna var oförändrade.",
    "thesis": "Stark vakuumefterfrågan stöder basprognosen.",
    "counterargument": "Sekventiell ordervolym och marginal visar svagare stöd.",
    "trigger": "Ompröva vid försvagat kassaflöde eller smalare orderuppgång.",
}
POSITION = {
    "action": "hold", "reason": "Befintlig fondandel och otillräcklig genomlysning motiverar oförändrad vikt.",
    "follow_up": "Följ organisk orderingång och operativt kassaflöde vid nästa rapport.",
    "follow_up_on": "2027-01-30",
}


@pytest.fixture(scope="module")
def test_hash():
    return PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(PASSWORD)


@pytest.fixture
def config(tmp_path: Path, test_hash):
    return WebSettings(demo_path=tmp_path / "demo.db", allowed_hosts=("testserver",), portal_login=True,
                       operator_password_hash=test_hash, handler_password_hash=test_hash,
                       team_accounts=(("kapitalforvaltare", CAPITAL_USER, test_hash),))


def app(config):
    return create_app(service=ServiceLayer(), settings=config)


def login(client, username="karl"):
    form = client.get("/logga-in")
    response = client.post("/logga-in", headers=ORIGIN, follow_redirects=False, data={
        "username": username, "password": PASSWORD, "csrf_token": form.context["session_csrf"],
    })
    assert response.status_code == 303
    return response.headers["location"]


@pytest.fixture
def operator(config):
    with TestClient(app(config), base_url="https://testserver") as client:
        login(client)
        yield client


def start_work(client, question=None):
    board = client.get(ROOT)
    data = {"csrf_token": board.context["area_csrf"],
            "request_id": board.context["report_request_id" if question is None else "question_request_id"]}
    if question is not None:
        data["question"] = question
    response = client.post(ROOT + "/uppdrag", data=data, headers=ORIGIN, follow_redirects=False)
    assert response.status_code == 303, response.text
    return response.headers["Location"]


def submit_analysis(client, path, **changes):
    page = client.get(path)
    editor = page.context["editor"]
    data = {field: editor[field] for field in ("as_of", "price_day", "comparison", "start_day", "reason",
                                               "base_eps_next_12m_sek", "downside_eps_next_12m_sek")}
    data.update(THESIS)
    if not data["reason"]:
        data["reason"] = "Oförändrade utsikter trots högre organiska order i årstakt."
    data.update(version_id=page.context["latest"].version_id, revision=page.context["item"].revision,
                csrf_token=page.context["area_csrf"])
    data.update(changes)
    return client.post(path + "/analys", headers=ORIGIN, data=data, follow_redirects=False)


def submit_proposal(client, path, **changes):
    data = position_form(client, path) | changes
    return client.post(path + "/forslag", headers=ORIGIN, data=data, follow_redirects=False)


def position_form(client, path):
    context = client.get(path).context
    item = context["item"]
    return POSITION | {"revision": item.revision, "basis": item.analysis.checksum,
                       "csrf_token": context["operator_csrf"]}


def review_form(client, path, outcome="approved"):
    context = client.get(path).context
    item = context["item"]
    return {"revision": item.revision, "basis": item.proposal.checksum,
            "csrf_token": context["operator_csrf"], "outcome": outcome,
            "note": "Källreferens, tidigare prognos och avgränsning har granskats."}


def test_manual_report_to_review_survives_restart(operator, config):
    board = operator.get(ROOT)
    assert board.status_code == 200 and board.headers["cache-control"] == "no-store"
    assert "Starta från rapporten" in board.text and "Starta med en fråga" in board.text
    assert "1.58" not in board.text and "1,58" in board.text
    assert "Market development" in board.text and "30,33" in board.text
    assert board.context["forecast"].eps_sek == Decimal("5.80") and "5,80" in board.text
    assert "/team/kapital" in operator.get("/central").text
    path = start_work(operator)
    assert operator.get(path).context["item"].question == ATLAS_QUESTION
    assert submit_analysis(operator, path).status_code == 303
    saved = operator.get(path).context["item"].analysis

    with TestClient(app(config), base_url="https://testserver") as reopened:
        login(reopened)
        draft = reopened.get(path)
        assert draft.context["item"].analysis == saved
        assert draft.context["metrics"]["forward_pe_base"].to_eng_string() == "30.33"
        assert draft.context["metrics"]["comparison_return"].to_eng_string() == "0.01000000"
        assert "Ej verifierad" in draft.text and "10\u00a0000,00" in draft.text
        assert submit_proposal(reopened, path).status_code == 303
        assert "1 väntar på granskning" in reopened.get("/central").text
        data = review_form(reopened, path)
        assert reopened.post(path + "/granskning", headers=ORIGIN, data=data).status_code == 200
        assert reopened.post(path + "/granskning", headers=ORIGIN, data=data).status_code == 409
        approved = reopened.get(path).context["item"]
        analysis, proposal, review = approved.events
        assert proposal.basis == analysis.checksum and review.basis == proposal.checksum
        assert proposal.details["test_guideline"] == "SD-KAP-001 v0.1" and not proposal.details["placement_mandate"]
        assert analysis.details["prior_forecast"]["eps_sek"] == "5.80"
        assert [event.role for event in approved.events] == ["analyst", "portfolio_manager", "operator"]
        assert {event.actor_id for event in approved.events} == {"karl"}
        assert review.details["outcome"] == "approved"


def test_reconsider_compare_and_handle_negative_earnings(operator):
    path = start_work(operator, "På vilket sätt kan svagare efterfrågan ändra vår tes?")
    assert submit_analysis(operator, path).status_code == 303
    first = operator.get(path).context["item"].analysis
    assert submit_proposal(operator, path).status_code == 303
    assert operator.post(path + "/granskning", data=review_form(operator, path, "returned"),
                         headers=ORIGIN, follow_redirects=False).status_code == 303
    assert "Återremitterat" in operator.get(path).text
    rejected = submit_analysis(operator, path, base_eps_next_12m_sek="-1.00")
    assert rejected.status_code == 422 and "Motivera de ändrade" in rejected.text
    assert submit_analysis(operator, path, base_eps_next_12m_sek="-1.00", thesis="Ny prognos med negativ vinst.",
                           reason="Svaga order och ogynnsam mix.", downside_eps_next_12m_sek="-2.00").status_code == 303
    comparison = operator.get(path, params={"jamfor": first.checksum})
    assert "Olämpligt vid låg eller negativ vinst" in comparison.text
    assert "Jämför med vald analysversion" in comparison.text
    assert comparison.context["comparison"]["metrics"]["forward_pe_base"].to_eng_string() == "30.33"
    assert comparison.context["selected"]["event"].checksum != first.checksum
    assert comparison.context["selected"]["reference"].analysis_version != first.basis
    assert submit_proposal(operator, path, action="watch").status_code == 303
    assert operator.get(path).context["item"].proposal.details["action"] == "watch"


def test_source_correction_blocks_pending_review_and_keeps_old_analysis(operator):
    path = start_work(operator)
    assert submit_analysis(operator, path).status_code == 303
    assert submit_proposal(operator, path).status_code == 303
    old_approval = review_form(operator, path)
    page = operator.get(path)
    old = page.context["item"].analysis
    old_source = page.context["latest"].version_id

    data = json.loads(ATLAS_FIXTURE.read_bytes())
    effective_at = "2026-10-22T20:30:00+02:00"
    data.update(supersedes=old_source, correction_reason="Rättad syntetisk stängning.", effective_at=effective_at)
    row = next(row for row in data["quotes"]
               if row["instrument"] == "SE0017486897" and row["observed_at"].startswith("2026-10-21"))
    row.update(value="183.00", available_at=effective_at)
    imported = operator.post(ROOT + "/kallpaket", headers=ORIGIN,
                             data={"csrf_token": old_approval["csrf_token"]},
                             files={"manifest": ("rattelse.json", json.dumps(data).encode(), "application/json")},
                             follow_redirects=False)
    assert imported.status_code == 303
    updated = operator.get(path)
    assert updated.context["latest"].version_id != old_source
    assert "Ny källversion" in updated.text and ">Godkänn ställningstagandet<" not in updated.text
    denied = operator.post(path + "/granskning", headers=ORIGIN, data=old_approval)
    assert denied.status_code == 409 and "Källpaketet har ändrats" in denied.text
    assert submit_analysis(operator, path, reason="Nytt kursunderlag.").status_code == 303
    compared = operator.get(path, params={"jamfor": old.checksum}).context
    assert compared["comparison"]["metrics"]["close_sek"] == 182
    assert compared["selected"]["metrics"]["close_sek"] == 183
    assert compared["item"].proposal is None


def test_bad_proposal_form_preserves_fields_and_keeps_revision(operator):
    path = start_work(operator)
    assert submit_analysis(operator, path).status_code == 303
    stale = position_form(operator, path)
    bad = submit_proposal(operator, path, follow_up_on="2026-10-20")
    assert bad.status_code == 422 and POSITION["reason"] in bad.text
    assert bad.context["item"].revision == stale["revision"]
    assert submit_analysis(operator, path, reason="Nya antaganden").status_code == 303
    assert operator.post(path + "/forslag", headers=ORIGIN, data=stale).status_code == 409


def test_direct_links_roles_scope_environment_and_form_guards(operator, config):
    path = start_work(operator)
    csrf = operator.get(path).context["operator_csrf"]
    assert operator.post(ROOT + "/uppdrag", headers=ORIGIN, data={"csrf_token": "fel"}).status_code == 403
    assert operator.post(ROOT + "/uppdrag", data={"csrf_token": csrf}).status_code == 403
    assert operator.post(ROOT + "/uppdrag", headers=ORIGIN,
                         data={"csrf_token": csrf, "actor": "obehörig"}).status_code == 400
    assert operator.get(path, params={"analys": "0"*64}).status_code == 404
    assert operator.get(ROOT + "/uppdrag/" + "0"*32).status_code == 404

    with TestClient(app(config), base_url="https://testserver") as visitor:
        assert visitor.get(path, follow_redirects=False).status_code == 303
        login(visitor, "handlaggare")
        assert visitor.get(path, follow_redirects=False).status_code == 403
        assert ROOT not in visitor.get("/sok").text
    with TestClient(app(replace(config, operator_id="annan")), base_url="https://testserver") as another:
        login(another, "annan")
        assert another.get(path).status_code == 404
    with TestClient(app(replace(config, database="lakebase")), base_url="https://testserver") as production:
        login(production)
        assert production.get(path).status_code == 403
        assert production.post(ROOT + "/uppdrag", headers=ORIGIN, data={"csrf_token": csrf}).status_code == 403

    workspace = CapitalWorkspace(workspace_path(config.demo_path))
    access = atlas_access("karl", "analyst")
    with pytest.raises(AccessDeniedError):
        workspace.open(path.rsplit("/", 1)[-1], replace(access, team="aktuarie"))
    with pytest.raises(AccessDeniedError):
        workspace.start("Ett uppdrag", replace(access, role="portfolio_manager"))


def test_capital_manager_saves_own_analysis_and_reads_own_watch(config, operator):
    operator_work = start_work(operator)
    feed = json.loads(ATLAS_FIXTURE.with_name("capital_watch_demo.json").read_bytes())
    inputs = WatchInput.model_validate({"plan": feed["plan"], **feed["snapshots"]["first"]})
    watch = CapitalWatch(CapitalWorkspace(workspace_path(config.demo_path)))
    watch.run(atlas_access(CAPITAL_USER, "operator"), uuid4().hex, inputs)

    with TestClient(app(config), base_url="https://testserver") as capital:
        assert login(capital, CAPITAL_USER) == DIALOGUE
        board = capital.get(ROOT)
        assert board.status_code == 200 and '<h1>Rapportanalys</h1>' in board.text
        assert [area.id for area in board.context["menu_areas"]] == ["kapital_samtal", "kapital"]
        assert f'action="{ROOT}/kallpaket"' not in board.text
        assert capital.get("/forsakrade").status_code == 403
        assert capital.get(operator_work).status_code == 404
        path = start_work(capital, "Vad driver skillnaden mellan kvartalen?")
        assert submit_analysis(capital, path).status_code == 303
        page = capital.get(path)
        assert page.context["item"].analysis.actor_id == CAPITAL_USER
        assert f'action="{path}/forslag"' not in page.text
        csrf = page.context["area_csrf"]
        for action in ("agent", "forslag", "granskning", "ta-over"):
            assert capital.post(f"{path}/{action}", headers=ORIGIN, data={"csrf_token": csrf}).status_code == 403
        assert operator.get(path).status_code == 404
        watch_page = capital.get(ROOT + "/bevakning")
        assert watch_page.status_code == 200 and "Full täckning" in watch_page.text
        assert "Markera som uppföljd" not in watch_page.text and "Pausa bevakningen" not in watch_page.text
        assert capital.post(ROOT + "/bevakning/pausa", headers=ORIGIN, data={"csrf_token": csrf}).status_code == 403
        assert "Ingen körning finns sparad" in operator.get(ROOT + "/bevakning").text

    with TestClient(app(replace(config, database="lakebase")), base_url="https://testserver") as production:
        login(production, CAPITAL_USER)
        assert production.get(ROOT).status_code == 503
        notice = production.get(ROOT + "/bevakning")
        assert notice.status_code == 403 and notice.template.name == "notice.html"


def test_capital_manager_prepares_shared_order_for_operator_decision(config, operator):
    with TestClient(app(config), base_url="https://testserver") as capital:
        login(capital, CAPITAL_USER)
        root = ROOT + "/order"
        board = capital.get(root)
        assert board.status_code == 200
        csrf = board.context["area_csrf"]
        created = capital.post(root, headers=ORIGIN, follow_redirects=False, data={
            "csrf_token": csrf, "request_id": board.context["rebalance_key"],
            "day": "2026-10-26", "mode": "rebalance", "reason": "Ombalanseringsförslag i Demo.",
        })
        assert created.status_code == 303, created.text
        path = created.headers["location"]
        proposal = capital.get(path)
        assert proposal.context["group"].events[0].actor_id == CAPITAL_USER
        assert "Väntar på beslut" in proposal.text and "Godkänn ordergruppen" not in proposal.text
        decision = {"basis": proposal.context["group"].id, "outcome": "approved",
                    "note": "Risk före och efter är granskad."}
        assert capital.post(path + "/beslut", headers=ORIGIN, data=decision | {"csrf_token": csrf}).status_code == 403
        review = operator.get(path)
        assert "Godkänn ordergruppen" in review.text
        assert operator.post(path + "/beslut", headers=ORIGIN,
                             data=decision | {"csrf_token": review.context["operator_csrf"]}).status_code == 200
        approved = capital.get(path)
        assert approved.context["group"].status == "approved"
        assert "Pröva och boka simulerat avslut" not in approved.text
        for action in ("avslut", "aterkalla", "ratta"):
            assert capital.post(f"{path}/{action}", headers=ORIGIN, data={"csrf_token": csrf}).status_code == 403


@pytest.fixture
def dialogue_app(config):
    engine = create_engine(f"sqlite:///{config.demo_path}")
    TeamConversation.__table__.create(engine)
    TeamTurn.__table__.create(engine)
    service = ServiceLayer(session_factory=session_factory_for(engine))
    application = create_app(service=service, settings=config)
    fake = FakeProvider()
    application.state.capital_dialogue.ai_factory = lambda: _ai(fake)
    yield application, fake
    engine.dispose()


def _ai(fake):
    ai_config = AIConfig.from_dict({
        "providers": {"alpha": {"type": "fake", "api_key_env": "ALPHA_KEY"}},
        "models": {"alpha:small": {"price": {"input": 1.0, "output": 1.0},
                                   "capabilities": {"tools": True, "structured_output": True}}},
        "roles": {"standard": {"model": "alpha:small"}},
    })
    return AIClient(
        ai_config, sink=MemoryTraceSink(), provider_overrides={"alpha": fake}, environ={},
    )


def _capital_answer(skill, summary):
    return (tool_call_result(skill, {"data": {}, "reason": "Läs underlaget."}),
            text_result(json.dumps({"status": "answered", "summary": summary})))


def test_lakebase_status_uses_same_reading_for_page_and_agent(config, monkeypatch):
    url = "postgresql+psycopg://kapital_driftlasare@localhost/example"
    counts = {"portfolios": 4, "portfolio_holdings": 12, "trades": 7}
    calls = []

    def read_configured_url(configured):
        calls.append(configured)
        return counts

    fake = FakeProvider()
    fake.queue(*_capital_answer(STATUS_TOOL, "Lakebase har 4 portföljer, 12 innehav och 7 affärer."))
    monkeypatch.setattr(lakebase_page, "read_status", read_configured_url)
    monkeypatch.setattr(capital_lakebase, "get_client", lambda: _ai(fake))
    application = app(replace(config, database="lakebase", capital_read_database_url=url))
    with TestClient(application, base_url="https://testserver") as client:
        assert client.get(ROOT, follow_redirects=False).status_code == 303
        login(client, "handlaggare")
        assert client.get(ROOT).status_code == 403
        assert client.post(DIALOGUE, data={"csrf_token": "fel"}, headers=ORIGIN).status_code == 403
        assert not calls

    with TestClient(application, base_url="https://testserver") as client:
        assert login(client, CAPITAL_USER) == DIALOGUE
        page = client.get(ROOT)
        assert page.status_code == 200 and page.context["counts"] == counts
        assert "public.kapital_driftstatus" in page.text
        assert [question.topic for question in page.context["suggestions"]["questions"]] == ["status"]
        assert client.get(DIALOGUE).context["counts"] == counts
        form = {"csrf_token": page.context["area_csrf"]}
        assert client.post(DIALOGUE, data={"csrf_token": "fel"}, headers=ORIGIN).status_code == 403
        assert client.post(DIALOGUE, data=form | {"message": "Fritext"}, headers=ORIGIN).status_code == 400
        for path in (ROOT + "/uppdrag", ROOT + "/order"):
            assert client.post(path, data=form, headers=ORIGIN).status_code == 403
        assert calls == [url, url] and not fake.requests

        response = client.post(DIALOGUE, data=form, headers=ORIGIN)
        assert response.status_code == 200 and response.context["counts"] == counts
        assert "Lakebase har 4 portföljer, 12 innehav och 7 affärer." in response.text
        assert [tool.name for tool in fake.requests[0].tools] == [STATUS_TOOL]
        assert calls == [url, url, url]
        assert not config.demo_path.exists()


@pytest.mark.parametrize("url", ("sqlite:///demo.db", "postgresql+psycopg://app_backend@localhost/example"))
def test_lakebase_status_refuses_a_different_driver_or_role(url, monkeypatch):
    monkeypatch.setattr("capital.lakebase_status.create_engine", lambda *a, **k: pytest.fail("Öppnade fel anslutning"))
    with pytest.raises(CapitalStatusUnavailable):
        read_status(url)


def test_lakebase_period_shows_only_approved_month_and_its_booked_trades(config, monkeypatch):
    counts = {"portfolios": 0, "portfolio_holdings": 0, "trades": 0}
    monkeypatch.setattr(lakebase_page, "read_status", lambda url: counts)
    production = replace(config, database="lakebase", capital_read_database_url="test-url",
                         capital_period_file=MONTH_FIXTURE, capital_period_checksum=MONTH_CHECKSUM,
                         capital_period_decision="Syntetisk provkvittens")
    with TestClient(app(production), base_url="https://testserver") as client:
        assert client.get(ROOT + "/order", follow_redirects=False).status_code == 303
        login(client, "handlaggare")
        assert client.get(ROOT + "/order").status_code == 403
    with TestClient(app(production), base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        route = client.get(ROOT + "/order?dag=2026-10-28", follow_redirects=False)
        assert route.status_code == 303 and route.headers["location"] == ROOT + "#periodens-affarer"
        boosted = client.get(ROOT + "/order", headers={"HX-Request": "true"})
        assert boosted.status_code == 204 and boosted.headers["HX-Redirect"] == route.headers["location"]
        page = client.get(route.headers["location"])
        assert page.status_code == 200 and page.context["counts"] == counts
        report = page.context["approved_period"]
        assert report.month.closing_nav_sek == Decimal("52787.19")
        assert report.cutoff.free_cash_sek == Decimal("10083.87")
        trade, = report.trades
        assert trade.signed_quantity == -1 and trade.cost == Decimal("0.10")
        assert "2026-11-03" in page.text and "2026-11-05" in page.text
        assert "Syntetisk provkvittens" in page.text and MONTH_CHECKSUM in page.text
        assert "TEST-GLOBAL" in page.text and "TEST-RANTA" not in page.text
        assert report.month.portfolio == "D6-SIM-2026-11"
        analysis = report.analysis
        assert analysis.return_pct == Decimal("0.81")
        assert analysis.movements["premium"] == Decimal("6275.00")
        assert report.month.opening_nav_sek + sum(analysis.movements.values()) == report.month.closing_nav_sek
        fixed_income = next(row for row in analysis.allocation if row.bucket == "sek_fixed_income")
        assert fixed_income.value_sek == Decimal("26158.20") and fixed_income.weight_pct == Decimal("49.55")
        assert "Räntebärande i SEK" in page.text
        csrf = page.context["area_csrf"]
        assert client.post(ROOT + "/order", data={"csrf_token": csrf}, headers=ORIGIN).status_code == 403


@pytest.mark.parametrize("resign_file", (False, True))
def test_lakebase_period_refuses_changed_file_even_with_its_own_new_checksum(config, monkeypatch, tmp_path, resign_file):
    counts = {"portfolios": 0, "portfolio_holdings": 0, "trades": 0}
    monkeypatch.setattr(lakebase_page, "read_status", lambda url: counts)
    changed = json.loads(MONTH_FIXTURE.read_bytes())["month"]
    changed["body"]["closing_nav_sek"] = "424242.42"
    if resign_file:
        changed["checksum"] = canonical_hash(changed["body"])
    source = tmp_path / "changed.json"
    source.write_text(json.dumps(changed), encoding="utf-8")
    production = replace(config, database="lakebase", capital_read_database_url="test-url",
                         capital_period_file=source, capital_period_checksum=MONTH_CHECKSUM,
                         capital_period_decision="Syntetisk provkvittens")
    with TestClient(app(production), base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        page = client.get(ROOT)
        assert page.status_code == 200 and page.context["counts"] == counts
        assert page.context["approved_period"] is None
        assert "Det godkända periodunderlaget kunde inte verifieras." in page.text
        assert "Utgående NAV" not in page.text
        assert client.post(DIALOGUE + "/periodanalys", headers=ORIGIN,
                           data={"csrf_token": page.context["area_csrf"]}).status_code == 503


def test_lakebase_period_agent_reads_only_verified_summary(config, monkeypatch):
    monkeypatch.setattr(lakebase_page, "read_status", lambda _: {"portfolios": 0, "portfolio_holdings": 0, "trades": 0})
    fake = FakeProvider()
    fake.queue(*_capital_answer(PERIOD_TOOL, "Månaden gav 0,81 %. Räntevikten var 49,55 %."))
    monkeypatch.setattr(capital_lakebase, "get_client", lambda: _ai(fake))
    production = replace(config, database="lakebase", capital_read_database_url="test-url",
                         capital_period_file=MONTH_FIXTURE, capital_period_checksum=MONTH_CHECKSUM,
                         capital_period_decision="Operatörens provreferens")
    path = DIALOGUE + "/periodanalys"
    with TestClient(app(production), base_url="https://testserver") as client:
        login(client, "handlaggare")
        assert client.post(path, headers=ORIGIN, data={"csrf_token": "fel"}).status_code == 403
    with TestClient(app(production), base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        form = {"csrf_token": client.get(ROOT).context["area_csrf"]}
        assert client.post(path, headers=ORIGIN, data=form | {"portfolio": "annan"}).status_code == 400
        assert not fake.requests
        reply = client.post(path, headers=ORIGIN, data=form)
        assert reply.status_code == 200 and "Månaden gav 0,81 %." in reply.text
        assert [tool.name for tool in fake.requests[0].tools] == [PERIOD_TOOL]
        evidence = repr(fake.requests[-1].messages)
        assert "49.55" in evidence and "26158.20" in evidence
        assert "Operatörens provreferens" not in evidence and "syntetiska-dagskurser-v1" not in evidence


def test_rapportanalysen_visar_pe_vid_tre_prisnivaer(operator):
    page = operator.get(ROOT)
    rows = page.context["price_sensitivity"]
    assert [row["price_sek"] for row in rows] == [Decimal("163.80"), Decimal("182.00"), Decimal("200.20")]
    assert rows[1]["base_pe"] == Decimal("30.33") and rows[1]["downside_pe"] == Decimal("36.40")
    assert "P/E vid tre prisnivåer" in page.text


def test_lakebase_question_uses_only_read_tools_and_verified_view_data(config, monkeypatch):
    counts = {"portfolios": 1, "portfolio_holdings": 3, "trades": 7}
    monkeypatch.setattr(lakebase_page, "read_status", lambda _: counts)
    fake = FakeProvider()
    fake.queue(*_capital_answer(PERIOD_TOOL, "Den senaste bokade affären likviderades under månaden."))
    monkeypatch.setattr(capital_lakebase, "get_client", lambda: _ai(fake))
    production = replace(config, database="lakebase", capital_read_database_url="test-url",
                         capital_period_file=MONTH_FIXTURE, capital_period_checksum=MONTH_CHECKSUM,
                         capital_period_decision="Operatörens provreferens")
    path = DIALOGUE + "/fraga"
    with TestClient(app(production), base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        page = client.get(ROOT)
        assert "Förslag på frågor" in page.text
        assert "Förklara driftstatusen" not in page.text
        assert {suggestion.topic for suggestion in page.context["suggestions"]["questions"]} == {
            "status", "nav", "cash", "return", "allocation", "trades",
        }
        question = "När avvecklades den senaste bokade affären?"
        form = {"csrf_token": page.context["area_csrf"], "message": question}
        assert client.post(path, headers=ORIGIN, data=form | {"csrf_token": "fel"}).status_code == 403
        assert client.post(path, headers=ORIGIN, data=form | {"message": "Läs 199001011234"}).status_code == 422
        assert client.post(path, headers=ORIGIN, data=form | {"counts": "42"}).status_code == 400
        assert not fake.requests
        reply = client.post(path, headers=ORIGIN, data=form)
        assert reply.status_code == 200 and "likviderades under månaden" in reply.text
        assert reply.context["question"] == question
        assert {tool.name for tool in fake.requests[0].tools} == {PERIOD_TOOL, STATUS_TOOL}
        evidence = repr(fake.requests[-1].messages)
        assert question in evidence and "latest_trades" in evidence
        assert "Operatörens provreferens" not in evidence
        assert not config.demo_path.exists()


def test_lakebase_sidechat_keeps_verified_context_and_follow_up_in_the_capital_view(config, monkeypatch):
    def offline_status(_):
        raise CapitalStatusUnavailable

    monkeypatch.setattr(lakebase_page, "read_status", offline_status)
    fake = FakeProvider()
    fake.queue(
        *_capital_answer(PERIOD_TOOL, "Affären likviderades den 5 november."),
        *_capital_answer(PERIOD_TOOL, "Den affären bokades den 3 november."),
        *_capital_answer(PERIOD_TOOL, "Premier ökade NAV med 6 275 kronor."),
    )
    monkeypatch.setattr(capital_lakebase, "get_client", lambda: _ai(fake))
    production = replace(config, database="lakebase", capital_read_database_url="offline",
                         capital_period_file=MONTH_FIXTURE, capital_period_checksum=MONTH_CHECKSUM,
                         capital_period_decision="Operatörens provreferens")
    application = app(production)
    path = DIALOGUE + "/fraga"

    def form(page, message, **context):
        chat = page.context["capital_chat"]
        return {"csrf_token": page.context["area_csrf"], "submission_key": chat["submission_key"],
                "period_checksum": chat["period_checksum"], "message": message, **context}

    with TestClient(application, base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        page = client.get(ROOT)
        assert page.status_code == 200 and page.context["counts"] is None
        chat = page.context["capital_chat"]
        assert chat["selected"] == ()
        assert {item["id"] for item in chat["machine"]["delar"]} == {"vardeforandring", "periodens-affarer"}
        assert "Likviddag" in page.text and "Periodens bokade affärer" in page.text
        question = "Vilken likviddag hade affären?"
        first = form(page, question, **{"ctx-periodens-affarer": "1"})
        assert client.post(path, headers=ORIGIN, data=first | {"period_checksum": "0" * 64}).status_code == 409
        assert client.post(path, headers=ORIGIN, data=first | {"ctx-forfalskat": "1"}).status_code == 400
        assert not fake.requests

        reply = client.post(path, headers=ORIGIN | {"HX-Request": "true"}, data=first)
        assert reply.status_code == 200
        assert reply.context["capital_chat"]["selected"] == ("periodens-affarer",)
        assert "Affären likviderades den 5 november" in reply.text
        assert 'id="periodens-affarer"' in reply.text and 'id="sidechat"' in reply.text
        assert [tool.name for tool in fake.requests[0].tools] == [PERIOD_TOOL]
        prompt = repr(fake.requests[0].messages)
        assert all(value in prompt for value in ("Periodens bokade affärer", "2026-11-05", "TEST-GLOBAL"))
        assert "Värdeförändringen" not in repr(reply.context["capital_chat"]["dialogue"])
        assert client.post(path, headers=ORIGIN, data=first).status_code == 200
        assert len(fake.requests) == 2

        follow = client.post(path, headers=ORIGIN, data=form(reply, "Och när bokades den?"))
        assert follow.status_code == 200 and "Den affären bokades den 3 november" in follow.text
        assert follow.context["capital_chat"]["selected"] == ()
        prompt = repr(fake.requests[2].messages)
        assert question in prompt and "Affären likviderades den 5 november." in prompt
        assert "2026-11-05" in repr(fake.requests[3].messages)

        graph = client.post(path, headers=ORIGIN, data=form(follow, "Vad bidrog premier med?",
                                                          **{"ctx-vardeforandring": "1"}))
        assert graph.status_code == 200 and "Premier ökade NAV med 6 275 kronor" in graph.text
        prompt = repr(fake.requests[4].messages)
        assert "Premieöverföringar" in prompt and "Utgående NAV" in prompt
        assert "Operatörens provreferens" not in repr(fake.requests[-1].messages)
        assert len(graph.context["capital_chat"]["dialogue"]["turns"]) == 3
        assert not config.demo_path.exists()

    with TestClient(application, base_url="https://testserver") as other_session:
        login(other_session, CAPITAL_USER)
        assert other_session.get(ROOT).context["capital_chat"]["dialogue"] is None


@pytest.fixture
def lakebase_research(config, monkeypatch):
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 12, 12, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(capital_research, "datetime", FixedClock)
    return replace(config, database="lakebase", capital_period_file=MONTH_FIXTURE,
                   capital_period_checksum=MONTH_CHECKSUM, capital_period_decision="Syntetisk provkvittens")


def test_lakebase_holdings_show_verified_positions_without_inferring_fund_exposure(lakebase_research, monkeypatch):
    fake = FakeProvider()
    fake.queue(*_capital_answer(PERIOD_TOOL, "Den valda positionen har en portföljvikt på 9,01 %."))
    monkeypatch.setattr(capital_lakebase, "get_client", lambda: _ai(fake))
    url = ROOT + "/innehav?fond=TEST-SVERIGE"
    with TestClient(app(lakebase_research), base_url="https://testserver") as client:
        assert client.get(url, follow_redirects=False).status_code == 303
        login(client, "handlaggare")
        assert client.get(url).status_code == 403
        assert client.post(url, headers=ORIGIN, data={"csrf_token": "fel"}).status_code == 403
    with TestClient(app(lakebase_research), base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        overview = client.get(ROOT)
        assert f'href="{ROOT}/innehav"' in overview.text and f'href="{ROOT}/bolag"' in overview.text
        page = client.get(url)
        assert page.status_code == 200 and "Svensk aktiefond" in page.text and "Global aktiefond" in page.text
        assert "26\u00a0158,20" in page.text and "4\u00a0756,03" in page.text
        assert "Daterade fondinnehavsrapporter saknas" in page.text
        assert "AMF Aktiefond Sverige" not in page.text and "8,81 %" not in page.text
        assert client.get(ROOT + "/innehav?fond=SE0000739195").status_code == 404
        chat = page.context["capital_chat"]
        form = {"csrf_token": page.context["area_csrf"], "submission_key": chat["submission_key"],
                "period_checksum": chat["period_checksum"], "message": "Vilken vikt har den valda positionen?",
                "ctx-fondinnehav": "1"}
        assert client.post(url, headers=ORIGIN, data=form | {"ctx-bolagsvardering": "1"}).status_code == 409
        reply = client.post(url, headers=ORIGIN, data=form)
        assert reply.status_code == 200 and "portföljvikt på 9,01 %" in reply.text and "Svensk aktiefond" in reply.text
        assert [tool.name for tool in fake.requests[0].tools] == [PERIOD_TOOL]
        evidence = repr(fake.requests[-1].messages)
        assert "selected_position" in evidence and "TEST-SVERIGE" in evidence
        assert "SE0000739195" not in evidence and "8.81" not in evidence
        assert client.get(ROOT + "/bolag/SE0017486897").context["capital_chat"]["dialogue"] is None
        assert client.get(url).context["capital_chat"]["dialogue"]["turns"]


def test_lakebase_fund_lookthrough_requires_exact_identity_and_dated_available_source(lakebase_research, tmp_path, monkeypatch):
    record = json.loads(MONTH_FIXTURE.read_bytes())["month"]
    record["body"] = json.loads(json.dumps(record["body"]).replace('"TEST-SVERIGE"', '"SE0000739195"'))
    record["checksum"] = canonical_hash(record["body"])
    approved = tmp_path / "exact-fund.json"
    approved.write_text(json.dumps(record), encoding="utf-8")
    config = replace(lakebase_research, capital_period_file=approved, capital_period_checksum=record["checksum"])
    with TestClient(app(config), base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        url = ROOT + "/innehav?fond=SE0000739195"
        page = client.get(url)
        assert page.status_code == 200 and "Daterad fondgenomlysning" in page.text
        assert "2026-06-30" in page.text and "8,81 %" in page.text
        assert "AMF Fonders halvårsredogörelse 2026, s. 18" in page.text
        assert "aktuella indirekta exponering är ej verifierad" in page.text
        assert "8,81" not in repr(page.context["capital_chat"]["machine"])

        class BeforeReportVerification(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 11, 29, 12, tzinfo=UTC).astimezone(tz)

        monkeypatch.setattr(capital_research, "datetime", BeforeReportVerification)
        before = client.get(url)
        assert before.status_code == 200
        assert "Daterade fondinnehavsrapporter saknas" in before.text and "8,81 %" not in before.text


def test_lakebase_atlas_company_keeps_human_sources_outside_the_agent(lakebase_research, monkeypatch):
    fake = FakeProvider()
    fake.queue(*_capital_answer(MARKET, "Värderingen ger P/E 36,40 i nedscenariot."))
    monkeypatch.setattr(capital_lakebase, "get_client", lambda: _ai(fake))
    url = ROOT + "/bolag/SE0017486897"
    with TestClient(app(lakebase_research), base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        assert "Ny källa" not in client.get(ROOT + "/bolag").text
        assert client.get(ROOT + "/bolag/okant").status_code == 404
        page = client.get(url)
        assert page.status_code == 200 and "Atlas Copco B" in page.text and "2026-09-30" in page.text
        assert "30,33" in page.text and "36,40" in page.text and "182,00" in page.text
        assert "Aktuell exponering ej verifierad" in page.text
        assert "2026-06-30" in page.text and "8,81 %" in page.text
        assert "TEST-SVERIGE" not in page.text
        chat = page.context["capital_chat"]
        form = {"csrf_token": page.context["area_csrf"], "submission_key": chat["submission_key"],
                "period_checksum": chat["period_checksum"], "message": "Vad ger nedscenariot för P/E?",
                "ctx-bolagsvardering": "1"}
        answer = client.post(url, headers=ORIGIN, data=form)
        assert answer.status_code == 200 and "Värderingen ger P/E 36,40" in answer.text
        assert [tool.name for tool in fake.requests[0].tools] == [MARKET]
        evidence = repr(fake.requests[-1].messages)
        assert "downside_pe" in evidence and "36.40" in evidence
        for restricted in ("AMF", "8.81", "8,81", "9950", "Kundaktiviteten", "2026-06-30"):
            assert restricted not in evidence
        assert not lakebase_research.demo_path.exists()


def test_lakebase_model_opening_renders_saved_portfolio_and_new_companies_automatically(lakebase_research, monkeypatch, tmp_path):
    engine = create_engine("sqlite:///" + (tmp_path / "certa-model.sqlite3").as_posix())
    model = load_model(DEFAULT_INPUT)
    decision = "Testgodkänd modellöppning"
    Base.metadata.create_all(engine, tables=TABLES)

    def publish(source):
        with Session(engine) as session, session.begin():
            return publish_opening(session, source, decision=decision, actor="provkapital")

    original = publish(model)
    assert publish(model).version == original.version
    with Session(engine) as session:
        assert [session.scalar(select(func.count()).select_from(table))
                for table in (Portfolio, PortfolioHolding, Trade)] == [1, 3, 3]
        assert session.scalar(select(Portfolio)).funding_basis["decision_reference"] == decision
        assert original.model.snapshot.cash_sek == Decimal("150000.00")

    def read_model(url, scenario):
        assert url == "test-view"
        with Session(engine) as session:
            return read_opening(session, scenario)

    monkeypatch.setattr(lakebase_page, "read_model", read_model)
    monkeypatch.setattr(lakebase_page, "read_status", lambda _: {"portfolios": 1, "portfolio_holdings": 3, "trades": 3})
    config = replace(lakebase_research, capital_read_database_url="test-view", capital_model_scenario=model.scenario)
    with TestClient(app(config), base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        page = client.get(ROOT)
        assert page.status_code == 200 and page.context["approved_period"].opening
        assert "Avstämd öppningsbild" in page.text and "1\u00a0000\u00a0000,00" in page.text
        assert "150\u00a0000,00" in page.text and "Ta med affärstabellen" not in page.text
        assert page.context["approved_period"].month.portfolio == model.scenario
        fund = client.get(ROOT + "/innehav?fond=SE0000739195")
        assert "AMF Aktiefond Sverige" in fund.text and "Investor A" in fund.text
        assert "Syntetisk öppningskurs" in fund.text
        assert "9,70 %" in fund.text and "2026-06-30" in fund.text
        listed = client.get(ROOT + "/bolag")
        assert "Nvidia" in listed.text and "Atlas Copco A" in listed.text and "Microsoft" in listed.text
        assert "9,7" not in repr(fund.context["capital_chat"]["machine"])
        nvidia = client.get(ROOT + "/bolag/US67066G1040")
        assert nvidia.status_code == 200 and "6,77 %" in nvidia.text and "2026-06-30" in nvidia.text
        atlas_a = client.get(ROOT + "/bolag/SE0017486889")
        assert atlas_a.status_code == 200 and "Daterad fondgenomlysning</h2>" not in atlas_a.text
        atlas_b = client.get(ROOT + "/bolag/SE0017486897")
        assert atlas_b.status_code == 200 and "Värdering vid" in atlas_b.text and "8,81 %" in atlas_b.text
        new_company = Company(isin="SE0015811963", name="Investor B", purpose="Bevakningsprov för ny aktieserie")
        assert client.get(ROOT + "/bolag/SE0015811963").status_code == 404
        expanded = ModelInput.model_validate(model.model_dump() | {"companies": (*model.companies, new_company)})
        assert publish(expanded).version != original.version
        added = client.get(ROOT + "/bolag/SE0015811963")
        assert added.status_code == 200 and "Investor B" in added.text and "Portföljkoppling ej verifierad" in added.text
        assert "Daterad fondgenomlysning</h2>" not in added.text
        assert "Investor B" in client.get(ROOT + "/bolag").text
        opening = page.context["approved_period"]
        position = replace(opening.analysis.positions[0], instrument=new_company.isin)
        verified_period = replace(opening, analysis=replace(opening.analysis, positions=(position,)), opening=False)
        with monkeypatch.context() as period_override:
            period_override.setattr(lakebase_page, "_read_period", lambda _: (verified_period, None))
            assert "Verifierat direkt innehav" in client.get(ROOT + "/bolag").text
            assert "Investor B" in client.get(ROOT + "/innehav?fond=SE0015811963").text
        with pytest.raises(ConflictError):
            publish(model)
        assert len(read_model("test-view", model.scenario).model.companies) == 11
        assert not config.demo_path.exists()
    engine.dispose()


def test_active_capital_pilot_separates_preparation_decisions_and_bookings(config, monkeypatch, tmp_path):
    engine = create_engine("sqlite:///" + (tmp_path / "certa-active.sqlite3").as_posix())
    model = load_model(ACTIVE_INPUT)
    Base.metadata.create_all(engine, tables=TABLES)
    with Session(engine) as session, session.begin():
        opening = publish_opening(session, model, decision="Godkänt aktivt test", actor="karl")
        assert len(opening.entries) == 7

    @contextmanager
    def connect(target, *, write=False):
        assert target == "only-test"
        with Session(engine) as session, session.begin():
            yield session

    monkeypatch.setattr(active_orders, "pilot_session", connect)
    monkeypatch.setattr(lakebase_page, "pilot_session", connect)
    settings = replace(config, database="svc_test", capital_order_test_url="only-test")
    application = app(settings)
    orders_path = ROOT + "/orderprov"
    with TestClient(application, base_url="https://testserver") as capital, TestClient(
        application, base_url="https://testserver"
    ) as operator:
        login(capital, CAPITAL_USER)
        login(operator, settings.operator_id)
        opening_page = capital.get(ROOT + "/innehav")
        assert opening_page.status_code == 200 and opening_page.context["approved_period"].opening
        for label in ("Atlas Copco B", "Volvo B", "SEB A", "Swedish Orphan Biovitrum"):
            assert label in opening_page.text
        assert "Verifierat direkt innehav" in capital.get(ROOT + "/bolag").text

        def submit_order(side, quantity, day):
            page = capital.get(orders_path)
            assert page.status_code == 200
            return capital.post(orders_path, headers=ORIGIN, follow_redirects=False, data={
                "csrf_token": page.context["area_csrf"], "request_id": str(page.context["request_id"]),
                "instrument": "SE0017486897", "side": side, "quantity": str(quantity),
                "day": day, "reason": "Beredning inom den syntetiska riskramen.",
            })

        fake = FakeProvider()
        monkeypatch.setattr(capital_lakebase, "get_client", lambda: _ai(fake))
        assert submit_order("buy", 100, "2026-12-11").status_code == 409
        draft = capital.get(orders_path, params={"bereda": "true"})
        draft_form = {
            "csrf_token": draft.context["area_csrf"], "message": "Vad händer om vi köper tio Atlas Copco B?",
            "ctx-ordervillkor": "1", "period_checksum": draft.context["side"]["period_checksum"],
            "submission_key": draft.context["side"]["submission_key"],
        }
        fake.queue(tool_call_result(monitoring.PREVIEW_TOOL, {"data": {"instrument": "SE0017486897",
                   "side": "buy", "quantity": 10}, "reason": "Beräkna effekten."}),
                   text_result(json.dumps({"status": "answered", "summary": "Den fria kassan blir 148999 kronor."})))
        reply = capital.post(orders_path + "/fraga", headers=ORIGIN, data=draft_form)
        assert reply.status_code == 200 and "Den fria kassan blir 148999 kronor." in reply.text
        assert not reply.context["orders"]
        for side, label, day in (("buy", "Godkänn köp", "2026-12-11"), ("sell", "Godkänn sälj", "2026-12-14")):
            assert submit_order(side, 10, day).status_code == 303
            page = operator.get(orders_path)
            assert page.status_code == 200 and label in page.text
            trade = next(row for row in page.context["orders"] if row.status == "proposed")
            decision_path = f"{orders_path}/{trade.id}/beslut"
            data = {"csrf_token": page.context["operator_csrf"], "version": trade.proposal_hash,
                    "action": "approved", "note": "Jag godkänner förslaget i test."}
            capital_page = capital.get(orders_path, params={"order": str(trade.id)})
            assert capital_page.status_code == 200 and label in capital_page.text
            capital_data = data | {"csrf_token": capital_page.context["area_csrf"]}
            if side == "buy":
                chat_path = f"{orders_path}/{trade.id}/fraga"
                chat_form = {"csrf_token": capital_page.context["area_csrf"], "message": "Hur påverkas kassan?",
                             "ctx-ordervillkor": "1", "period_checksum": capital_page.context["side"]["period_checksum"],
                             "submission_key": capital_page.context["side"]["submission_key"]}
                fake.queue(*_capital_answer(monitoring.ORDER_TOOL, "Köpet påverkar den fria kassan."))
                reply = capital.post(chat_path, headers=ORIGIN, data=chat_form)
                assert reply.status_code == 200 and "Köpet påverkar den fria kassan." in reply.text
                assert "Hur påverkas kassan?" in capital.get(orders_path, params={"order": str(trade.id)}).text
                assert capital.post(decision_path, headers=ORIGIN, data=capital_data | {"action": "executed"}).status_code == 403
            assert operator.post(decision_path, headers=ORIGIN,
                                 data=data | {"version": "0"*64}).status_code == 409
            approver, decision = (capital, capital_data) if side == "buy" else (operator, data)
            assert approver.post(decision_path, headers=ORIGIN, follow_redirects=False, data=decision).status_code == 303
            approved = operator.get(orders_path)
            assert "Boka simulerat avslut" in approved.text
            assert operator.post(decision_path, headers=ORIGIN, follow_redirects=False,
                                 data=data | {"action": "executed"}).status_code == 303
            assert operator.post(decision_path, headers=ORIGIN,
                                 data=data | {"action": "executed"}).status_code == 409
        assert submit_order("sell", 10, "2026-12-15").status_code == 303
        page = operator.get(orders_path)
        trade = next(row for row in page.context["orders"] if row.status == "proposed")
        assert operator.post(f"{orders_path}/{trade.id}/beslut", headers=ORIGIN, follow_redirects=False,
                             data={"csrf_token": page.context["operator_csrf"], "version": trade.proposal_hash,
                                   "action": "rejected", "note": "Avstår från den här försäljningen."}).status_code == 303
        with Session(engine) as session:
            live = active_orders.status(session)
            assert live["positions"].quantities["SE0017486897"] == 250
            assert [row.status for row in live["orders"]].count("executed") == 2
            assert {row.approval_role for row in live["orders"] if row.status == "executed"} == {"operator", "kapitalforvaltare"}
            assert sum(row.status == "rejected" and row.executed_at is None for row in live["orders"]) == 1
            assert len(read_opening(session, model.scenario).entries) == 7
    production = app(replace(settings, database="lakebase"))
    with TestClient(production, base_url="https://testserver") as operator:
        login(operator, settings.operator_id)
        assert operator.get(orders_path).status_code == 404
    engine.dispose()


@pytest.mark.parametrize("answer_status", ("answered", "needs_human"))
def test_active_capital_monitoring_and_specialist_assignment(config, monkeypatch, tmp_path, answer_status):
    engine = create_engine("sqlite:///" + (tmp_path / "certa-monitoring.sqlite3").as_posix())
    model = load_model(ACTIVE_INPUT)
    Base.metadata.create_all(engine, tables=TABLES)
    now = datetime(2026, 12, 14, 8, tzinfo=UTC)

    def fetch(url):
        feed = next(feed for feed in monitoring.FEEDS if feed.url == url)
        if feed.kind != "company":
            raise OSError("Tillfälligt utanför provkällan")
        return b"""<rss><channel>
          <item><title>Atlas Copco informerar om kvartalet</title><link>https://view.news.eu.nasdaq.com/atlas</link>
                <pubDate>Mon, 14 Dec 2026 07:00:00 GMT</pubDate></item>
          <item><title>Nasdaq Stockholm welcomes Vertiseit AB to the Main Market</title>
                <link>https://view.news.eu.nasdaq.com/new-listing</link><pubDate>Mon, 14 Dec 2026 06:00:00 GMT</pubDate></item>
        </channel></rss>"""

    with Session(engine) as session, session.begin():
        publish_opening(session, model, decision="Marknadsbevakning i test", actor="karl")
        monitoring.install(session)
        report = monitoring.daily_scan(session, active_orders.status(session), now, fetch=fetch)
        assert monitoring.daily_scan(session, active_orders.status(session), now, fetch=fetch) == report
        assert report["portfolio"][0]["related"] == ["Atlas Copco B", "Atlas Copco A"]
        assert report["candidates"][0]["issuer"] == "Vertiseit AB"
        assert any(row["status"] == "unavailable" for row in report["coverage"])
        assert [row["title"] for row in monitoring.lookup(report["market"], "Vertiseit")]

    @contextmanager
    def connect(target, *, write=False):
        assert target == "only-test"
        with Session(engine) as session, session.begin():
            yield session

    fake = FakeProvider()
    answer = "Börsmeddelandet publicerades 2026-12-14. Värderingsunderlag behöver kompletteras."
    fake.queue(tool_call_result(monitoring.NEWS_TOOL, {"data": {"query": "Vertiseit"}, "reason": "Sök källan."}),
               text_result(json.dumps({"status": answer_status, "summary": answer})))
    monkeypatch.setattr(active_orders, "pilot_session", connect)
    monkeypatch.setattr(capital_lakebase, "get_client", lambda: _ai(fake))
    monkeypatch.setattr(capital_lakebase, "collect", lambda _: (report["market"], report["coverage"]))
    application = app(replace(config, database="svc_test", capital_order_test_url="only-test"))
    path = ROOT + "/omvarldsbevakning"
    with TestClient(application, base_url="https://testserver") as client:
        login(client, CAPITAL_USER)
        page = client.get(path)
        assert page.status_code == 200 and "Vertiseit" in page.text and "AMF Aktiefond Global" in page.text
        evidence_id = report["candidates"][0]["id"]
        form = {"csrf_token": page.context["area_csrf"], "evidence_id": evidence_id}
        job_now = datetime.now(UTC)
        with Session(engine) as session, session.begin():
            monitoring.request_analysis(session, evidence_id, CAPITAL_USER, job_now)
            monitoring.claim_analysis(session, evidence_id, job_now - timedelta(minutes=5))
        expired_page = client.get(path).text
        assert "Analysen avbröts innan ett svar sparades." in expired_page and "Försök igen" in expired_page
        assert 'hx-trigger="every 3s"' not in expired_page

        with Session(engine) as session, session.begin():
            claim = monitoring.claim_analysis(session, evidence_id, job_now)
        pending_page = client.get(path).text
        assert "Aktieanalytikerns svar inväntas." in pending_page
        assert 'hx-trigger="every 3s"' in pending_page and 'hx-select="#capital-research-jobs"' in pending_page
        assert "Försök igen" not in pending_page

        with Session(engine) as session, session.begin():
            monitoring.complete_analysis(session, claim, None, job_now)
        failed_page = client.get(path).text
        assert "Analysen kunde inte slutföras." in failed_page and "Försök igen" in failed_page
        assert 'hx-trigger="every 3s"' not in failed_page
        assert client.post(path + "/analys", headers=ORIGIN, data=form | {"retry": "1"},
                           follow_redirects=False).status_code == 303
        assert client.post(path + "/analys", headers=ORIGIN, data=form, follow_redirects=False).status_code == 303
        result_page = client.get(path).text
        assert answer in result_page
        assert "Försök igen" not in result_page and 'hx-trigger="every 3s"' not in result_page
        assert ("Underlaget behöver kompletteras." in result_page) == (answer_status == "needs_human")
    with TestClient(application, base_url="https://testserver") as handler:
        login(handler, "handlaggare")
        assert handler.get(path).status_code == 403
    with Session(engine) as session:
        assert len(monitoring.analyses(session)) == 1
        assert monitoring.analyses(session)[0]["actor"] == CAPITAL_USER
    engine.dispose()


def test_capital_dialogue_is_start_page_and_persists_read_only_turns(dialogue_app):
    application, fake = dialogue_app
    with TestClient(application, base_url="https://testserver") as capital:
        assert login(capital, CAPITAL_USER) == DIALOGUE
        home = capital.get(DIALOGUE)
        assert "Förslag på frågor" in home.text
        scope = home.context["suggestions"]["scope"]
        path = f"{DIALOGUE}/{home.context['conversation_id']}"
        form = {"csrf_token": home.context["area_csrf"], "submission_key": home.context["submission_key"],
                "message": "Vilka källor kan du använda för rapportanalysen?"}
        assert capital.post(path, headers=ORIGIN, data=form | {"csrf_token": "fel"}).status_code == 403
        assert capital.post(path, headers=ORIGIN, data=form | {"message": "Utgå från 199001011234"}).status_code == 422
        fake.queue(*_capital_answer("read_capital_market", "Det finns underlag med begränsad källrätt."))
        result = capital.post(path, headers=ORIGIN, data=form)
        assert result.status_code == 200 and "Det finns underlag med begränsad källrätt." in result.text
        assert "Källtäckning för rapportanalysen" in result.text
        assert {tool.name for tool in fake.requests[0].tools} == set(READS)
        assert "Atlas Copcos Q3-rapport 2026" not in repr(fake.requests)
        assert result.context["dialogue"]["turns"][0]["status"] == "completed"
        assert capital.post(path, headers=ORIGIN, data=form, follow_redirects=False).status_code == 303
        assert len(fake.requests) == 2  # samma beställningsnyckel startar ingen ny körning
        assert f'href="{path}"' in capital.get(DIALOGUE).text
        assert capital.get("/forsakring/samtal").status_code == 403
    with TestClient(application, base_url="https://testserver") as another:
        login(another)
        another_home = another.get(DIALOGUE)
        assert another_home.status_code == 200
        assert another_home.context["suggestions"]["scope"] != scope
        assert another.get(path).status_code == 404


def test_capital_sidechat_uses_server_view_and_respects_removed_context(dialogue_app, config):
    application, fake = dialogue_app
    feed = json.loads(ATLAS_FIXTURE.with_name("capital_watch_demo.json").read_bytes())
    inputs = WatchInput.model_validate({"plan": feed["plan"], **feed["snapshots"]["first"]})
    watch = CapitalWatch(CapitalWorkspace(workspace_path(config.demo_path)))
    watch.run(atlas_access(CAPITAL_USER, "operator"), uuid4().hex, inputs)
    with TestClient(application, base_url="https://testserver") as capital:
        login(capital, CAPITAL_USER)
        scopes = set()
        for path, key in ((ROOT, "rapportanalys"), (ROOT + "/bevakning", "bevakning"),
                          (ROOT + "/order?dag=2026-10-28", "order:lista:2026-10-28")):
            page = capital.get(path)
            assert page.status_code == 200 and page.context["side"]["view"].key == key
            assert "vyns-kontext" in page.text
            scopes.add(page.context["side"]["suggestions"]["scope"])
        assert len(scopes) == 3
        order_view = page.context["side"]["ident"]
        order_form = {"csrf_token": page.context["area_csrf"], "submission_key": page.context["side"]["submission_key"],
                      "message": "Vilket läge visar vyn?", "vy": key, "ctx-kapitalunderlag": "1"}
        endpoint = f"{DIALOGUE}/{order_view}/vy"
        assert capital.post(endpoint, headers=ORIGIN, data=order_form | {"kassa": "999999"}).status_code == 400
        assert capital.post(endpoint, headers=ORIGIN, data=order_form | {"vy": "order:lista:2026-99-99"}).status_code == 400
        fake.queue(*_capital_answer("read_capital_portfolio", "Provportföljen lästes per 2026-10-28."))
        hx = ORIGIN | {"HX-Request": "true"}
        posted = capital.post(endpoint, headers=hx, data=order_form)
        assert posted.template.name == "partials/side_chat.html"
        rendered = capital.get(endpoint, params={"vy": key})
        assert "Provportföljen lästes per 2026-10-28." in rendered.text
        assert "Portfölj och provdag" in rendered.text
        assert "2026-10-28" in repr(fake.requests[0])

        watch_page = capital.get(ROOT + "/bevakning")
        side = watch_page.context["side"]
        fake.queue(*_capital_answer(WATCH, "En händelse väntar på uppföljning."))
        unselected = capital.post(f"{DIALOGUE}/{side['ident']}/vy", headers=ORIGIN, data={
            "csrf_token": watch_page.context["area_csrf"], "submission_key": side["submission_key"],
            "vy": "bevakning", "message": "Hur ser bevakningen ut?",
        })
        assert "En händelse väntar på uppföljning." in unselected.text
        assert unselected.context["dialogue"]["turns"][0]["context"] == []
        assert "Kontots bevakning i Demo" not in repr(fake.requests[-2])
        assert "q3-2026" not in repr(fake.requests[-1])

    console = application.state.capital_dialogue
    ident = uuid4().hex
    turn = console.submit(ident, "En fråga att avbryta.", actor=Actor.human(CAPITAL_USER), key=uuid4().hex)
    console.interrupt(ident, turn, Actor.human(CAPITAL_USER))
    console.process(turn)
    assert console.view(ident, Actor.human(CAPITAL_USER))["turns"][0]["status"] == "interrupted"
    assert len(fake.requests) == 4
    with TestClient(app(replace(config, database="lakebase")), base_url="https://testserver") as outside_demo:
        login(outside_demo, CAPITAL_USER)
        notice = outside_demo.get(DIALOGUE)
        assert notice.status_code == 503 and notice.template.name == "capital_lakebase.html"


def test_upload_requires_csrf_and_enforces_size(operator):
    csrf = operator.get(ROOT).context["operator_csrf"]
    url = ROOT + "/kallpaket"
    assert operator.post(url, headers=ORIGIN, data={"csrf_token": "fel"},
                         files={"manifest": ("a.json", b"{}")}).status_code == 403
    assert operator.post(url, headers=ORIGIN, data={"csrf_token": csrf},
                         files={"manifest": ("a.json", b"x" * (512 * 1024 + 9000))}).status_code == 413
    assert operator.post(url, headers=ORIGIN, data={"csrf_token": csrf},
                         files={"manifest": ("a.json", b"{}")}).status_code == 422

def test_start_is_idempotent_and_invalid_eps_can_be_corrected(operator):
    board = operator.get(ROOT).context
    data = {"csrf_token": board["operator_csrf"], "request_id": board["report_request_id"]}
    first = operator.post(ROOT + "/uppdrag", data=data, headers=ORIGIN, follow_redirects=False)
    again = operator.post(ROOT + "/uppdrag", data=data, headers=ORIGIN, follow_redirects=False)
    assert first.status_code == again.status_code == 303
    assert first.headers["Location"] == again.headers["Location"]
    assert len(operator.get(ROOT).context["listing"]) == 1
    assert submit_analysis(operator, first.headers["Location"], base_eps_next_12m_sek="ogiltigt").status_code == 422


def test_operator_can_prepare_approve_book_and_correct_diagnostic_order(operator):
    root = ROOT + "/order"
    start = operator.get(root)
    assert start.status_code == 200 and "Ombalansering" in start.text
    form = {"csrf_token": start.context["operator_csrf"], "request_id": start.context["rebalance_key"],
            "day": "2026-10-26", "mode": "rebalance", "reason": "Diagnostisk ombalansering."}
    created = operator.post(root, data=form, headers=ORIGIN, follow_redirects=False)
    assert created.status_code == 303, created.text
    path = created.headers["Location"]
    details = operator.get(path)
    group = details.context["group"]
    assert group.status == "proposed" and "Risk före och efter ordergruppen" in details.text
    decision = {"csrf_token": details.context["operator_csrf"], "basis": group.id,
                "outcome": "approved", "note": "Risk före och efter är granskad."}
    assert operator.post(path + "/beslut", headers=ORIGIN,
                         data=decision | {"basis": "0"*64}).status_code == 409
    assert operator.post(path + "/beslut", headers=ORIGIN, data=decision).status_code == 200
    pending = operator.get(path)
    assert pending.context["value"].reserved_cash_sek == Decimal("5068.08")
    execute = {"csrf_token": pending.context["operator_csrf"], "basis": group.id,
               "approval": pending.context["group"].events[1].checksum}
    assert operator.post(path + "/avslut", headers=ORIGIN, data=execute | {"approval": "0"*64}).status_code == 409
    assert operator.post(path + "/avslut", headers=ORIGIN, data=execute).status_code == 200
    booked = operator.get(path)
    assert "Utförandekvittens" in booked.text and booked.context["value"].free_cash_sek == Decimal("5031.29")
    assert operator.get(path, params={"dag": "2026-10-29"}).context["value"].free_cash_sek == Decimal("9692.87")
    assert operator.post(path + "/avslut", headers=ORIGIN, data=execute).status_code == 200
    assert len(operator.get(path).context["group"].events) == 3
    corrected = operator.post(path + "/ratta", headers=ORIGIN, data={
        "csrf_token": booked.context["operator_csrf"], "basis": group.id,
        "execution": booked.context["group"].events[-1].checksum, "day": "2026-10-27",
        "reason": "Rättelse i det isolerade provet.",
    })
    assert corrected.status_code == 200 and corrected.context["value"].free_cash_sek == Decimal("10000")
    assert "Utförandekvittens" in corrected.text and "Rättelse i det isolerade provet" in corrected.text


def test_order_direct_links_require_capital_area_and_demo_for_order_details(operator, config):
    root = ROOT + "/order"
    assert operator.get(root + "/" + "0"*64).status_code == 404
    with TestClient(app(config), base_url="https://testserver") as visitor:
        assert visitor.get(root, follow_redirects=False).status_code == 303
        login(visitor, "handlaggare")
        assert visitor.get(root).status_code == 403
    with TestClient(app(replace(config, database="lakebase")), base_url="https://testserver") as production:
        login(production)
        order = production.get(root, follow_redirects=False)
        assert order.status_code == 303 and order.headers["location"] == ROOT + "#periodens-affarer"
        assert production.get(root + "/" + "0" * 64).status_code == 403

def test_morgonbevakning_visar_tackning_och_varaktig_uppfoljning(operator, config):
    from uuid import uuid4

    from capital.watch import CapitalWatch, WatchInput
    from services.errors import ConflictError

    feed = json.loads(ATLAS_FIXTURE.with_name("capital_watch_demo.json").read_bytes())
    workspace = CapitalWorkspace(workspace_path(config.demo_path))
    watch = CapitalWatch(workspace)
    reader = atlas_access("karl", "operator")
    path = ROOT + "/bevakning"

    def run(snapshot, key=None):
        inputs = WatchInput.model_validate({"plan": feed["plan"], **feed["snapshots"][snapshot]})
        return watch.run(reader, key or uuid4().hex, inputs)

    def act(action, **fields):
        return operator.post(path + "/" + action, headers=ORIGIN, follow_redirects=False, data={
            "csrf_token": operator.get(path).context["operator_csrf"], **fields,
        })

    key = uuid4().hex
    first = run("first", key)
    assert run("first", key) == first
    with pytest.raises(ConflictError):
        run("outage", key)
    assert first["state"] == "complete"
    event, = watch.overview(reader)["events"]
    assert first["new_events"] == [event["id"]]
    assert {ref["source"] for ref in event["references"]} == {"issuer", "exchange"}
    assert act("folj-upp", plan=first["plan"], event_id=event["id"]).status_code == 303
    assert "Uppföljd" in operator.get(path).text
    assert act("pausa").status_code == 303
    with pytest.raises(ConflictError, match="pausad"):
        run("outage")
    assert "Bevakningen är pausad" in operator.get(path).text
    assert act("ateruppta").status_code == 303
    outage = run("outage")
    assert outage["new_events"] == [] and outage["state"] == "partial"
    assert outage["coverage"]["exchange"]["through"] == "2026-10-22"
    assert "Otillgänglig" in operator.get(path).text
    gap = run("gap")
    assert gap["coverage"]["exchange"]["state"] == "gap"
    assert "Lucka i källan" in operator.get(path).text
    recovered = run("catchup")
    assert recovered["state"] == "complete" and len(recovered["new_events"]) == 1
    assert len(watch.overview(reader)["events"]) == 2
    assert watch.overview(reader)["events"][1]["handled_at"]
    empty = run("empty")
    assert empty["state"] == "complete" and empty["new_events"] == []
    assert "Full täckning" in operator.get(path).text
    assert watch.overview(atlas_access("other", "operator"))["events"] == []
