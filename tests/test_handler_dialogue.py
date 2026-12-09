"""Handläggarens samtal och automatiska avslut (projekt 12 steg 5, B-063) – inga riktiga modeller."""

import json
import uuid

import pytest
from sqlalchemy import select

from agents.handler_dialogue import HandlerDialogue
from ai.providers.fake import text_result, tool_call_result
from models import Case, CaseMessage, CaseWork, SalaryReport
from services import Actor, OperationContext
from services.errors import ConflictError, InvalidInputError, NotFoundError
from tests.case_work_helpers import (
    HUMAN,
    PERSON,
    create,
    make_workspace,
    proposal,
    read_case,
    register_previous,
    work,
)

OTHER = Actor.human("annan")


@pytest.fixture
def env(insurance_db, tmp_path):
    env = make_workspace(insurance_db.session_factory, tmp_path)
    env.dialogue = HandlerDialogue(env.trusted, env.agent, env.workspace)
    return env


def ask(env, message, ident=None, **kwargs):
    ident = ident or uuid.uuid4().hex
    turn = env.dialogue.submit(ident, message, actor=HUMAN, key=uuid.uuid4().hex, **kwargs)
    return ident, turn


def answer(summary="Svar.", subjects=(), status="answered"):
    return text_result(json.dumps({"status": status, "summary": summary, "questions": [], "limitations": [],
                                   "subjects": list(subjects)}))


def call(name, data, call_id=None, reason=None):
    return tool_call_result(name, {"data": data, "reason": reason}, call_id=call_id or name)


def tools(env, index=0):
    return {t.name for t in env.fake.requests[index].tools}


def turn_of(env, ident):
    return env.dialogue.view(ident, HUMAN)["turns"][-1]


def test_samtal_utan_person_far_listor_och_regler_men_inga_personlasningar(env):
    ident, turn = ask(env, "Vilka ärenden är öppna just nu?")
    env.fake.queue(call("list_cases", {"status": "open"}), answer("Det finns öppna ärenden i listan."))
    assert env.dialogue.process(turn)
    seen = tools(env)
    assert {"list_cases", "list_insured_persons", "list_invoices", "get_receivables", "start_case_work",
            "read_regulatory_document", "calculate_premium_preview"} <= seen
    assert not seen & {"get_insured_overview", "get_salary_reports", "register_salary_report",
                       "set_policy_paid_up", "correct_premium_transaction"}
    result = turn_of(env, ident)
    assert result["status"] == "completed" and result["result"]["summary"] == "Det finns öppna ärenden i listan."
    readings = result["result"]["output"]["evidence"]["readings"]
    assert [r["title"] for r in readings] == ["Ärendelistan"]


def test_nämnd_person_ger_lasscope_for_just_den_personen(env):
    ident, turn = ask(env, f"Hur ser löneunderlagen ut för {PERSON}?")
    env.fake.queue(call("get_insured_overview", {"personal_id_number": PERSON}),
                   answer("Personen är läst.", subjects=[PERSON]))
    assert env.dialogue.process(turn)
    assert {"get_insured_overview", "get_salary_reports"} <= tools(env)
    result = turn_of(env, ident)
    assert result["status"] == "completed" and result["result"]["subject_used"] == PERSON
    assert f"Handläggaren har valt {PERSON}" in env.fake.requests[0].messages[0].text


def test_forsakringsnummer_och_foljdfraga_behaller_valet(env):
    ident, turn = ask(env, "Vad gäller för AL-000001?")
    env.fake.queue(call("get_insured_overview", {"personal_id_number": PERSON}), answer("Läst."))
    assert env.dialogue.process(turn)
    _, turn = ask(env, "Och premierna?", ident=ident)
    env.fake.queue(answer("Följdsvar."))
    assert env.dialogue.process(turn)
    assert "get_premium_history" in tools(env, -1)
    assert turn_of(env, ident)["result"]["subject_used"] == "AL-000001"


def test_flera_personer_ger_inget_personscope(env):
    ident, turn = ask(env, f"Jämför {PERSON} och 198001011234.")
    env.fake.queue(answer("Fråga om en i taget."))
    assert env.dialogue.process(turn)
    assert "get_insured_overview" not in tools(env)
    assert "flera personer" in env.fake.requests[0].messages[0].text


def test_modellen_kan_inte_lasa_annan_person_an_den_valda(env):
    ident, turn = ask(env, f"Berätta om {PERSON}.")
    env.fake.queue(call("get_insured_overview", {"personal_id_number": "198001011234"}),
                   call("get_insured_overview", {"personal_id_number": "198001011234"}, call_id="igen"),
                   call("get_insured_overview", {"personal_id_number": "198001011234"}, call_id="tredje"),
                   answer("Kunde inte läsa."))
    env.dialogue.process(turn)
    assert turn_of(env, ident)["result"].get("summary")
    with env.session_factory() as session:
        from models import OperationEventRecord

        rows = session.scalars(select(OperationEventRecord).where(
            OperationEventRecord.operation == "get_insured_overview",
            OperationEventRecord.actor_type == "agent")).all()
        assert all("198001011234" not in (r.detail or "") or r.outcome != "executed" for r in rows)


def test_utpekad_person_maste_ha_lasts_i_korningen(env):
    ident, turn = ask(env, "Vilka ärenden är öppna?")
    env.fake.queue(call("list_cases", {"status": "open"}),
                   answer("Se personen.", subjects=["198001011234"]),
                   answer("Se personen.", subjects=["198001011234"]),
                   answer("Se personen.", subjects=["198001011234"]))
    env.dialogue.process(turn)
    result = turn_of(env, ident)
    assert result["status"] == "needs_human"
    assert any("198001011234 har inte lästs" in u for u in result["result"]["uncertainties"])


def test_agenten_startar_arendeuppdrag_som_kors_av_arendets_handlaggning(env):
    number = create(env)
    ident, turn = ask(env, f"Handlägg {number}.")
    env.fake.queue(call("start_case_work", {"case_number": number}, reason="Handläggaren bad om det"),
                   answer(f"Jag har startat handläggningen av {number}.", subjects=[number]),
                   read_case(number), proposal())
    assert env.dialogue.process(turn)
    with env.session_factory() as session:
        row = session.scalar(select(CaseWork).where(CaseWork.case_number == number))
    assert row.mode == "handle" and row.submitted_by == "handler_dialogue:karl"
    assert row.status == "waiting_approval"  # policyn kräver granskning (B-043)
    view = turn_of(env, ident)
    assert [w["case_number"] for w in view["works"]] == [number]
    assert view["result"]["case_works"] == [row.id]
    titles = [r["title"] for r in view["result"]["output"]["evidence"]["readings"]]
    assert titles == [f"Startade ärendeuppdrag · {number}"]


def test_sidochatt_i_forsakradvyn_far_inga_skrivverktyg(env):
    ident, turn = ask(env, "Stämmer premierna?", subject=PERSON, allow_work=False)
    env.fake.queue(answer("Läst."))
    assert env.dialogue.process(turn)
    assert "start_case_work" not in tools(env) and "get_premium_history" in tools(env)


def test_samtalet_tillhor_handlaggaren_och_ogiltiga_val_nekas(env):
    ident, turn = ask(env, "Hej")
    with pytest.raises(NotFoundError):
        env.dialogue.view(ident, OTHER)
    with pytest.raises(InvalidInputError):
        ask(env, "Hej", subject="Robert'); DROP")
    with pytest.raises(ConflictError):
        env.dialogue.submit(ident, "Igen", actor=HUMAN, key=uuid.uuid4().hex)  # föregående pågår
    env.dialogue.interrupt(ident, turn, HUMAN)
    assert turn_of(env, ident)["status"] == "interrupted"
    assert env.dialogue.listing(OTHER) == [] and len(env.dialogue.listing(HUMAN)) == 1


# --- B-063 H9: avslut utan godkännande ---------------------------------------------------------------


@pytest.fixture
def auto(insurance_db, tmp_path):
    return make_workspace(insurance_db.session_factory, tmp_path, automatic=True)


def handle(env, number):
    ident = env.workspace.submit(number, "Handlägg", actor=HUMAN, key=uuid.uuid4().hex, mode="handle")
    return ident


def test_dubblett_stangs_utan_modell(auto):
    register_previous(auto, salary="81000", month="2025-10-01")
    number = create(auto)
    ident = handle(auto, number)
    assert auto.workspace.process(ident)
    assert work(auto, ident).status == "completed" and auto.fake.requests == []
    with auto.session_factory() as session:
        case = session.scalar(select(Case).where(Case.case_number == number))
        assert case.status == "closed" and case.outcome == "no_action"


@pytest.mark.parametrize(("previous", "salary", "automatic"), [
    ("80000", "81000", True), ("80000", "97000", False), ("80000", "60000", False)])
def test_ny_rapport_inom_tjugo_procent_avslutas(auto, previous, salary, automatic):
    register_previous(auto, salary=previous)
    number = create(auto, details={"pensionable_salary_sek": salary, "kind": "new", "corrects_version": None,
                                   "source": "employer"})
    ident = handle(auto, number)
    auto.fake.queue(read_case(number), proposal(salary=salary))
    assert auto.workspace.process(ident)
    assert work(auto, ident).status == ("completed" if automatic else "waiting_approval")


def test_manuellt_underlag_granskas_alltid(auto):
    register_previous(auto)
    number = create(auto, details={"pensionable_salary_sek": "81000", "kind": "new", "corrects_version": None,
                                   "source": "manual"})
    ident = handle(auto, number)
    auto.fake.queue(read_case(number), proposal())
    auto.workspace.process(ident)
    assert work(auto, ident).status == "waiting_approval"


def test_vart_tionde_automatiska_avslut_blir_stickprov(auto):
    register_previous(auto)
    number = create(auto)
    ident = handle(auto, number)
    auto.fake.queue(read_case(number), proposal())
    auto.workspace.process(ident)
    result = work(auto, ident).result
    assert result.get("automatic") and result.get("sample_review")  # första avslutet granskas
    assert number in auto.workspace.samples()
    revision = work(auto, ident).revision
    auto.workspace.action(number, ident, "sample_reviewed", actor=HUMAN, revision=revision)
    assert number not in auto.workspace.samples()
    with auto.session_factory() as session:
        assert session.scalar(select(SalaryReport.id).limit(1)) is not None
        assert any("stickprov" in m.author for m in session.scalars(select(CaseMessage)))
