"""E2: dynamisk omplanering, beroenden och återupptagning i öppna bolagsuppdrag.

Betrodd kod avgör vilka resultat som gäller, vilka som är inaktuella och vad som är tillåtet. Orkestratorn (här
skriptad) väljer hur planen ändras. Syntetiska källor i en egen katalog, lokal SQLite, inga modellanrop och ingen
webbaktivering. Funktionen slås bara på av provet, som i E1.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from threading import Barrier
from uuid import uuid4

import pytest
from argon2 import PasswordHasher

from agents import company_open_tasks
from agents.company_coordination import Coordination, final_problems
from agents.company_missions import CompanyMissions
from agents.company_open_tasks import OpenTasks, stale_reasons
from agents.company_tools import CoordinationInput
from agents.gateways import GatewayError, RegulatoryGateway
from agents.loop import MAX_RESULT_CORRECTIONS
from ai.providers.fake import text_result
from services.errors import ConflictError
from services.operations import common
from tests.flow_helpers import call
from tests.test_company_missions import (
    OPERATOR,
    PASSWORD,
    SOURCE,
    Demo,
    answer,
    client,
    code_sources,
    tool,
)
from utils.checksums import canonical_hash
from web.config import WebSettings

VILLKOR = "K-SIM-KOD-2027"
CLAIM = "run-orkestrator"


def enable(demo):
    """Betrodd konfiguration i ett isolerat prov: enda vägen att slå på funktionen."""
    demo.pilot.open_tasks = True
    return demo


def team_answer(summary, **extra):
    return text_result(json.dumps({"status": "answered", "summary": summary, "questions": [], "limitations": [],
                                   "source_handles": [], "suggest_teams": [], **extra}, ensure_ascii=False))


def open_order(key, team, goal="Hur många försäkrade fanns i oktober 2026?", **extra):
    return tool("order_open", target_team=team, key=key, goal=goal, **extra)


def coordinator_of(demo):
    """Samordningsverktyget bundet till provets uppdrag, som orkestratorns körning får det."""
    pilot = demo.pilot
    return Coordination(pilot.store, pilot.gateways, demo.ident, OPERATOR, CLAIM, teams=pilot.teams,
                        open_tasks=OpenTasks(pilot.eco, pilot.skills, pilot.team_services))


def claimed(demo):
    """Ett påbörjat orkestratörsanspråk, för direkta beställningar."""
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:
        state.update(status="running", claim=CLAIM)
    return coordinator_of(demo)


def invoke(coordinator, **data):
    return coordinator.invoke("operator_central", CLAIM, CoordinationInput(**data)).data


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "today", lambda: date(2026, 11, 15))
    settings = WebSettings(demo_path=tmp_path / "demo.db", allowed_hosts=("testserver",),
                           operator_password_hash=PasswordHasher().hash(PASSWORD))
    return enable(Demo(settings, tmp_path).open())


@pytest.fixture
def sources(demo):
    """Två fiktiva källor i en egen katalog, som proven kan ändra utan att röra repots dokument."""
    return code_sources(demo, SOURCE, VILLKOR)


def change_source(root, handle=SOURCE):
    path = root / "04_regulatoriskt/03_bevakning" / f"{handle}-prov.md"
    path.write_text(path.read_text(encoding="utf-8") + "\nTillägg: giltigheten är flyttad.\n", encoding="utf-8")


def item(demo, key):
    return demo.state["assignments"][key]


def view(demo):
    """Status som orkestratorn får den, per beställningsnyckel."""
    return {entry["key"]: entry for entry in coordinator_of(demo).status(demo.state)["assignments"]}


def read_source(handle=SOURCE, number=1):
    return call("read_regulatory_document", {"handle": handle, "section": None, "offset": 0}, number)


def read_metrics(number=1, month="2026-10-01"):
    return call("get_company_metrics", {"month": month}, number)


def read_dependency(ident, part="analysis", number=2):
    return call("read_team_result", {"ref": ident, "part": part, "index": None}, number)


def runs_of(demo, *keys):
    """Antal körningar per deluppdrag: varje modellsegment för ett team syns här."""
    ids = {item(demo, key)["id"]: key for key in keys}
    found = dict.fromkeys(keys, 0)
    for run in demo.state["runs"]:
        if run["assignment"] in ids:
            found[ids[run["assignment"]]] += 1
    return found


def journal(demo, run):
    path = demo.pilot.journal_dir / f"{run}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def rejected_problems(demo, run):
    return [p for event in journal(demo, run) if event["type"] == "result_rejected" for p in event["problems"]]


def last_answer(demo):
    return demo.state["messages"][-1]["answer"]


def rule_and_consequence(demo):
    """Compliance analyserar en källa och aktuarien analyserar konsekvensen ur ett tillåtet underlag."""
    demo.start("En regeländring har kommit. Vad betyder den och hur stort är det berörda beståndet?")
    demo.process(tool("catalog"),
                 open_order("bestand", "aktuarie"),
                 open_order("regel", "compliance", goal="Vad säger den nya källan?", references=[SOURCE]),
                 answer())
    demo.process(read_metrics(), team_answer("Beståndet är redovisat."))
    demo.process(read_source(), team_answer("Källan kräver en bedömning.", source_handles=[SOURCE]))
    rule = item(demo, "regel")
    demo.process(tool("status"),
                 open_order("konsekvens", "aktuarie", goal="Vad betyder regelanalysen för beståndet?",
                            depends_on=[{"id": rule["id"], "allowed_parts": ["sources", "analysis"]}]),
                 answer())
    demo.process(read_dependency(rule["id"]), read_metrics(3), team_answer("Ändringen berör det redovisade beståndet."))
    assert [item(demo, k)["status"] for k in ("bestand", "regel", "konsekvens")] == ["completed"] * 3


# --- representativt verksamhetsprov: regeländring ------------------------------------------------------------------


def test_regeländring_ändrad_källa_leder_till_omplanering_och_ett_nytt_verifierbart_svar(demo, sources):
    rule_and_consequence(demo)
    assert all("stale" not in entry for entry in view(demo).values())
    saved = {k: (item(demo, k)["result_hash"], item(demo, k)["run"]) for k in ("bestand", "regel", "konsekvens")}

    change_source(sources)

    # Betrodd kod pekar ut vad som inte längre gäller, direkt och indirekt, och vad som fortfarande gäller.
    status = view(demo)
    assert status["regel"]["stale"] == f"källan {SOURCE} har ändrats"
    assert status["konsekvens"]["stale"] == f"beror på inaktuellt {item(demo, 'regel')['id']}"
    assert "stale" not in status["bestand"] and status["bestand"]["result"]["status"] == "answered"
    # Inaktuellt innehåll lämnas inte ut, men beställningen syns så att den kan göras om.
    for key in ("regel", "konsekvens"):
        assert "result" not in status[key] and "sources" not in status[key] and status[key]["goal"]
    assert status["regel"]["references"] == [SOURCE]
    assert status["konsekvens"]["depends_on"][0]["id"] == item(demo, "regel")["id"]

    # Ett slutsvar på den gamla analysen nekas. Rättningsvarvet används till att planera om.
    old = [item(demo, k)["id"] for k in ("bestand", "regel", "konsekvens")]
    demo.process(tool("status"),
                 answer("answered", assignments=old, summary="Analysen är klar."),
                 open_order("regel2", "compliance", goal="Vad säger den ändrade källan?", references=[SOURCE],
                            replaces=item(demo, "regel")["id"]),
                 answer())
    problems = rejected_problems(demo, demo.state["runs"][-1]["run"])
    assert sum("är inaktuellt" in p for p in problems) == 2
    assert last_answer(demo)["output"]["result"]["status"] == "waiting"
    assert (item(demo, "regel")["status"], item(demo, "regel")["superseded_by"]) == (
        "superseded", item(demo, "regel2")["id"])

    demo.process(read_source(), team_answer("Den ändrade källan flyttar giltigheten.", source_handles=[SOURCE]))
    demo.process(tool("status"),
                 open_order("konsekvens2", "aktuarie", goal="Vad betyder den ändrade regeln för beståndet?",
                            replaces=item(demo, "konsekvens")["id"],
                            depends_on=[{"id": item(demo, "regel2")["id"], "allowed_parts": ["sources", "analysis"]}]),
                 answer())
    demo.process(read_dependency(item(demo, "regel2")["id"]), read_metrics(3),
                 team_answer("Den flyttade giltigheten berör samma bestånd."))
    fresh = [item(demo, k)["id"] for k in ("bestand", "regel2", "konsekvens2")]
    demo.process(tool("status"), answer("answered", assignments=fresh,
                                        summary="Regeln är omprövad och beståndet oförändrat."))

    assert demo.state["status"] == "answered", last_answer(demo)
    # Det giltiga resultatet återanvändes: en körning, samma resultat. Bara de berörda gjordes om.
    assert runs_of(demo, "bestand", "regel", "regel2", "konsekvens", "konsekvens2") == {
        "bestand": 1, "regel": 1, "regel2": 1, "konsekvens": 1, "konsekvens2": 1}
    # Historiken finns kvar: gamla resultat, källor och körningar är oförändrade.
    for key, (result_hash, run) in saved.items():
        assert (item(demo, key)["result_hash"], item(demo, key)["run"]) == (result_hash, run)
        assert canonical_hash(item(demo, key)["result"]) == result_hash
    assert item(demo, "regel")["result"]["output"]["evidence"]["sources"][0]["handle"] == SOURCE
    excluded = last_answer(demo)["output"]["evidence"]["excluded"]
    assert [e["key"] for e in excluded] == ["regel", "konsekvens"]


def test_ett_slutsvar_som_bygger_på_den_gamla_analysen_blir_aldrig_godkänt(demo, sources):
    rule_and_consequence(demo)
    change_source(sources)
    old = answer("answered", assignments=[item(demo, "konsekvens")["id"]], summary="Analysen gäller.")
    demo.process(tool("status"), *[old] * (MAX_RESULT_CORRECTIONS + 1))
    assert demo.state["status"] == "needs_human" and last_answer(demo)["output"] is None
    assert any("är inaktuellt" in p for p in last_answer(demo)["uncertainties"])


def test_ett_kort_slutsvar_bär_fullständig_maskinell_spårbarhet(demo, sources):
    """Texten får vara kort: vad svaret bygger på, och vad som inte använts, bärs av betrodd kods belägg."""
    rule_and_consequence(demo)
    refs = [item(demo, k)["id"] for k in ("bestand", "regel", "konsekvens")]
    demo.process(tool("status"), answer("answered", assignments=refs, summary="Klart."))

    assert demo.state["status"] == "answered", last_answer(demo)
    output = last_answer(demo)["output"]
    assert output["result"]["summary"] == "Klart."
    traced = {entry["id"]: entry for entry in output["evidence"]["assignments"]}
    assert list(traced) == refs
    runs = {run["run"]: run["assignment"] for run in demo.state["runs"]}
    for key in ("bestand", "regel", "konsekvens"):
        saved, entry = item(demo, key), traced[item(demo, key)["id"]]
        assert (entry["team"], entry["run"], entry["result_hash"]) == (saved["team"], saved["run"], saved["result_hash"])
        assert canonical_hash(saved["result"]) == entry["result_hash"]
        assert runs[entry["run"]] == saved["id"] and journal(demo, entry["run"])
    assert traced[refs[1]]["sources"][0]["handle"] == SOURCE and traced[refs[1]]["sources"][0]["sha256"]
    assert [d["id"] for d in traced[refs[2]]["depends_on"]] == [refs[1]]
    assert "excluded" not in output["evidence"]


def test_ett_kort_slutsvar_efter_ändrad_källa_redovisar_det_utelämnade_maskinellt(demo, sources):
    rule_and_consequence(demo)
    change_source(sources)
    demo.process(tool("status"), answer("answered", assignments=[item(demo, "bestand")["id"]], summary="Klart."))

    assert demo.state["status"] == "answered", last_answer(demo)
    evidence = last_answer(demo)["output"]["evidence"]
    assert [(e["key"], e["id"]) for e in evidence["excluded"]] == [
        (k, item(demo, k)["id"]) for k in ("regel", "konsekvens")]
    assert all(e["reason"] for e in evidence["excluded"])
    assert [entry["id"] for entry in evidence["assignments"]] == [item(demo, "bestand")["id"]]



def test_annat_uppdrag_komplettering_precisering_och_avstående_från_onödig_omkörning(demo, sources):
    """Ingen källa ändras: aktuarien preciserar en tidigare analys, och compliance bedömning byggd på den faller."""
    demo.start("Förklara beståndet och hur villkorsbeskedet ska formuleras.")
    demo.process(open_order("bestand", "aktuarie"),
                 open_order("villkor", "compliance", goal="Hur ska beskedet formuleras?", references=[VILLKOR]),
                 answer())
    demo.process(read_metrics(), team_answer("Beståndet är redovisat."))
    demo.process(read_source(VILLKOR), team_answer("Beskedet ska nämna övergångsvillkoren.", source_handles=[VILLKOR]))
    base = item(demo, "bestand")
    # Komplettering: en ny beställning som bygger på det tidigare svaret, ingen ersättning. Båda gäller.
    demo.process(tool("status"),
                 open_order("bedomning", "compliance", goal="Påverkar beståndet formuleringen?",
                            depends_on=[{"id": base["id"], "allowed_parts": ["facts"]}]),
                 answer())
    demo.process(read_dependency(base["id"], "facts"), team_answer("Formuleringen påverkas inte."))
    # Precisering av den tidigare analysen: ny period, samma team.
    demo.process(tool("status"),
                 open_order("bestand2", "aktuarie", goal="Hur många försäkrade fanns i september 2026?",
                            replaces=base["id"]),
                 answer())
    status = view(demo)
    assert status["bestand"]["stale"] == f"ersatt av {item(demo, 'bestand2')['id']}"
    assert status["bedomning"]["stale"] == f"beror på inaktuellt {base['id']}"
    assert "stale" not in status["villkor"]
    demo.process(read_metrics(month="2026-09-01"), team_answer("Septemberbeståndet är redovisat."))
    # Orkestratorn avstår från att göra om bedömningen och redovisar det som fortfarande gäller.
    kept = [item(demo, "villkor")["id"], item(demo, "bestand2")["id"]]
    demo.process(tool("status"), answer("answered", assignments=kept, summary="Beskedet och beståndet är redovisade."))
    assert demo.state["status"] == "answered", last_answer(demo)
    assert [e["key"] for e in last_answer(demo)["output"]["evidence"]["excluded"]] == ["bestand", "bedomning"]
    assert runs_of(demo, "bestand", "villkor", "bedomning", "bestand2") == dict.fromkeys(
        ("bestand", "villkor", "bedomning", "bestand2"), 1)


def test_orkestratorn_kan_begära_förtydligande_utan_att_köra_om_något(demo, sources):
    rule_and_consequence(demo)
    change_source(sources)
    demo.process(tool("status"), answer("needs_information", assignments=[item(demo, "bestand")["id"]],
                                        summary="Källan har ändrats. Ska den nya lydelsen utredas?"))
    assert demo.state["status"] == "needs_information"
    assert runs_of(demo, "bestand", "regel", "konsekvens") == {"bestand": 1, "regel": 1, "konsekvens": 1}


# --- utfört arbete, inaktuella hänvisningar och kontrollen mot sparat läge -----------------------------------------


def test_slutsvar_som_utelämnar_utfört_och_giltigt_arbete_nekas(demo, sources):
    rule_and_consequence(demo)
    partial = answer("answered", assignments=[item(demo, "konsekvens")["id"]], summary="Konsekvensen är bedömd.")
    demo.process(tool("status"), *[partial] * (MAX_RESULT_CORRECTIONS + 1))
    assert demo.state["status"] == "needs_human"
    missing = [p for p in last_answer(demo)["uncertainties"] if "saknas i assignment_refs" in p]
    assert len(missing) == 2  # både underlaget i kedjan och det fristående resultatet


def test_utan_statusläsning_går_det_inte_att_förbigå_utfört_arbete(demo, sources):
    rule_and_consequence(demo)
    silent = answer("answered", sources=[SOURCE], summary="Källan är läst.")
    demo.process(read_source(), *[silent] * (MAX_RESULT_CORRECTIONS + 1))
    assert demo.state["status"] == "needs_human"


def test_källan_prövas_vid_slutsvaret_även_när_statusen_lästes_före_ändringen(demo, sources, monkeypatch):
    rule_and_consequence(demo)
    original = Coordination.status

    def change_after_status(self, state):
        seen = original(self, state)
        change_source(sources)
        return seen

    monkeypatch.setattr(Coordination, "status", change_after_status)
    refs = [item(demo, k)["id"] for k in ("bestand", "regel", "konsekvens")]
    claim = answer("answered", assignments=refs, summary="Analysen är klar.")
    demo.process(tool("status"), *[claim] * (MAX_RESULT_CORRECTIONS + 1))
    assert demo.state["status"] == "needs_human"
    assert any("har ändrats" in p for p in last_answer(demo)["uncertainties"])


def test_sparandet_prövar_svaret_igen_i_samma_transaktion(demo, sources, monkeypatch):
    rule_and_consequence(demo)

    def change_instead_of_check(self, team, run, result):
        change_source(sources)
        return []

    monkeypatch.setattr(Coordination, "answer_problems", change_instead_of_check)
    refs = [item(demo, k)["id"] for k in ("bestand", "regel", "konsekvens")]
    demo.process(tool("status"), answer("answered", assignments=refs, summary="Analysen är klar."))
    assert demo.state["status"] == "needs_human" and last_answer(demo)["output"] is None
    assert "innan svaret sparades" in last_answer(demo)["summary"]


def test_källa_som_teamet_läste_utan_att_citera_gör_svaret_inaktuellt(demo, sources):
    demo.start("Vad säger källorna?")
    demo.process(open_order("regel", "compliance", goal="Vad säger källorna?"), answer())
    demo.process(read_source(SOURCE), read_source(VILLKOR, 2),
                 team_answer("Källorna kräver en bedömning.", source_handles=[SOURCE]))
    evidence = item(demo, "regel")["result"]["output"]["evidence"]
    assert [s["handle"] for s in evidence["sources"]] == [SOURCE]
    assert [s["handle"] for s in evidence["read_sources"]] == [SOURCE, VILLKOR]
    change_source(sources, VILLKOR)
    assert view(demo)["regel"]["stale"] == f"källan {VILLKOR} har ändrats"


def test_borttagen_källa_och_ändrat_sparat_resultat_upptäcks(demo, sources):
    rule_and_consequence(demo)
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:
        state["assignments"]["bestand"]["result"]["summary"] = "Ändrad efter kontrollen."
    (sources / "04_regulatoriskt/03_bevakning" / f"{SOURCE}-prov.md").unlink()
    status = view(demo)
    assert "kontrollsumma" in status["bestand"]["stale"]
    assert status["regel"]["stale"] == f"källan {SOURCE} finns inte längre"
    assert status["konsekvens"]["stale"].startswith("beror på inaktuellt")


def test_typad_tolkning_och_premieeffekt_följer_samma_aktualitet(demo, sources):
    """Inget öppet uppdrag: aktualiteten gäller även de typade resultaten och deras bundna underlag."""
    demo.start()
    interpretation = demo.interpret()
    state = demo.state
    state["assignments"]["premie"] = {
        "id": "f" * 32, "key": "premie", "brief": 1, "capability": "estimate_premium_effect", "status": "completed",
        "inputs": {"basis": interpretation["id"], "hash": interpretation["result_hash"]}, "result": None,
        "result_hash": "premiehash"}
    assert stale_reasons(state, demo.pilot.gateways.regulatory) == {}
    assert final_problems(state, "answered", ["f" * 32], {}) == []  # tolkningen redovisas genom premieeffekten
    assert any("tolkning" in p for p in final_problems(state, "answered", [], {}))
    change_source(sources)
    reasons = stale_reasons(state, demo.pilot.gateways.regulatory)
    assert reasons[interpretation["id"]] == f"källan {SOURCE} har ändrats"
    assert reasons["f" * 32] == f"beror på inaktuellt {interpretation['id']}"
    claim = answer("answered", assignments=[interpretation["id"]], summary="Tolkningen gäller.")
    demo.process(tool("status"), *[claim] * (MAX_RESULT_CORRECTIONS + 1))
    assert demo.state["status"] == "needs_human"


# --- ersättning: spärrar, idempotens och samtidighet ---------------------------------------------------------------


def finished(demo, key="ett"):
    """Ett färdigt öppet deluppdrag och en samordning bunden till ett nytt orkestratörsanspråk."""
    demo.start()
    demo.process(open_order(key, "aktuarie"), answer())
    demo.process(read_metrics(), team_answer("Beståndet är redovisat."))
    return claimed(demo), item(demo, key)["id"]


def replace_order(coordinator, old, key="ny", goal="Hur många försäkrade fanns i september 2026?", **extra):
    return invoke(coordinator, action="order_open", key=key, target_team=extra.pop("team", "aktuarie"), goal=goal,
                  replaces=old, **extra)


def test_upprepad_ersättning_ger_samma_deluppdrag_även_efter_att_underlaget_ändrats(demo, sources):
    demo.start()
    demo.process(open_order("regel", "compliance", goal="Vad säger källan?", references=[SOURCE]), answer())
    demo.process(read_source(), team_answer("Källan kräver en bedömning.", source_handles=[SOURCE]))
    coordinator = claimed(demo)
    old = item(demo, "regel")["id"]
    args = {"team": "compliance", "key": "regel2", "goal": "Pröva källan igen.", "references": [SOURCE]}
    first = replace_order(coordinator, old, **args)
    assert replace_order(coordinator, old, **args) == first
    change_source(sources)
    again = replace_order(coordinator, old, **args)
    assert again == {**first, "stale": f"källan {SOURCE} har ändrats"}
    assert list(demo.state["assignments"]) == ["regel", "regel2"]
    with pytest.raises(GatewayError, match="redan bunden"):
        replace_order(coordinator, old, **{**args, "goal": "Något annat."})
    with pytest.raises(GatewayError, match="redan ersatt"):
        replace_order(coordinator, old, **{**args, "key": "regel3"})


def test_ersättning_nekas_utanför_det_egna_aktuella_öppna_uppdraget(demo):
    coordinator, old = finished(demo)
    before = canonical_hash(demo.state)
    for bad, match in (("a" * 32, "finns inte"), (demo.ident, "finns inte")):
        with pytest.raises(GatewayError, match=match):
            replace_order(coordinator, bad)
    with pytest.raises(GatewayError, match="samma team"):
        replace_order(coordinator, old, team="compliance")
    with pytest.raises(GatewayError, match="det ersätter"):
        replace_order(coordinator, old, depends_on=[{"id": old}])
    with pytest.raises(GatewayError, match="order_open"):
        invoke(coordinator, action="order", key="x", target_team="aktuarie", goal="Fråga", replaces=old)
    assert canonical_hash(demo.state) == before


def test_ersättning_nekas_för_ett_beroende_som_i_sin_tur_bygger_på_det_ersatta(demo):
    coordinator, old = finished(demo)
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:
        base = state["assignments"]["ett"]
        state["assignments"]["tva"] = {**base, "id": "b" * 32, "key": "tva", "inputs": {
            **base["inputs"], "depends_on": [{"id": old, "result_hash": base["result_hash"],
                                              "allowed_parts": ["facts"]}]}}
    with pytest.raises(GatewayError, match="bygger på det ersatta"):
        replace_order(coordinator, old, depends_on=[{"id": "b" * 32}])


@pytest.mark.parametrize("bound", ["decisions", "reviews"])
def test_beslutsbundet_underlag_kan_inte_ersättas(demo, bound):
    coordinator, old = finished(demo)
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:
        state[bound] = [{"basis": old, "brief": 1, "kind": "approve_interpretation"}]
    with pytest.raises(GatewayError, match="beslut eller en granskning"):
        replace_order(coordinator, old)
    assert item(demo, "ett")["status"] == "completed"


@pytest.mark.parametrize("pending", [{"reviews": [{"basis": "a" * 32}]}, {"external": {"kind": "x"}}])
def test_inga_nya_beställningar_eller_ersättningar_under_pågående_granskning(demo, pending):
    coordinator, old = finished(demo)
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:
        state.update(pending)
    with pytest.raises(GatewayError, match="väntar redan"):
        replace_order(coordinator, old)
    assert list(demo.state["assignments"]) == ["ett"] and item(demo, "ett")["status"] == "completed"


def test_samtidiga_ersättningar_av_samma_deluppdrag_ger_exakt_en(demo):
    coordinator, old = finished(demo)
    start = Barrier(2)

    def replace_at_once(key):
        start.wait(10)
        try:
            return replace_order(coordinator, old, key=key)["id"]
        except GatewayError as exc:
            return exc

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(replace_at_once, ("forst", "sist")))
    winners = [r for r in results if isinstance(r, str)]
    assert len(winners) == 1 and len([r for r in results if isinstance(r, GatewayError)]) == 1, results
    assert len(demo.state["assignments"]) == 2
    assert item(demo, "ett")["superseded_by"] == winners[0]


def test_ett_köat_ersatt_uppdrag_körs_aldrig(demo):
    demo.start()
    demo.process(open_order("ett", "aktuarie"), answer())
    replace_order(claimed(demo), item(demo, "ett")["id"])
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:
        state.update(status="queued", claim=None)
    demo.process(read_metrics(month="2026-09-01"), team_answer("September är redovisat."))
    assert (item(demo, "ett")["status"], item(demo, "ett")["run"]) == ("superseded", None)
    assert item(demo, "ny")["status"] == "completed"


def test_ett_ersatt_eller_inaktuellt_resultat_kan_varken_bli_beroende_eller_läsas(demo, sources):
    rule_and_consequence(demo)
    change_source(sources)
    coordinator = claimed(demo)
    with pytest.raises(GatewayError, match="Beroendet är inaktuellt"):
        invoke(coordinator, action="order_open", key="ny", target_team="aktuarie", goal="Bygg på det gamla.",
               depends_on=[{"id": item(demo, "konsekvens")["id"]}])


# --- före körning ----------------------------------------------------------------------------------------------------


def test_ett_köat_uppdrag_vars_underlag_ändrats_körs_inte_utan_återgår_till_orkestratorn(demo, sources):
    demo.start("Vad säger källan och vad följer av den?")
    demo.process(open_order("regel", "compliance", goal="Vad säger källan?", references=[SOURCE]), answer())
    change_source(sources)
    before = len(demo.state["runs"])
    # Enda modellsvaret är orkestratorns: teamet körs inte och kostar ingenting.
    demo.process(tool("status"), answer("needs_information", summary="Källan har ändrats."))
    held = item(demo, "regel")
    assert held["status"] == "needs_information" and held["run"] is None and held["result_hash"] is None
    assert "Kördes inte" in held["result"]["summary"]
    assert len(demo.state["runs"]) == before + 1 and demo.state["runs"][-1]["assignment"] is None


# --- versionsbindning och återupptagning ---------------------------------------------------------------------------


def restart(demo, root=None):
    """En ny app och ett nytt `CompanyMissions` mot samma lagring, som efter en omstart."""
    journal_dir = demo.pilot.journal_dir
    demo.open()
    enable(demo)
    demo.pilot.journal_dir = journal_dir
    if root:
        demo.pilot.gateways = replace(demo.pilot.gateways, regulatory=RegulatoryGateway(root))
    return demo


def test_efter_omstart_körs_bara_det_som_återstår_och_läsgränserna_gäller(demo, sources):
    demo.start("Jämför beståndet med reglerna.")
    demo.process(open_order("bestand", "aktuarie"), answer())
    demo.process(read_metrics(), team_answer("Beståndet är redovisat."))
    base = item(demo, "bestand")
    demo.process(open_order("regler", "compliance", goal="Vilka regler gäller?",
                            depends_on=[{"id": base["id"], "allowed_parts": ["facts"]}]), answer())
    restart(demo, sources)

    assert item(demo, "bestand")["result_hash"] == base["result_hash"] and "stale" not in view(demo)["bestand"]
    demo.process(read_dependency(base["id"], "analysis"), team_answer("Jag läste analysen."))
    assert item(demo, "regler")["status"] == "blocked"  # samma allowed_parts som före omstarten
    assert runs_of(demo, "bestand", "regler") == {"bestand": 1, "regler": 1}


def test_efter_omstart_med_ändrad_källa_hålls_det_berörda_och_det_giltiga_återanvänds(demo, sources):
    demo.start("Vad säger källan, och hur stort är beståndet?")
    demo.process(open_order("bestand", "aktuarie"),
                 open_order("regel", "compliance", goal="Vad säger källan?", references=[SOURCE]), answer())
    demo.process(read_metrics(), team_answer("Beståndet är redovisat."))
    change_source(sources)
    restart(demo, sources)
    demo.process(tool("status"), answer("needs_information", assignments=[item(demo, "bestand")["id"]],
                                        summary="Källan har ändrats."))
    assert item(demo, "regel")["status"] == "needs_information"
    assert runs_of(demo, "bestand", "regel") == {"bestand": 1, "regel": 0}


def missions_with_flag(demo):
    """Byggd med funktionen på, så att kontraktet ingår i körpolicyn (som en framtida aktivering)."""
    pilot = demo.pilot
    return CompanyMissions(pilot.store.factory, pilot.trusted, pilot.requests, pilot.releases,
                           dataset=pilot.store.dataset, ai=client(answer("needs_information")),
                           journal_dir=pilot.journal_dir, open_tasks=True)


@pytest.mark.parametrize("change", ["inget", "villkor", "gräns", "intag", "avstängd"])
def test_ett_återupptaget_uppdrag_kräver_samma_kontrakt_och_körpolicy(demo, monkeypatch, change):
    first = missions_with_flag(demo)
    ident = uuid4().hex
    revision = first.start(ident, OPERATOR, "Hur stort är beståndet?")["revision"]
    if change == "villkor":
        monkeypatch.setattr(company_open_tasks, "TRUSTED_CONSTRAINTS", ("En annan instruktion.",))
    elif change == "gräns":
        monkeypatch.setattr(company_open_tasks, "DEFAULT_PARTS", ("facts",))
    elif change == "intag":
        monkeypatch.setattr(company_open_tasks, "OPEN_INTAKE", {
            **company_open_tasks.OPEN_INTAKE, "aktuarie": company_open_tasks.OpenIntake("Annat mandat.")})
    second = missions_with_flag(demo)
    if change == "avstängd":
        second = CompanyMissions(second.store.factory, second.trusted, second.requests, second.releases,
                                 dataset=second.store.dataset, ai=client(), journal_dir=second.journal_dir)
    if change == "inget":
        second.process(ident, OPERATOR, revision)
        assert second.store.get(ident, OPERATOR)["state"]["status"] == "needs_information"
    else:
        with pytest.raises(ConflictError, match="Körpolicyn har ändrats"):
            second.process(ident, OPERATOR, revision)


def test_ett_avbrutet_anspråk_körs_inte_om_och_färdiga_resultat_finns_kvar(demo):
    demo.start("Hur stort är beståndet, och vad säger reglerna?")
    demo.process(open_order("bestand", "aktuarie"), open_order("regler", "compliance", goal="Vad gäller?"), answer())
    demo.process(read_metrics(), team_answer("Beståndet är redovisat."))
    done = item(demo, "bestand")
    with demo.pilot.store.edit(demo.ident, OPERATOR) as state:  # processen dör efter anspråket
        state.update(status="running", claim="run-avbruten")
        state["assignments"]["regler"].update(status="running", run="run-avbruten")
    restart(demo)
    demo.pilot.interrupted(demo.ident, OPERATOR, demo.row["revision"])
    with pytest.raises(ConflictError, match="övertagande"):
        demo.pilot.process(demo.ident, OPERATOR, demo.row["revision"])
    assert item(demo, "regler")["status"] == "interrupted"
    assert item(demo, "bestand")["result_hash"] == done["result_hash"]
    assert runs_of(demo, "bestand") == {"bestand": 1}
