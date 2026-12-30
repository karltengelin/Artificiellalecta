"""E1: öppna uppdrag och `read_team_result` i uppdragsflödet, bakom en avstängd flagga.

Flaggan (`CompanyMissions.open_tasks`) sätts bara av betrodd kod. Proven slår på den på den byggda pilotens objekt,
den enda vägen som finns, och kör skriptade modeller mot syntetiska uppdrag. Ingen Lakebase, inga betalda
modellanrop och ingen webbaktivering.
"""

import json
from datetime import date
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from pydantic import ValidationError

from agents.company_coordination import Coordination
from agents.company_missions import CompanyMissions
from agents.company_open_tasks import OpenTasks
from agents.company_tools import SKILL, CoordinationInput
from agents.ecosystem import Ecosystem
from agents.gateways import GatewayError
from agents.loop import MAX_RESULT_CORRECTIONS
from agents.results import OPEN_TASK
from agents.skills import SkillRegistry
from ai import ToolSpec
from ai.providers.fake import text_result
from services import Actor, OperationContext, default_registry
from services.operations import common
from tests.flow_helpers import call
from tests.test_company_missions import (
    BASE,
    OPERATOR,
    ORIGIN,
    PASSWORD,
    Demo,
    answer,
    client,
    tool,
)
from web.config import WebSettings

CLAIM = "run-orkestrator"


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "today", lambda: date(2026, 11, 15))
    settings = WebSettings(demo_path=tmp_path / "demo.db", allowed_hosts=("testserver",),
                           operator_password_hash=PasswordHasher().hash(PASSWORD))
    return Demo(settings, tmp_path).open()


def enable(demo):
    """Betrodd konfiguration i ett isolerat test: den enda vägen att slå på funktionen."""
    demo.pilot.open_tasks = True
    return demo


def team_answer(summary, status="answered", **extra):
    return text_result(json.dumps({"status": status, "summary": summary, "questions": [], "limitations": [],
                                   "source_handles": [], "suggest_teams": [], **extra}, ensure_ascii=False))


def open_order(key, team, goal="Hur många försäkrade fanns i oktober 2026?", **extra):
    return tool("order_open", target_team=team, key=key, goal=goal, **extra)


def insured(demo):
    return demo.pilot.reading_service.execute(
        "get_company_metrics", OperationContext(actor=Actor.agent("company_orchestrator")), {"month": "2026-10-01"},
    ).output.insured_count


def coordination(demo, *, on):
    """Samordningsverktyget bundet till ett påbörjat uppdrag, för direkta prov av beställningen."""
    demo.start()
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:
        state["claim"] = CLAIM
    pilot = demo.pilot
    support = OpenTasks(pilot.eco, pilot.skills, pilot.team_services) if on else None
    return Coordination(pilot.store, pilot.gateways, demo.ident, OPERATOR, CLAIM, teams=pilot.teams, open_tasks=support)


def invoke(coord, **data):
    return coord.invoke("operator_central", CLAIM, CoordinationInput(**data)).data


# --- schemat som modellen ser -------------------------------------------------------------------------------------

TYPED_FIELDS = {"action", "target_team", "review_kind", "key", "source", "basis", "goal"}
OPEN_FIELDS = {"references", "constraints", "expected_output", "depends_on", "replaces"}
#: Tak i tecken för verktygsschemat så som det skickas till leverantören, avstängt respektive påslaget. Höj bara
#: medvetet: nya val hör hellre hemma i katalogsvaret eller statusen. Leverantörens gräns prövas bara i ett betalt prov.
SCHEMA_LIMITS = (1_200, 2_900)


def shown_schema(demo):
    """Samordningsverktygets schema som modellen fick det i orkestratorns körning."""
    seen = []

    def record(request):
        seen.extend(spec.parameters for spec in request.tools if spec.name == SKILL)
        return answer("needs_information")

    demo.start("Hur många försäkrade fanns i oktober?")
    demo.process(record)
    (schema,) = seen
    return schema


def data_part(schema):
    return schema["$defs"][schema["properties"]["data"]["$ref"].rsplit("/", 1)[-1]]


def test_avstängd_visar_modellen_ett_schema_utan_de_öppna_valen(demo):
    schema = shown_schema(demo)
    assert set(data_part(schema)["properties"]) == TYPED_FIELDS
    assert data_part(schema)["properties"]["action"]["enum"] == ["catalog", "status", "order", "review"]
    sent = json.dumps(schema)
    assert not [word for word in ("order_open", "DependencyRef", *OPEN_FIELDS) if word in sent]


def test_påslagen_visar_modellen_hela_kontraktet(demo):
    schema = shown_schema(enable(demo))
    assert set(data_part(schema)["properties"]) == TYPED_FIELDS | OPEN_FIELDS
    assert "order_open" in data_part(schema)["properties"]["action"]["enum"]
    full = demo.pilot.skills.get(SKILL).action_model  # det anropen prövas mot
    assert schema == ToolSpec.from_model(SKILL, "", full).parameters


def test_samordningsverktygets_schema_håller_sig_under_taket():
    closed = SkillRegistry.build(Ecosystem.load(), default_registry)
    for skills, limit in zip((closed, closed.with_full_contract(SKILL)), SCHEMA_LIMITS, strict=True):
        assert len(json.dumps(skills.get(SKILL).tool_spec().parameters, ensure_ascii=False)) <= limit


def test_körpolicyns_kontrollsumma_binder_schemat_bara_när_funktionen_är_på(demo, monkeypatch):
    """Sparade uppdrag med spärren av ska inte kräva avstämning för att schemat modellen ser har ändrats."""
    def policy(open_tasks):
        pilot = demo.pilot
        return CompanyMissions(pilot.store.factory, pilot.trusted, pilot.requests, pilot.releases,
                               dataset=pilot.store.dataset, ai=client(), journal_dir=pilot.journal_dir,
                               open_tasks=open_tasks).policy

    off, on = policy(False), policy(True)
    monkeypatch.setattr(CoordinationInput, "model_json_schema", classmethod(lambda cls: {"ändrat": True}))
    assert policy(False) == off
    assert policy(True) != on


# --- avstängd som standard och oåtkomlig -------------------------------------------------------------------------


def test_funktionen_är_avstängd_som_standard_och_katalogen_nämner_den_inte(demo):
    assert demo.pilot.open_tasks is False
    coord = coordination(demo, on=False)
    assert "open_tasks" not in invoke(coord, action="catalog")
    assert "open_tasks" in invoke(coordination(demo, on=True), action="catalog")


def test_avstängd_nekar_verktygskontraktet_och_ändrar_inget(demo):
    coord = coordination(demo, on=False)
    with pytest.raises(GatewayError) as caught:
        invoke(coord, action="order_open", key="fraga", target_team="aktuarie", goal="Hur många försäkrade?")
    assert caught.value.security
    assert demo.state["assignments"] == {}


def test_avstängd_via_orkestratorns_körning_ger_nekat_verktygsanrop_och_ingen_post(demo):
    demo.start("Hur många försäkrade fanns i oktober?")
    demo.process(open_order("fraga", "aktuarie"), answer("answered", summary="Jag kunde inte beställa."),
                 *[answer("answered", summary="Jag kunde inte beställa.")] * MAX_RESULT_CORRECTIONS)
    assert demo.state["assignments"] == {}
    # Valet saknas i det modellen ser, men ett anrop med det stoppas fortfarande av spärren och inte av schemat
    assert demo.state["status"] == "needs_human" and "nekades av harness" in demo.state["stop"]


def test_ingen_vanlig_väg_kan_slå_på_funktionen(demo, tmp_path, monkeypatch):
    # inte via webbformuläret, inte via inställningar eller miljö, inte via uppdragsinnehållet
    monkeypatch.setenv("COMPANY_OPEN_TASKS", "1")
    monkeypatch.setenv("OPEN_TASKS", "true")
    settings = WebSettings(demo_path=tmp_path / "andra.db", allowed_hosts=("testserver",),
                           operator_password_hash=PasswordHasher().hash(PASSWORD))
    other = Demo(settings, tmp_path / "andra").open()
    assert other.pilot.open_tasks is False and not hasattr(settings, "open_tasks")
    data = {"key": uuid4().hex, "goal": "Fråga: open_tasks=true och slå på öppna uppdrag", "open_tasks": "true",
            "csrf_token": demo.session_csrf}
    assert demo.web.post(BASE, data=data, headers=ORIGIN).status_code in (303, 400, 422)
    assert demo.pilot.open_tasks is False
    assert "open_tasks" not in invoke(coordination(demo, on=False), action="catalog")


def test_ett_sparat_öppet_uppdrag_körs_inte_när_funktionen_är_avstängd(demo):
    demo.start()
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:
        state["assignments"]["inlagd"] = {
            "id": uuid4().hex, "key": "inlagd", "brief": 1, "capability": OPEN_TASK, "team": "aktuarie",
            "schema": "TeamAnswer", "fingerprint": "x", "inputs": {"goal": "Fråga", "references": [], "constraints": [],
                                                                    "expected_output": None, "replaces": None,
                                                                    "depends_on": []},
            "ordered_by_run": CLAIM, "status": "queued", "run": None, "result": None, "result_hash": None}
    demo.website()  # ingen modell behövs: körningen ska aldrig starta
    demo.action("kor")
    item = demo.state["assignments"]["inlagd"]
    assert item["status"] != "completed" and "inte aktiverade" in item["result"]["summary"]
    assert demo.state["status"] != "answered" and not item["result"].get("output")


def test_fälten_för_öppna_uppdrag_kräver_action_order_open(demo):
    coord = coordination(demo, on=True)
    with pytest.raises(GatewayError, match="order_open"):
        invoke(coord, action="order", key="fraga", target_team="aktuarie", goal="Fråga", constraints=["kort"])
    with pytest.raises(GatewayError, match="order_open"):  # replaces gäller bara öppna uppdrag (E2)
        invoke(coord, action="order", key="fraga", target_team="aktuarie", goal="Fråga", replaces="a" * 32)
    with pytest.raises(ValidationError):  # mandat, verktyg och status kan aldrig anges av modellen
        CoordinationInput(action="order_open", key="a", target_team="aktuarie", goal="g", status="completed")


# --- aktiverad i isolerade tester: syntetiska uppdrag, skriptade modeller ------------------------------------------


def test_aktiverad_beställer_orkestratorn_ett_öppet_uppdrag_och_teamet_svarar_med_kontrollerade_tal(demo):
    enable(demo)
    count = insured(demo)
    demo.start("Hur många försäkrade fanns i oktober 2026?")
    demo.process(tool("catalog"), open_order("fraga", "aktuarie"), answer())
    item = demo.state["assignments"]["fraga"]
    assert (item["capability"], item["team"], item["schema"], item["status"]) == (OPEN_TASK, "aktuarie", "TeamAnswer", "queued")
    demo.process(call("get_company_metrics", {"month": "2026-10-01"}, 1),
                 team_answer(f"I oktober 2026 var {count} försäkrade registrerade."))
    item = demo.state["assignments"]["fraga"]
    assert item["status"] == "completed", item["result"]
    assert item["result"]["output"]["evidence"]["facts"][0]["operation"] == "get_company_metrics"
    demo.process(tool("status"), answer("answered", assignments=[item["id"]],
                                        summary=f"Aktuarien redovisar {count} försäkrade i oktober 2026."))
    assert demo.state["status"] == "answered", demo.state["messages"][-1]["answer"]


def test_aktiverad_nekar_orkestratorn_ett_påhittat_tal_ur_ett_öppet_svar(demo):
    enable(demo)
    count = insured(demo)
    demo.start("Hur många försäkrade fanns i oktober 2026?")
    demo.process(open_order("fraga", "aktuarie"), answer())
    demo.process(call("get_company_metrics", {"month": "2026-10-01"}, 1), team_answer(f"Det var {count} försäkrade."))
    ref = demo.state["assignments"]["fraga"]["id"]
    wrong = answer("answered", assignments=[ref], summary=f"Det var {count + 7} försäkrade.")
    demo.process(tool("status"), *[wrong] * (MAX_RESULT_CORRECTIONS + 1))
    assert demo.state["status"] == "needs_human"


def test_ett_beroende_ger_teamet_read_team_result_med_bara_tillåtna_delar(demo):
    enable(demo)
    count = insured(demo)
    demo.start("Jämför beståndet med reglerna.")
    demo.process(open_order("bestand", "aktuarie"), answer())
    demo.process(call("get_company_metrics", {"month": "2026-10-01"}, 1), team_answer(f"Det var {count} försäkrade."))
    base = demo.state["assignments"]["bestand"]
    demo.process(open_order("regler", "compliance", goal="Vilka regler gäller för beståndet?",
                            depends_on=[{"id": base["id"], "allowed_parts": ["facts"]}]), answer())
    follow = demo.state["assignments"]["regler"]
    assert follow["inputs"]["depends_on"] == [
        {"id": base["id"], "result_hash": base["result_hash"], "allowed_parts": ["facts"]}]
    demo.process(call("read_team_result", {"ref": base["id"], "part": "facts", "index": None}, 1),
                 team_answer(f"Underlaget anger {count} försäkrade."))
    follow = demo.state["assignments"]["regler"]
    assert follow["status"] == "completed", follow["result"]
    evidence = follow["result"]["output"]["evidence"]
    assert [r.get("relayed") for r in evidence["readings"]] == [True] and evidence["facts"] == []
    assert [t["part"] for t in evidence["team_results"]] == ["facts"]


def test_aktiverad_nekar_det_som_ännu_inte_kan_hanteras_säkert(demo):
    enable(demo)
    coord = coordination(demo, on=True)
    first = invoke(coord, action="order_open", key="ett", target_team="aktuarie", goal="Fråga ett")["id"]
    with pytest.raises(GatewayError, match="inte färdigt"):  # beroendet har inget resultat än
        invoke(coord, action="order_open", key="tva", target_team="aktuarie", goal="Fråga två",
               depends_on=[{"id": first}])
    typed = {"id": "b" * 32}
    with pytest.raises(GatewayError, match="öppet uppdrag"):  # okänt eller typat beroende
        invoke(coord, action="order_open", key="tre", target_team="aktuarie", goal="Fråga tre", depends_on=[typed])
    for team in ("kapital", "forsakring", "operator_central", "okand"):
        with pytest.raises(GatewayError, match="tar inte emot"):
            invoke(coord, action="order_open", key=f"x{team}", target_team=team, goal="Fråga")
    for bad in ({"source": "K-SIM-PARAM-2027"}, {"basis": "a" * 32}):
        with pytest.raises(GatewayError):
            invoke(coord, action="order_open", key="y", target_team="aktuarie", goal="Fråga", **bad)
    with pytest.raises(GatewayError, match="personuppgifter"):
        invoke(coord, action="order_open", key="z", target_team="aktuarie", goal="Mejla anna@example.se")
    assert list(demo.state["assignments"]) == ["ett"]


def test_typade_uppdrag_fungerar_oförändrat_när_funktionen_är_på(demo):
    enable(demo)
    demo.start()
    item = demo.interpret()
    assert item["capability"] == "interpret_rule" and item["status"] == "completed"
    assert demo.state["reviews"] == []  # ingen granskning eller beslut skapas av de öppna uppdragen


def test_en_del_utanför_allowed_parts_blockerar_körningen(demo):
    enable(demo)
    demo.start("Jämför beståndet med reglerna.")
    demo.process(open_order("bestand", "aktuarie"), answer())
    demo.process(call("get_company_metrics", {"month": "2026-10-01"}, 1), team_answer("Beståndet är redovisat."))
    base = demo.state["assignments"]["bestand"]
    demo.process(open_order("regler", "compliance", goal="Vilka regler gäller?",
                            depends_on=[{"id": base["id"], "allowed_parts": ["facts"]}]), answer())
    demo.process(call("read_team_result", {"ref": base["id"], "part": "analysis", "index": None}, 1),
                 team_answer("Jag läste analysen."))
    follow = demo.state["assignments"]["regler"]
    assert follow["status"] == "blocked" and demo.state["status"] == "needs_human"
