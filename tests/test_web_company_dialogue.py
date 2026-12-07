"""Projekt 12 steg 2 (B-062 G9–G11): operatörens dialogyta ovanpå bolagsorkestratörens uppdrag."""

from dataclasses import replace
from datetime import date, datetime
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from agents.company_capabilities import APPROVE_INTERPRETATION
from services.operations import common
from tests.flow_helpers import call
from tests.test_company_missions import (
    OPERATOR,
    ORIGIN,
    PASSWORD,
    Demo,
    answer,
    hidden,
    interpretation,
    login,
    order,
    tool,
)
from web.app import create_app
from web.config import WebSettings
from web.routes.company_dialogue import ROOT, greeting


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "today", lambda: date(2026, 11, 15))
    settings = WebSettings(demo_path=tmp_path / "demo.db", allowed_hosts=("testserver",),
                           operator_password_hash=PasswordHasher().hash(PASSWORD))
    return Demo(settings, tmp_path).open()


def ask(demo, goal, *responses):
    demo.website(*responses)
    page = demo.web.get(ROOT)
    response = demo.web.post(ROOT, headers=ORIGIN, data={
        "csrf_token": hidden(page, "csrf_token"), "key": hidden(page, "key"), "goal": goal})
    assert response.status_code == 303, response.text
    demo.url = response.headers["location"]
    return demo.url


def test_startsidan_ar_en_dialog_med_forslag_och_vantande_beslut(demo):
    page = demo.web.get(ROOT)
    assert page.status_code == 200 and page.template.name == "company_dialogue.html"
    assert f", {OPERATOR.id}" in page.text and 'name="goal"' in page.text and 'action="/samtal"' in page.text
    assert page.text.count("data-suggest=") == 4 and "K-SIM-PARAM-2027" in page.text
    assert 'class="sidebar__new"' in page.text and "Senaste samtal" not in page.text
    assert 'href="/central"' in page.text, "Bolagsläget ligger kvar som vy i menyn"
    demo.pilot.ai = None
    assert "Nya samtal är avstängda" in demo.web.get(ROOT).text
    assert greeting(datetime(2026, 12, 7, 8)) == "God morgon" and greeting(datetime(2026, 12, 7, 20)) == "God kväll"


def test_fragan_kors_i_bakgrunden_och_samtalet_fortsatter(demo):
    url = ask(demo, "Vad anger försäkringsvillkoren?",
              call("read_regulatory_document", {"handle": "villkor"}, 1),
              answer("answered", sources=["villkor"], summary="Se de gällande villkoren för försäkringen."))
    assert url.startswith(ROOT + "/") and demo.state["status"] == "answered"
    page = demo.web.get(url)
    assert page.status_code == 200
    assert "Vad anger försäkringsvillkoren?" in page.text and "Se de gällande villkoren" in page.text
    assert "villkor ·" in page.text and 'hx-trigger="every 3s"' not in page.text
    assert f'href="{url}" aria-current="page"' in page.text, "samtalet listas under Senaste samtal"
    assert f'href="/central/fragor/{demo.ident}"' in page.text, "uppdragssidan har körspår och övertagande"

    demo.website(answer("needs_information", summary="Vilken del av garantin avses?"))
    response = demo.web.post(url, headers=ORIGIN, data={
        "csrf_token": hidden(page, "csrf_token"), "revision": demo.row["revision"], "key": uuid4().hex,
        "goal": "Utgå från produktregeln om garantin."})
    assert response.status_code == 303 and response.headers["location"] == url
    assert len(demo.state["briefs"]) == 2 and demo.state["status"] == "needs_information"
    page = demo.web.get(url)
    assert "Utgå från produktregeln" in page.text and "Vilken del av garantin avses?" in page.text
    assert "Svara i rutan nedan" in page.text


def test_flera_delar_kors_i_foljd_utan_klick(demo):
    ask(demo, "Utred källan K-SIM-PARAM-2027.", order(), answer(),
        *interpretation(),
        tool("status"), answer("needs_human", summary="Tolkningen behöver en mänsklig bedömning."))
    state = demo.state
    assert state["assignments"]["tolkning"]["status"] == "completed"
    assert len(state["runs"]) == 3 and state["status"] == "needs_human"
    page = demo.web.get(demo.url)
    assert "Compliance: Regeltolkning" in page.text and "3 körningar" in page.text
    assert "Behöver mänsklig bedömning" in page.text and "uppdragssidan" in page.text


def test_pagaende_arbete_uppdateras_och_saknar_inmatning(demo):
    row = demo.pilot.start(uuid4().hex, OPERATOR, "Vad anger försäkringsvillkoren?")
    page = demo.web.get(f"{ROOT}/{row['id']}")
    assert 'hx-trigger="every 3s"' in page.text and 'hx-select="#dialogue-main"' in page.text
    assert "Bolaget arbetar med frågan" in page.text and 'id="dialogue-follow"' not in page.text


def test_beslutskortet_anropar_samma_granskning_som_uppdragssidan(demo):
    demo.start()
    item = demo.interpret()
    demo.process(tool("status"), tool("review", review_kind=APPROVE_INTERPRETATION, basis=item["id"]),
                 answer(assignments=[item["id"]]))
    url = f"{ROOT}/{demo.ident}"
    page = demo.web.get(url)
    assert "Godkänn tolkning för analysmandat?" in page.text and "Väntar på dig" in page.text
    assert f'action="{url}/beslut"' in page.text and "K-SIM-PARAM-2027" in page.text
    review = demo.state["reviews"][0]
    assert 'class="sidebar__dot"' in page.text
    assert demo.web.post(f"{url}/beslut", headers=ORIGIN, data={
        "csrf_token": hidden(page, "csrf_token"), "revision": demo.row["revision"], "seen": "fel",
        "verdict": "approved"}).status_code == 409
    demo.pilot.ai = None  # beslutet kräver ingen modell; fortsättningen stannar utan körning
    response = demo.web.post(f"{url}/beslut", headers=ORIGIN, data={
        "csrf_token": hidden(page, "csrf_token"), "revision": demo.row["revision"], "seen": review["hash"],
        "verdict": "approved"})
    assert response.status_code == 303 and response.headers["location"] == url
    decision = demo.state["decisions"][0]
    assert decision["kind"] == APPROVE_INTERPRETATION and decision["decision"] == "approved"
    assert decision["by"] == OPERATOR.id and decision["basis"] == review["basis"] == item["id"]
    assert decision["basis_hash"] == demo.state["assignments"]["tolkning"]["result_hash"]
    page = demo.web.get(url)
    assert "Godkänn tolkning för analysmandat?" not in page.text
    assert f"Godkänn tolkning för analysmandat: <strong>godkänt</strong> av {OPERATOR.id}" in page.text and " UTC" in page.text


def test_dialogen_kraver_operatoren_och_formularskydd(demo):
    guest = TestClient(demo.app, base_url="https://testserver", follow_redirects=False)
    assert "Logga in som operatör" in guest.get(ROOT).text
    assert guest.post(ROOT, headers=ORIGIN, data={"key": uuid4().hex, "goal": "Fråga"}).status_code in (401, 403)
    row = demo.pilot.start(uuid4().hex, OPERATOR, "Vad anger försäkringsvillkoren?")
    assert guest.get(f"{ROOT}/{row['id']}").status_code == 401
    assert demo.web.post(ROOT, headers=ORIGIN, data={"csrf_token": "fel", "key": uuid4().hex,
                                                     "goal": "Fråga"}).status_code == 403
    assert demo.web.get(f"{ROOT}/{uuid4().hex}").status_code == 404


def test_samtalen_finns_i_demo_och_menyn_ar_densamma_i_test(demo):
    settings = replace(demo.settings, database="svc_test")
    other = TestClient(create_app(service=demo.app.state.service, settings=settings), base_url="https://testserver",
                       follow_redirects=False)
    login(other)
    page = other.get(ROOT)
    assert page.status_code == 200 and "Samtalen finns i Demo" in page.text and 'name="goal"' not in page.text
    assert 'class="sidebar__new"' in page.text
    assert other.get(f"{ROOT}/{uuid4().hex}").status_code == 404
