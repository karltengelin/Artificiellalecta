"""Handläggarens samtal, sidochattar och beslutskort i webben (projekt 12 steg 5, B-063) – skriptad modell."""

import json
from pathlib import Path

import pytest
import yaml
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import select

from agents.case_workspace import CaseWorkspace
from agents.handler_dialogue import HandlerDialogue
from ai.providers.fake import FakeProvider, text_result, tool_call_result
from models import CaseWork, TeamTurn
from services import Actor, OperationContext, ServiceLayer
from tests.test_agents_loop import ai_client
from web.agent import CaseAgent
from web.operator_auth import OperatorAuth

PASSWORD = "syntetisk-handlaggarfras"
ORIGIN = {"Origin": "https://testserver"}
HUMAN = Actor.human("karl")


def answer(summary="Svar.", subjects=()):
    return text_result(json.dumps({"status": "answered", "summary": summary, "questions": [], "limitations": [],
                                   "subjects": list(subjects)}, ensure_ascii=False))


def call(name, data, call_id=None, reason=None):
    return tool_call_result(name, {"data": data, "reason": reason}, call_id=call_id or name)


@pytest.fixture
def handler(web, tmp_path):
    fake = FakeProvider()
    rules = web.service.rules
    agent = CaseAgent(agent_service_factory=lambda: ServiceLayer(
        session_factory=web.session_factory, validation_session_factory=web.session_factory,
        agent_role="agent_forsakring", rules=rules), simulated_role=True,
        ai_factory=lambda: ai_client(fake), journal_dir=tmp_path / "runs")
    workspace = CaseWorkspace.build(web.service, agent)
    web.app.state.case_workspace = workspace
    web.app.state.handler_dialogue = HandlerDialogue(web.service, agent, workspace)
    web.app.state.operator_auth = OperatorAuth("karl", PasswordHasher().hash(PASSWORD))
    with TestClient(web.app, base_url="https://testserver") as http:
        login = http.get("/logga-in")
        http.post("/logga-in", data={"username": "karl", "password": PASSWORD,
                                     "csrf_token": login.context["session_csrf"]}, headers=ORIGIN)
        web.http, web.fake, web.workspace = http, fake, workspace
        yield web


def person(web):
    listing = web.service.execute("list_insured_persons", OperationContext(actor=HUMAN), {"page": 1}).output
    return next(p for p in listing.persons if p.policies)


def test_startsidan_ar_samtalet_och_svaret_sparas_med_underlag(handler):
    http = handler.http
    page = http.get("/forsakring/samtal")
    assert page.status_code == 200 and "Handlägg löneunderlagen" in page.text and page.context["available"]
    handler.fake.queue(call("list_cases", {"status": "active"}), answer("Det finns aktiva ärenden att ta."))
    ident = page.context["conversation_id"]
    form = {"message": "Vilka ärenden är öppna?", "submission_key": page.context["submission_key"],
            "csrf_token": page.context["operator_csrf"]}
    assert http.post(f"/forsakring/samtal/{ident}", data={**form, "actor": "annan"}, headers=ORIGIN).status_code == 400
    posted = http.post(f"/forsakring/samtal/{ident}", data=form, headers=ORIGIN)
    assert posted.status_code == 200 and "Det finns aktiva ärenden att ta." in posted.text
    assert "Ärendelistan" in posted.text and "Fortsätt samtalet" in posted.text
    assert posted.headers["cache-control"] == "no-store"


def test_sidochatten_i_forsakradvyn_laser_bara_den_personen(handler):
    http, row = handler.http, person(handler)
    pnr = row.personal_id_number
    page = http.get(f"/forsakrade/{pnr}")
    side = page.context["side"]
    assert 'id="sidechat"' in page.text and "Fråga handläggaragenten om vyn" in page.text
    # Vyernas breda tabeller får full bredd tills handläggaren öppnar chatten; valet sparas per team
    assert 'actuary-body--side is-closed" data-sidechat-host data-sidechat-store="certa-sidochatt-dold-forsakring"' in page.text
    assert side["machine"]["nyckel"] == f"forsakrad:{pnr}" and side["root"] == "/forsakring/samtal"
    assert [i.id for i in side["view"].items] == ["person", "forsakringar"]
    assert "@" not in json.dumps(side["machine"], ensure_ascii=False)  # inga kontaktuppgifter i kontexten
    url = f"/forsakring/samtal/{side['ident']}/vy"
    form = {"csrf_token": page.context["operator_csrf"], "submission_key": side["submission_key"],
            "vy": side["view"].key, "message": "Stämmer försäkringarna?", "ctx-person": "1"}
    assert http.post(url, data={**form, "vy": "forsakrad:../x"}, headers=ORIGIN).status_code == 404
    assert http.post(url, data={**form, "ctx-annat": "1"}, headers=ORIGIN).status_code == 400
    handler.fake.queue(call("get_insured_overview", {"personal_id_number": pnr}), answer("Försäkringarna stämmer."))
    posted = http.post(url, data=form, headers={**ORIGIN, "HX-Request": "true"})
    assert posted.status_code == 200 and "Stämmer försäkringarna?" in posted.text
    (turn,) = handler.app.state.handler_dialogue.view(side["ident"], HUMAN)["turns"]
    assert turn["status"] == "completed" and turn["subject"] == pnr
    assert turn["context"] == [{"id": "person", "label": "Den försäkrade"}]
    tools = {t.name for t in handler.fake.requests[0].tools}
    assert "get_insured_overview" in tools and "start_case_work" not in tools
    assert "Vyns kontext" in handler.fake.requests[0].messages[0].text


def test_listvyerna_har_sidochatt_och_kallorna_ar_agentlasbara(handler):
    from web.view_context import HANDLER_SOURCES

    http = handler.http
    assert http.get("/arenden").context["side"]["machine"]["nyckel"] == "arenden:aktiva"
    assert http.get("/arenden?status=uppfoljning").context["side"] is None
    assert http.get("/forsakrade").context["side"]["machine"]["nyckel"] == "forsakrade"
    assert http.get("/forsakrade?q=a").context["side"] is None
    assert http.get("/premier").context["side"]["machine"]["nyckel"] == "premier"
    register = yaml.safe_load(Path("src/services/access_register.yaml").read_text(encoding="utf-8"))
    flat = {name: level for section in register.values() if isinstance(section, dict)
            for name, level in section.items()}
    assert {name: flat.get(name) for name in HANDLER_SOURCES} == dict.fromkeys(HANDLER_SOURCES, "AGENT")


def create_case(handler, pnr, salary="41000"):
    overview = handler.service.execute("get_insured_overview", OperationContext(actor=HUMAN),
                                       {"personal_id_number": pnr}).output
    return handler.service.execute("create_case", OperationContext(actor=HUMAN, reason="Syntetiskt underlag"), {
        "case_type": "salary_report", "personal_id_number": pnr, "employer_org_number": overview.employer.org_number,
        "period_month": "2026-09-01", "received_date": "2026-10-05", "source_reference": "LON-2026-09",
        "details": {"pensionable_salary_sek": salary, "kind": "new", "corrects_version": None,
                    "source": "employer"}}).output.case_number


def test_agenten_startar_arendeuppdrag_och_svaret_lankar_arendet(handler):
    http, row = handler.http, person(handler)
    number = create_case(handler, row.personal_id_number)
    page = http.get("/forsakring/samtal")
    handler.fake.queue(call("start_case_work", {"case_number": number}, reason="Handläggaren bad om det"),
                       answer(f"Jag har startat {number}.", subjects=[number]),
                       call("get_case", {"case_number": number}),
                       text_result(json.dumps({"status": "answered", "summary": "Underlaget är komplett.",
                                               "questions": [], "limitations": []})))
    ident = page.context["conversation_id"]
    posted = http.post(f"/forsakring/samtal/{ident}", headers=ORIGIN, data={
        "message": f"Handlägg {number}.", "submission_key": page.context["submission_key"],
        "csrf_token": page.context["operator_csrf"]})
    assert posted.status_code == 200 and f'href="/arenden/{number}"' in posted.text and "Ärendeuppdrag" in posted.text
    assert f"Startade ärendeuppdrag · {number} · startat i ärendets kö" in posted.text
    with handler.session_factory() as session:
        work = session.scalar(select(CaseWork).where(CaseWork.case_number == number))
        assert work.mode == "handle" and work.submitted_by == "handler_dialogue:karl"
        assert session.scalar(select(TeamTurn.result)).get("case_works") == [work.id]
    assert "Underlaget är komplett." in http.get(f"/arenden/{number}").text


def test_beslutskortet_i_arendet_avgor_samma_forslag_som_kon(handler):
    from models import ApprovalRequestRecord, SalaryReport

    http = handler.http
    with handler.session_factory() as session:
        proposal = session.scalar(select(ApprovalRequestRecord).where(
            ApprovalRequestRecord.operation == "register_salary_report"))
        pnr = proposal.input["personal_id_number"]
    number = create_case(handler, pnr, salary="46500.00")
    with handler.session_factory() as session:  # demoförslaget hör till ärendet
        session.get(ApprovalRequestRecord, proposal.id).case_id = number
    case_page = http.get(f"/arenden/{number}")
    assert "Väntar på ditt beslut" in case_page.text and "Handläggaragenten" in case_page.text
    assert f'action="/godkannanden/{proposal.id}/godkann"' in case_page.text
    assert f'action="/godkannanden/{proposal.id}/avsla"' in case_page.text
    assert 'name="ctx-forslag"' in case_page.text
    decided = http.post(f"/godkannanden/{proposal.id}/godkann", headers=ORIGIN,
                        data={"csrf_token": case_page.context["operator_csrf"], "note": "Kontrollerat"})
    assert decided.status_code == 200
    assert handler.service.approvals.get(proposal.id).status == "approved"
    with handler.session_factory() as session:
        assert session.scalar(select(SalaryReport.id).where(SalaryReport.source_reference == proposal.input.get(
            "source_reference"))) is not None


def test_arendevyns_sidochatt_skickar_etiketterna_byggda_pa_servern(handler):
    http, row = handler.http, person(handler)
    pnr = row.personal_id_number
    overview = handler.service.execute("get_insured_overview", OperationContext(actor=HUMAN),
                                       {"personal_id_number": pnr}).output
    number = handler.service.execute("create_case", OperationContext(actor=HUMAN, reason="Syntetiskt underlag"), {
        "case_type": "salary_report", "personal_id_number": pnr, "employer_org_number": overview.employer.org_number,
        "period_month": "2026-09-01", "received_date": "2026-10-05", "source_reference": "LON-2026-09",
        "details": {"pensionable_salary_sek": "41000", "kind": "new", "corrects_version": None,
                    "source": "employer"}}).output.case_number
    page = http.get(f"/arenden/{number}")
    assert f"Ärendet {number}" in page.text and 'name="ctx-arendet"' in page.text
    form = {"csrf_token": page.context["operator_csrf"], "submission_key": page.context["submission_key"],
            "instruction": "Vad saknas?", "mode": "assist", "ctx-arendet": "1"}
    assert http.post(f"/arenden/{number}/uppdrag", data={**form, "ctx-annat": "1"}, headers=ORIGIN).status_code == 422
    handler.fake.queue(call("get_case", {"case_number": number}),
                       text_result(json.dumps({"status": "answered", "summary": "Inget saknas.", "questions": [],
                                               "limitations": []})))
    assert http.post(f"/arenden/{number}/uppdrag", data=form, headers=ORIGIN).status_code == 200
    with handler.session_factory() as session:
        work = session.scalar(select(CaseWork).where(CaseWork.case_number == number))
    assert work.instruction.startswith("Vad saknas?\n\nVyns kontext")
    assert f"[Ärendet {number}] salary_report" in work.instruction and "41000" in work.instruction
