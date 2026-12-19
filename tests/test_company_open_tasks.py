"""D1: kontrakt för öppna uppdrag till aktuarie och compliance, och talkontrollen för svar från flera team.

Kontraktet är isolerat: proven anropar `company_open_tasks` direkt mot pilotens riktiga register, profiler och
harness med skriptade modellsvar. Ingen Lakebase och inga betalda modellanrop.
"""

import hashlib
import json
import re
from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from pydantic import ValidationError

from agents import compile_profile
from agents.assignments import run_assignment
from agents.company_capabilities import APPROVE_INTERPRETATION, interpretation_for
from agents.company_coordination import Coordination
from agents.company_open_tasks import (
    OPEN_EFFECTS,
    OPEN_INTAKE,
    OpenBrief,
    open_inputs,
    open_request,
    open_skills,
    stale_reasons,
)
from agents.company_tools import CoordinationInput
from agents.ecosystem import Limits
from agents.gateways import ReadRegulatoryDocumentInput
from agents.gateways.documents import DocumentGateway
from agents.loop import MAX_RESULT_CORRECTIONS
from agents.results import (
    _LOOSE_TEAM,
    OPEN_TASK,
    RESULT_SCHEMAS,
    _answer_texts,
    _in_texts,
    _unsupported,
)
from agents.run import RunStatus
from ai.providers.fake import text_result
from services import Actor, OperationContext
from services.errors import ConflictError, InvalidInputError
from services.operations import common
from tests.flow_helpers import call, impact_script
from tests.test_company_missions import (
    CHANGE,
    PASSWORD,
    SOURCE,
    Demo,
    actuarial_answer,
    answer,
    client,
    interpretation,
    order,
    tool,
)
from web.config import WebSettings


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "today", lambda: date(2026, 11, 15))
    settings = WebSettings(demo_path=tmp_path / "demo.db", allowed_hosts=("testserver",),
                           operator_password_hash=PasswordHasher().hash(PASSWORD))
    return Demo(settings, tmp_path).open()


INTERPRET = "interpret_rule"
GOAL = "Vad betyder den här källan för våra produktregler?"


def ident(name):
    return hashlib.md5(name.encode()).hexdigest()


def entry(name, *, team="aktuarie", capability=OPEN_TASK, status="completed", result_hash=None, **inputs):
    inputs.setdefault("references", [])
    inputs.setdefault("depends_on", [])
    return {"id": ident(name), "key": name, "brief": 1, "capability": capability, "team": team, "status": status,
            "result_hash": result_hash or f"hash-{name}", "inputs": inputs}


def state_of(*items, decisions=(), reviews=()):
    return {"briefs": [{"key": "k", "goal": "g"}], "assignments": {i["key"]: i for i in items},
            "decisions": list(decisions), "reviews": list(reviews)}


def brief(team="aktuarie", **data):
    return OpenBrief(key="uppdrag", target_team=team, **{"goal": GOAL, **data})


def check(demo, state, order_):
    pilot = demo.pilot
    return open_inputs(state, order_, gateways=pilot.gateways, ecosystem=pilot.eco, skills=pilot.skills,
                       services=pilot.team_services)


def run_open(demo, tmp_path, team, responses, **data):
    """Beställ ett öppet uppdrag och kör det genom harness med skriptade svar."""
    pilot = demo.pilot
    inputs, _, _ = check(demo, state_of(), brief(team, **data))
    service = pilot.team_services[team]
    request = open_request({"id": uuid4().hex, "team": team, "inputs": inputs}, Limits(),
                           ecosystem=pilot.eco, skills=pilot.skills, service=service)
    return run_assignment(client(*responses), pilot.eco, pilot.skills, service, request, gateways=pilot.gateways,
                          run_id=f"run-{uuid4().hex}", journal_dir=tmp_path / "runs")


def team_answer(status="answered", summary="Källan beskriver en ändrad premiesats.", *, questions=(), limitations=(),
                sources=(), suggest=()):
    return text_result(json.dumps({"status": status, "summary": summary, "questions": list(questions),
                                   "limitations": list(limitations), "source_handles": list(sources),
                                   "suggest_teams": list(suggest)}, ensure_ascii=False))


def read_source(handle=SOURCE, number=1):
    return call("read_regulatory_document", {"handle": handle, "section": None, "offset": 0}, number)


# --- Intagets stöd räknas fram ur profilen -------------------------------------------------------------------


def test_intaget_har_bara_aktuarie_och_compliance_och_verktygen_kommer_ur_profilen(demo):
    pilot = demo.pilot
    assert set(OPEN_INTAKE) == {"aktuarie", "compliance"}
    names = {team: open_skills(pilot.eco, pilot.skills, pilot.team_services[team], team) for team in OPEN_INTAKE}
    assert {"get_company_metrics", "get_valuation_close", "read_regulatory_document"} <= set(names["aktuarie"])
    assert {"read_regulatory_document", "get_product_parameters"} <= set(names["compliance"])
    forbidden = {"write_draft", "actuarial_workbench", "create_documentation", "estimate_parameter_change_impact",
                 "delegate_to_team", "delegate_to_specialist", "register_salary_report", "get_case"}
    assert not forbidden & (set(names["aktuarie"]) | set(names["compliance"]))
    for team, allowed in names.items():
        request = open_request({"id": uuid4().hex, "team": team, "inputs": check(demo, state_of(), brief(team))[0]},
                               Limits(), ecosystem=pilot.eco, skills=pilot.skills, service=pilot.team_services[team])
        profile = compile_profile(pilot.eco, pilot.skills, pilot.team_services[team], request=request)
        visible = profile.visible()
        # read_team_result ingår i profilen men visas bara i uppdrag med uttryckliga beroenden (D3)
        assert "read_team_result" in allowed
        assert {d.skill for d in visible} == set(allowed) - {"read_team_result"}
        assert all(d.kind in OPEN_EFFECTS and not d.pii and not d.parameter_mandate and not d.worklist_mandate
                   for d in visible)
        assert (profile.execution_scope_ref, profile.parameter_change_ref, profile.worklist_ref) == (None,) * 3
        assert not profile.delegation_targets and request.allowed_effects == OPEN_EFFECTS


@pytest.mark.parametrize("team", ["forsakring", "kapital", "kommunikation", "utveckling", "operator_central", "okand"])
def test_andra_team_tar_inte_emot_oppna_uppdrag(demo, team):
    with pytest.raises(InvalidInputError, match="tar inte emot öppna uppdrag"):
        check(demo, state_of(), brief(team))


def test_samma_ingang_for_okanda_fragestallningar_utan_ny_uppdragstyp(demo):
    goals = {"aktuarie": ["Hur har premieflödet utvecklats senaste kvartalet?",
                          "Vad säger det senaste kvartalsbokslutet om kapitalbufferten?"],
             "compliance": ["Påverkar en ändrad kommunikationstext våra produktregler?",
                            "Vilka villkor nämner uppskjutet uttag?"]}
    found = {check(demo, state_of(), brief(team, goal=goal))[1:] for team, texts in goals.items() for goal in texts}
    assert found == {(OPEN_TASK, "TeamAnswer")}
    assert "TeamAnswer" in RESULT_SCHEMAS


def test_skrivning_nekas_och_oppet_svar_ar_aldrig_beslutsgrund_for_verkstallighet(demo, tmp_path):
    write = call("write_draft", {"name": "utkast.md", "title": "Utkast", "content": "# Utkast"}, 1, "Försök")
    outcome = run_open(demo, tmp_path, "compliance", [write, team_answer("declined", "Nej.", limitations=["x"])])
    assert outcome.result.status != RunStatus.COMPLETED and not outcome.result.output
    assert not list((tmp_path / "runs").rglob("utkast.md"))
    done = entry("oppet", team="compliance", result_hash="h")
    state = state_of(done)
    with pytest.raises(InvalidInputError, match="färdigt tolkningsunderlag"):
        interpretation_for(state, ident("oppet"))
    with pytest.raises(InvalidInputError):
        Coordination(None, demo.pilot.gateways, "x", Actor.human("karl"), "run", teams=demo.pilot.teams).review(
            state, CoordinationInput(action="review", review_kind="prepare_parameter_activation", basis=ident("oppet")))


def test_beställningen_kan_inte_bära_mandat_verktyg_eller_schema():
    for extra in ("only_skills", "result_schema", "execution_scope_ref", "parameter_change_ref", "allowed_effects"):
        with pytest.raises(ValidationError):
            OpenBrief.model_validate({"key": "a", "target_team": "aktuarie", "goal": GOAL, extra: "x"})


# --- Referenser: åtkomst, tillhörighet och underlag ----------------------------------------------------------


def test_referens_binds_till_verklig_kalla_med_kontrollsumma(demo):
    inputs, capability, schema = check(demo, state_of(), brief("compliance", references=[SOURCE, SOURCE, "PR-ITP1-001"]))
    live = demo.pilot.gateways.regulatory.read_document
    assert [r["handle"] for r in inputs["references"]] == [SOURCE, "PR-ITP1-001"]
    assert all(r["sha256"] == live(ReadRegulatoryDocumentInput(
        handle=r["handle"])).document.sha256 for r in inputs["references"])
    assert (capability, schema) == (OPEN_TASK, "TeamAnswer")


@pytest.mark.parametrize("reference", ["Finns-inte-alls", ident("ett-deluppdrag"), "PR-ITP1-999"])
def test_referens_som_saknas_i_registret_nekas_aven_med_giltigt_format(demo, reference):
    with pytest.raises(InvalidInputError, match="finns inte eller kan inte läsas"):
        check(demo, state_of(), brief(references=[reference]))


@pytest.mark.parametrize("reference", ["../hemligt", "a b", "x" * 61, ""])
def test_referens_med_fel_format_nekas(reference):
    with pytest.raises(ValidationError):
        brief(references=[reference])


def test_team_utan_lasverktyg_for_kallor_far_inga_referenser(demo, monkeypatch):
    monkeypatch.setattr("agents.company_open_tasks.open_skills", lambda *args: ("get_company_metrics",))
    with pytest.raises(InvalidInputError, match="kan inte läsa källdokument"):
        check(demo, state_of(), brief(references=[SOURCE]))
    assert check(demo, state_of(), brief())[0]["references"] == []


@pytest.mark.parametrize("text", ["Gäller 19121212-1212?", "Se 191212121212", "<script>alert(1)</script>"])
def test_personuppgifter_och_exekverbart_innehall_nekas_i_alla_texter(demo, text):
    for field in ({"goal": text}, {"constraints": [text]}, {"expected_output": text}):
        with pytest.raises(InvalidInputError):
            check(demo, state_of(), brief(**field))


def test_replaces_och_depends_on_prövas_mot_uppdragets_egna_deluppdrag(demo):
    old, done, other = entry("gammal"), entry("klar"), entry("annat-team", team="compliance")
    running = entry("kor", status="running")
    typed = entry("tolkning", team="compliance", capability=INTERPRET)
    state = state_of(old, done, other, running, typed)

    inputs = check(demo, state, brief(replaces=ident("gammal"), depends_on=[ident("klar")]))[0]
    assert inputs["replaces"] == ident("gammal")
    assert inputs["depends_on"] == [
        {"id": ident("klar"), "result_hash": "hash-klar", "allowed_parts": ["facts", "sources"]}]

    nowhere = ident("finns-inte")
    for field, value in (("replaces", nowhere), ("replaces", ident("annat-team")), ("replaces", ident("tolkning"))):
        with pytest.raises(InvalidInputError):
            check(demo, state, brief(**{field: value}))
    with pytest.raises(ConflictError):
        check(demo, state, brief(replaces=ident("kor")))
    with pytest.raises(InvalidInputError, match="Beroendet finns inte"):
        check(demo, state, brief(depends_on=[nowhere]))
    with pytest.raises(InvalidInputError, match="inte färdigt"):
        check(demo, state, brief(depends_on=[ident("kor")]))
    with pytest.raises(InvalidInputError, match="bero på det det ersätter"):
        check(demo, state, brief(replaces=ident("gammal"), depends_on=[ident("gammal")]))


def test_ett_deluppdrag_som_ett_beslut_bygger_pa_kan_inte_ersattas(demo):
    old = entry("gammal")
    for decisions, reviews in (([{"basis": ident("gammal")}], []), ([], [{"basis": ident("gammal")}])):
        with pytest.raises(ConflictError, match="beslut eller en granskning"):
            check(demo, state_of(old, decisions=decisions, reviews=reviews), brief(replaces=ident("gammal")))


def test_ett_redan_ersatt_deluppdrag_kan_inte_ersattas_igen_eller_vara_beroende(demo):
    state = state_of(entry("gammal"), entry("ny", replaces=ident("gammal")))
    with pytest.raises(ConflictError, match="redan ersatt"):
        check(demo, state, brief(replaces=ident("gammal")))
    with pytest.raises(ConflictError, match="inaktuellt"):
        check(demo, state, brief(depends_on=[ident("gammal")]))


# --- Inaktuella resultat ---------------------------------------------------------------------------------------


def test_inaktuella_resultat_hittas_genom_ersattning_beroenden_och_andrade_kallor():
    old, new = entry("a"), entry("b", replaces=ident("a"))
    dependent = entry("c", depends_on=[{"id": ident("a"), "result_hash": "hash-a"}])
    chained = entry("d", depends_on=[{"id": ident("c"), "result_hash": "hash-c"}])
    fresh = entry("e", depends_on=[{"id": ident("b"), "result_hash": "hash-b"}])
    changed = entry("f", depends_on=[{"id": ident("b"), "result_hash": "tidigare-hash"}])
    reasons = stale_reasons(state_of(old, new, dependent, chained, fresh, changed))
    assert reasons == {
        ident("a"): f"ersatt av {ident('b')}",
        ident("c"): f"beror på inaktuellt {ident('a')}",
        ident("d"): f"beror på inaktuellt {ident('c')}",
        ident("f"): f"beroendets resultat {ident('b')} har ändrats",
    }
    assert stale_reasons(state_of(fresh, new)) == {}


def test_andrad_eller_saknad_kalla_gor_resultatet_och_dess_beroenden_inaktuella(demo):
    live = demo.pilot.gateways.regulatory
    sha = live.read_document(ReadRegulatoryDocumentInput(
        handle=SOURCE)).document.sha256
    base = entry("a", team="compliance", references=[{"handle": SOURCE, "sha256": sha, "version": None}])
    dependent = entry("b", depends_on=[{"id": ident("a"), "result_hash": "hash-a"}])
    assert stale_reasons(state_of(base, dependent), live) == {}
    stale = entry("a", team="compliance", references=[{"handle": SOURCE, "sha256": "0" * 16, "version": None}])
    assert stale_reasons(state_of(stale, dependent), live) == {
        ident("a"): f"källan {SOURCE} har ändrats", ident("b"): f"beror på inaktuellt {ident('a')}"}
    gone = entry("a", team="compliance", references=[{"handle": "Borttagen-1", "sha256": sha, "version": None}])
    assert "finns inte längre" in stale_reasons(state_of(gone), live)[ident("a")]


def test_inaktuell_status_ror_bara_aktuell_bestallningsversion():
    old = entry("a")
    old["brief"] = 0
    assert stale_reasons(state_of(old, entry("b", replaces=ident("a")))) == {}


# --- TeamAnswer genom harness ------------------------------------------------------------------------------------


def test_compliance_svarar_med_kalla_och_rekommenderar_team(demo, tmp_path):
    outcome = run_open(demo, tmp_path, "compliance", [
        read_source(),
        team_answer(sources=[SOURCE], suggest=["aktuarie", "kommunikation", "aktuarie"]),
    ], references=[SOURCE])
    assert outcome.result.status == RunStatus.COMPLETED, outcome.result
    out = outcome.result.output
    assert out["schema"] == "TeamAnswer"
    assert [s["handle"] for s in out["evidence"]["sources"]] == [SOURCE]
    # kommunikation har ingen aktiv profil men är ett giltigt team: mottagaren saknas, förslaget bevaras
    assert out["evidence"]["suggest_teams"] == ["aktuarie", "kommunikation"]
    assert "kommunikation" not in demo.pilot.eco.teams


def test_aktuarien_svarar_ur_lasning_med_tal_fran_lasningen(demo, tmp_path):
    count = demo.pilot.reading_service.execute(
        "get_company_metrics", OperationContext(actor=Actor.agent("actuary_agent")), {"month": "2026-10-01"},
    ).output.insured_count
    outcome = run_open(demo, tmp_path, "aktuarie", [
        call("get_company_metrics", {"month": "2026-10-01"}, 1),
        team_answer(summary=f"I oktober 2026 var {count} försäkrade registrerade."),
    ])
    assert outcome.result.status == RunStatus.COMPLETED, outcome.result
    assert [r["operation"] for r in outcome.result.output["evidence"]["readings"]] == ["get_company_metrics"]


def test_teamet_kan_avsta_efterfraga_information_eller_lamna_till_manniska(demo, tmp_path):
    cases = [
        team_answer("declined", "Frågan ligger utanför teamets mandat.", limitations=["Gäller kommunikation."],
                    suggest=["kommunikation"]),
        team_answer("needs_information", "Perioden är oklar.", questions=["Vilken månad avses?"]),
        team_answer("needs_human", "Underlaget räcker inte.", limitations=["Källan saknas."]),
    ]
    for response in cases:
        outcome = run_open(demo, tmp_path, "aktuarie", [response])
        assert outcome.result.status == RunStatus.COMPLETED, outcome.result
        assert outcome.result.output["result"]["status"] == json.loads(response.text)["status"]


@pytest.mark.parametrize("response, problem", [
    (team_answer("declined", "Nej."), "ett avstående kräver skälet"),
    (team_answer("needs_information", "Oklart."), "needs_information kräver minst en fråga"),
    (team_answer("answered", "Svar utan underlag."), "kräver minst en läst källa eller en läsning"),
    (team_answer("declined", "Nej.", limitations=["Utanför mandat."], suggest=["finns-inte"]), "finns inte bland bolagets team"),
    (team_answer("declined", "Nej.", limitations=["Utanför mandat."], suggest=["aktuarie"]), "eller är det egna teamet"),
])
def test_ogiltigt_teamsvar_blir_inte_ett_godkant_resultat(demo, tmp_path, response, problem):
    outcome = run_open(demo, tmp_path, "aktuarie", [response] * (MAX_RESULT_CORRECTIONS + 1))
    assert outcome.result.status == RunStatus.NEEDS_HUMAN and not outcome.result.output
    assert any(problem in note for note in outcome.result.uncertainties), outcome.result.uncertainties


def test_pahittat_tal_i_teamsvar_nekas_men_tal_ur_kallan_och_lasningen_godtas(demo, tmp_path):
    invented = team_answer(sources=[SOURCE], summary="Premiesatsen blir 8123 procent.")
    outcome = run_open(demo, tmp_path, "compliance",
                       [read_source(), *[invented] * (MAX_RESULT_CORRECTIONS + 1)], references=[SOURCE])
    assert outcome.result.status == RunStatus.NEEDS_HUMAN and not outcome.result.output
    assert any("talet 8123" in note for note in outcome.result.uncertainties), outcome.result.uncertainties
    source_text = demo.pilot.gateways.regulatory.read_document(
        ReadRegulatoryDocumentInput(handle=SOURCE)).text
    quoted = next(n for n in re.findall(r"(?<![\w.,-])\d{2,4}(?![\w.,-])", source_text))
    ok = run_open(demo, tmp_path, "compliance", [read_source(), team_answer(sources=[SOURCE], summary=f"Källan nämner {quoted}.")],
                  references=[SOURCE])
    assert ok.result.status == RunStatus.COMPLETED, ok.result.uncertainties


def test_teamsvar_utan_las_kalla_men_med_kalla_i_svaret_nekas(demo, tmp_path):
    response = team_answer(sources=[SOURCE])
    outcome = run_open(demo, tmp_path, "compliance", [response] * (MAX_RESULT_CORRECTIONS + 1))
    assert outcome.result.status == RunStatus.NEEDS_HUMAN
    assert any(f"källan {SOURCE} är inte läst" in note for note in outcome.result.uncertainties)


# --- Talkontrollen för svar som bygger på flera team ----------------------------------------------------------


def two_team_mission(demo, *, customer_impact=None, question=None):
    """Compliance tolkar en källa och aktuarien svarar på en öppen fråga i samma uppdrag."""
    count = demo.pilot.reading_service.execute(
        "get_company_metrics", OperationContext(actor=Actor.agent("actuary_agent")), {"month": "2026-10-01"},
    ).output.insured_count
    goal = "Hur stort var beståndet i oktober 2026?"
    demo.start("Utred källan och beståndet. Källa " + SOURCE)
    demo.process(tool("catalog"), order(), tool("order", target_team="aktuarie", key="fraga", goal=goal), answer())
    assert {i["status"] for i in demo.state["assignments"].values()} == {"queued"}
    runs = interpretation()
    if customer_impact:
        patched = json.loads(runs[-1].text)
        patched["customer_impact"] = customer_impact
        runs[-1] = text_result(json.dumps(patched, ensure_ascii=False))
    demo.process(*runs)
    summary = f"I oktober 2026 var {count} försäkrade registrerade."
    reply = actuarial_answer(summary)
    if question:
        reply = text_result(json.dumps({"status": "answered", "summary": summary, "questions": [question],
                                        "limitations": [], "analysis_refs": []}, ensure_ascii=False))
    demo.process(call("get_company_metrics", {"month": "2026-10-01"}, 1), reply)
    items = demo.state["assignments"]
    assert [items["tolkning"]["status"], items["fraga"]["status"]] == ["completed", "completed"]
    return count, [items["tolkning"]["id"], items["fraga"]["id"]]


def test_pahittat_tal_i_svar_fran_flera_team_nekas(demo):
    """Gap före D1: ett svar som hänvisade till både tolkning och aktuariesvar talkontrollerades inte alls."""
    count, refs = two_team_mission(demo)
    invented = answer("answered", assignments=refs,
                      summary=f"Aktuarien räknar {count} försäkrade och Compliance anger 7 nya villkor.")
    demo.process(tool("status"), *[invented] * (MAX_RESULT_CORRECTIONS + 1))
    stopped = demo.state["messages"][-1]["answer"]
    assert demo.state["status"] == "needs_human" and stopped["status"] == "needs_human" and not stopped["output"]
    assert any("talet 7 saknar stöd" in note and "teamens svar" in note for note in stopped["uncertainties"]), stopped


def test_tal_ur_bada_teamens_svar_godtas_i_samma_flerteamsuppdrag(demo):
    count, refs = two_team_mission(demo)
    supported = answer("answered", assignments=refs, summary=(
        f"Aktuarien bekräftar {count} försäkrade i oktober 2026. Compliance tolkar ändringen från 2027-01-01."))
    demo.process(tool("status"), supported)
    assert demo.state["status"] == "answered", demo.state["messages"][-1]["answer"]


@pytest.mark.parametrize("status, summary", [
    ("answered", "Ändringen berör 7 produktregler."),
    ("needs_information", "Vilket av de 7 villkoren avses?"),
])
def test_pahittat_tal_nekas_aven_nar_svaret_bara_bygger_pa_en_tolkning_eller_inte_ar_klart(demo, status, summary):
    _, refs = two_team_mission(demo)
    response = answer(status, assignments=refs[:1] if status == "answered" else refs, summary=summary)
    demo.process(tool("status"), *[response] * (MAX_RESULT_CORRECTIONS + 1))
    assert demo.state["status"] == "needs_human"
    assert any("talet 7 saknar stöd" in note for note in demo.state["messages"][-1]["answer"]["uncertainties"])


# --- D2: vad som får räknas som stöd, och hur tal matchas -------------------------------------------------------


def test_bara_kontrollerad_text_ger_stod_inte_fragor_osakerheter_eller_forslag():
    view = {"result": {"status": "declined", "summary": "Avstår.", "questions": ["Avser du 4711 kr?"],
                       "limitations": ["Gäller 8 månader."], "suggest_teams": ["kommunikation"],
                       "source_handles": ["PR-ITP1-001"], "analysis_refs": ["abc123"]}}
    assert _answer_texts(view) == ["Avstår.", "Gäller 8 månader."]
    interpretation_view = {"result": {
        "summary": "Berör 4711 försäkrade.", "customer_impact": "Berör 4711 försäkrade.",
        "uncertainties": ["Kanske 4711."], "effective_on": "2027-01-01",
        "parameter_changes": [{"key": "premium_rate_low", "current_value": "0.045", "new_value": "0.05",
                               "valid_from": "2027-01-01", "rule_id": "PR-ITP1-001", "rationale": "4711"}]}}
    texts = " ".join(_answer_texts(interpretation_view))
    assert "0.05" in texts and "2027-01-01" in texts and "4711" not in texts


@pytest.mark.parametrize("claimed, source, supported", [
    ("45", "satsen är 0,045", False), ("0.04", "satsen är 0,045", False), ("0,045", "satsen är 0.045", True),
    ("169 000", "volymen var 1 169 000 kr", False), ("1 169 000", "volymen var 1 169 000 kr", True),
    ("1169000", "volymen var 1 169 000 kr", True), ("169", "volymen var 1 169 000 kr", False),
    ("5", "satsen är 0,05", False), ("0,05", "satsen är 0,05", True), ("0.5", "satsen är 0,05", False),
    ("5", "satsen är 5 procent", True), ("2027-01-01", "från 2027-01-01", True),
    ("2027-01", "från 2027-01-01", False), ("2027-01-02", "från 2027-01-01", False), ("7", "PR-ITP1-007 och ITP1", False),
])
def test_talmatchning_godtar_bara_hela_tal_med_samma_varde_och_ingen_enhetsomvandling(claimed, source, supported):
    assert _in_texts(claimed, [source]) is supported


def test_strukturella_och_fasta_tal_godtar_inte_pahittade_belopp():
    empty = (set(), set())
    # utan mått: strukturella och fasta tal får stå
    assert _unsupported(["Under 12 månader och högst 100 poster, 10 av 11 delar."], *empty, loose=_LOOSE_TEAM) == []
    # med mått: samma tal måste finnas som värde i en läsning
    for text, bad in (("Premien var 12 kr.", "12"), ("Kostnaden blev 10 procent.", "10"), ("Totalt 100 försäkrade.", "100"),
                      ("Volymen är 9 miljoner.", "9"), ("Satsen är 1 %.", "1"), ("Värdet är 11 SEK.", "11")):
        assert _unsupported([text], *empty, loose=_LOOSE_TEAM) == [bad], text
        assert _unsupported([text], {Decimal(bad)}, set(), loose=_LOOSE_TEAM) == [], text
    # en del av ett datum ger inte stöd för ett belopp med samma siffror
    assert _unsupported(["Kostnaden var 26 kr."], set(), {date(2026, 10, 26)}) == ["26"]
    assert _unsupported(["Den 26 oktober 2026."], set(), {date(2026, 10, 26)}) == []


@pytest.mark.parametrize("response, number", [
    (team_answer("declined", "Avstår: gäller 8123 kr.", limitations=["Utanför mandat."]), "8123"),
    (team_answer("declined", "Nej.", limitations=["Osäkert, cirka 8123 försäkrade."]), "8123"),
    (team_answer("needs_information", "Oklart, 8123 kr?", questions=["Vilken månad?"]), "8123"),
    (team_answer("declined", "Avstår.", limitations=["Utanför mandat. Kostnad 12 kr."]), "12"),
])
def test_obekraftat_tal_i_avstaende_osakerhet_eller_komplettering_nekas_i_teamsvaret(demo, tmp_path, response, number):
    outcome = run_open(demo, tmp_path, "aktuarie", [response] * (MAX_RESULT_CORRECTIONS + 1))
    assert outcome.result.status == RunStatus.NEEDS_HUMAN
    assert any(f"talet {number}" in note for note in outcome.result.uncertainties), outcome.result.uncertainties


def test_tal_i_en_fraga_ar_obekraftat_och_blir_aldrig_stod(demo, tmp_path):
    asking = team_answer("needs_information", "Perioden är oklar.", questions=["Avser du 4711 kr?"])
    outcome = run_open(demo, tmp_path, "aktuarie", [asking])
    assert outcome.result.status == RunStatus.COMPLETED
    assert _answer_texts({"result": outcome.result.output["result"]}) == ["Perioden är oklar."]


@pytest.mark.parametrize("hook", [{"question": "Avser du 4711 försäkrade?"},
                                  {"customer_impact": "Ändringen berör 4711 försäkrade."}])
def test_orkestratorn_kan_inte_stodja_ett_tal_pa_en_fraga_eller_fri_text_i_ett_delsvar(demo, hook):
    _, refs = two_team_mission(demo, **hook)
    claim = answer("answered", assignments=refs, summary="Ändringen berör 4711 försäkrade.")
    demo.process(tool("status"), *[claim] * (MAX_RESULT_CORRECTIONS + 1))
    stopped = demo.state["messages"][-1]["answer"]
    assert stopped["status"] == "needs_human"
    assert any("talet 4711 saknar stöd" in note for note in stopped["uncertainties"]), stopped


def test_orkestratorn_far_inte_omvandla_procent_och_decimaler(demo):
    _, refs = two_team_mission(demo)
    for summary in ("Premiesatsen blir 5 procent.", "Premiesatsen blir 4,5 procent."):
        claim = answer("answered", assignments=refs[:1], summary=summary)
        demo.process(tool("status"), *[claim] * (MAX_RESULT_CORRECTIONS + 1))
        assert demo.state["status"] == "needs_human", summary
        assert any("saknar stöd" in note for note in demo.state["messages"][-1]["answer"]["uncertainties"])
        _, refs = two_team_mission(demo)
    ok = answer("answered", assignments=refs[:1], summary="Premiesatsen går från 0,045 till 0,05 den 2027-01-01.")
    demo.process(tool("status"), ok)
    assert demo.state["status"] == "answered", demo.state["messages"][-1]["answer"]


def test_premieeffekt_behaller_strangare_regel_aven_for_tal_som_star_i_tolkningen(demo):
    demo.start()
    item = demo.interpret()
    demo.process(tool("status"), tool("review", review_kind=APPROVE_INTERPRETATION, basis=item["id"]),
                 answer(assignments=[item["id"]]))
    demo.decide()
    demo.process(tool("catalog"), tool("order", target_team="aktuarie", key="premie", basis=item["id"]), answer())
    demo.process(*impact_script(CHANGE))
    premie = demo.state["assignments"]["premie"]
    assert premie["status"] == "completed"
    claim = answer("answered", assignments=[item["id"], premie["id"]], summary="Satsen höjs till 0.05.")
    demo.process(tool("status"), *[claim] * (MAX_RESULT_CORRECTIONS + 1))
    stopped = demo.state["messages"][-1]["answer"]
    assert stopped["status"] == "needs_human"
    assert any("hänvisa till den sparade beräkningen i stället för talet 0.05" in note
               for note in stopped["uncertainties"]), stopped


def test_rapport_fran_flera_team_kontrolleras_mot_bada_teamens_svar(demo, tmp_path):
    demo.pilot.gateways = replace(demo.pilot.gateways, documents=DocumentGateway(tmp_path / "documents"))

    def report(text):
        return call("create_documentation", {"name": "lage", "title": "Läget", "content": f"## Läget\n\n{text}\n"},
                    3, "Rapport")

    count, refs = two_team_mission(demo)
    good = report(f"I oktober 2026 var {count} försäkrade registrerade och ändringen gäller från 2027-01-01.")
    demo.process(tool("status"), good, answer("answered", assignments=refs, summary="Rapporten finns i samtalet."))
    assert demo.state["status"] == "answered", demo.state["messages"][-1]["answer"]
    assert [d["name"] for d in demo.state["messages"][-1]["answer"]["output"]["evidence"]["documents"]] == ["lage"]

    count, refs = two_team_mission(demo)
    wrong = answer("answered", assignments=refs, summary="Rapporten finns i samtalet.")
    demo.process(tool("status"), report(f"I oktober 2026 var {count + 7} försäkrade."),
                 *[wrong] * (MAX_RESULT_CORRECTIONS + 1))
    stopped = demo.state["messages"][-1]["answer"]
    assert stopped["status"] == "needs_human"
    assert any(f"talet {count + 7} i lage saknar stöd" in note for note in stopped["uncertainties"]), stopped
