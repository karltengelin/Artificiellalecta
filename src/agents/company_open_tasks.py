"""Kontrakt för öppna uppdrag till teamen (arbetskort D1, projekt 12).

En fri beställning (`OpenBrief`) till aktuarie eller compliance blir ett läs- och beräkningsuppdrag med
svaret `TeamAnswer`. Samma ingång tar emot tidigare okända frågeställningar: ingen ny uppdragstyp behövs.

Modulen ändrar inget uppdragstillstånd. Den används av `coordinate_company_work` och `CompanyMissions` bara när
betrodd konfiguration slagit på öppna uppdrag, vilket är avstängt som standard (E1, E2; se
02_system/oppna_uppdrag_kontrakt.md). Aktualiteten (`stale_reasons`) gäller alltid, även de typade uppdragen. Den bär:

- `OPEN_INTAKE`: vilka team som tar emot öppna uppdrag. Verktygen och behörigheten räknas fram ur
  agentprofilen (`compile_profile`) och körpolicyn; här finns inget eget behörighetsregister.
- `open_inputs`: prövar en beställning mot verklig åtkomst, uppdragstillhörighet och tillgängliga underlag
  och ger det som sparas i uppdragsposten (samma form som övriga grenar i `Coordination.order`).
- `open_request`: bygger körningsbeställningen. Mandat, verktyg, effekter och tak sätts här, aldrig av modellen.
- `stale_reasons`: vilka resultat som blivit inaktuella genom `replaces`, `depends_on`, ändrade källor eller ett
  ändrat sparat resultat. Gäller alla deluppdrag, även de typade (E2).
- `repeats_order`: känner igen en upprepad beställning, så att den inte körs eller räknas två gånger (E2).

Öppna uppdrag begränsas till `read` och `compute` utan personuppgifter och utan mandat. Typade åtgärder
(tolkning, granskning, aktivering, utvecklingsärende) har kvar sina egna kontrakt och kan aldrig bygga på
ett öppet svar: `interpretation_for` kräver tolkningsförmågan.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from agents.company_capabilities import IMPACT, current_items
from agents.ecosystem import Ecosystem, Limits
from agents.gateways import GatewayError, ReadRegulatoryDocumentInput
from agents.gateways.drafts import _check_content
from agents.gateways.regulatory import HANDLE_PATTERN
from agents.personal_data import personal_data_findings
from agents.profile import Outcome, compile_profile
from agents.results import OPEN_TASK, READ_DOCUMENT, CoordinationAnswer, TeamAnswer
from agents.run import RunRequest
from agents.skills import SkillRegistry
from agents.team_result_contract import (
    DEFAULT_PARTS,
    LIMITS,
    DependencyRef,
    ReadTeamResultInput,
)
from agents.team_result_contract import SKILL as TEAM_RESULT_SKILL
from services import OperationKind, ServiceLayer
from services.errors import ConflictError, InvalidInputError
from utils.checksums import canonical_hash

SCHEMA = "TeamAnswer"
#: Öppna uppdrag får bara läsa och beräkna (D1). Skrivande och externa verktyg räknas aldrig fram.
OPEN_EFFECTS = frozenset({OperationKind.READ, OperationKind.COMPUTE})
ITEM_ID = r"^[a-f0-9]{32}$"
MAX_REFERENCES = 6
MAX_DEPENDENCIES = LIMITS.max_references  # B-066: definieras i agents/team_result_contract.py


@dataclass(frozen=True)
class OpenIntake:
    """Vad ett team tar emot som öppet uppdrag. Verktygen kommer ur profilen, inte härifrån."""

    purpose: str


OPEN_INTAKE: dict[str, OpenIntake] = {
    "aktuarie": OpenIntake("Frågor om bestånd, premieflöden, värderingar, antaganden och kapitalbuffert, "
                           "besvarade ur skyddade aggregat."),
    "compliance": OpenIntake("Frågor om regler, villkor, källor och tolkningar, besvarade ur de godkända "
                             "regeldokumenten och produktparametrarna."),
}

#: Läggs alltid till i uppdraget. Betrodd text, inte beställarens
TRUSTED_CONSTRAINTS = (
    "Du får bara läsa och beräkna med dina verktyg. Inga skrivningar, inga personuppgifter och inga beslut.",
    ("Välj status: answered, declined (skälet i limitations), needs_information (frågorna i questions) "
     "eller needs_human."),
    "Peka ut ytterligare team i suggest_teams bara om uppgiften kräver kompetens du saknar. Det är ett förslag.",
    "Skriv tal exakt som verktygen eller de lästa källorna anger dem. Ange period eller datum.",
)

class OpenBrief(BaseModel):
    """Beställningen. Allt annat än innehåll (identitet, mandat, verktyg, tak, effekter) sätter betrodd kod."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(pattern=r"^[a-z0-9_-]{1,48}$")
    target_team: str = Field(max_length=40)
    goal: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]
    references: list[Annotated[str, Field(pattern=HANDLE_PATTERN)]] = Field(default_factory=list, max_length=MAX_REFERENCES)
    constraints: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]] = Field(
        default_factory=list, max_length=4)
    expected_output: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)] | None = None
    replaces: str | None = Field(default=None, pattern=ITEM_ID)
    #: Uttryckliga direkta beroenden. Ett id utan delar får DEFAULT_PARTS; `{id, allowed_parts}` anger delarna.
    depends_on: list[DependencyRef] = Field(default_factory=list, max_length=MAX_DEPENDENCIES)

    @field_validator("depends_on", mode="before")
    @classmethod
    def _plain_ids(cls, value: Any) -> Any:
        return [{"id": v} if isinstance(v, str) else v for v in value] if isinstance(value, list) else value


@dataclass(frozen=True)
class OpenTasks:
    """Det som krävs för att ta emot öppna uppdrag. Finns bara när betrodd konfiguration slagit på funktionen (E1).

    Ingen användare, modell eller uppdragspost kan skapa den. `CompanyMissions` bygger den, och bara om den själv
    konstruerats med `open_tasks=True`.
    """

    ecosystem: Ecosystem
    skills: SkillRegistry
    services: Mapping[str, ServiceLayer]

    def intake(self) -> dict[str, str]:
        return {team: item.purpose for team, item in OPEN_INTAKE.items()}


def open_skills(ecosystem: Ecosystem, skills: SkillRegistry, service: ServiceLayer, team: str) -> tuple[str, ...]:
    """Verktygen ett team har i ett öppet uppdrag: det som teamledarens profil redan öppnar för read och compute,
    utan personuppgifter, mandatkrav, delegering eller förslag som kräver godkännande."""
    if team not in OPEN_INTAKE:
        raise InvalidInputError(f"Teamet {team} tar inte emot öppna uppdrag")
    request = RunRequest(task_id="open-intake", target_team=team, goal="profil", allowed_effects=OPEN_EFFECTS)
    profile = compile_profile(ecosystem, skills, service, request=request)
    return tuple(sorted(
        d.skill for d in profile.decisions
        if d.outcome == Outcome.EXECUTE and d.kind in OPEN_EFFECTS and not d.pii and d.source != "harness"
        and not d.parameter_mandate and not d.worklist_mandate
    ))


def open_inputs(state: dict, brief: OpenBrief, *, gateways, ecosystem: Ecosystem, skills: SkillRegistry,
                services: Mapping[str, ServiceLayer]) -> tuple[dict[str, Any], str, str]:
    """Pröva beställningen och ge `(inputs, förmåga, schema)` för uppdragsposten.

    `state` är operatörens egna uppdrag (läst via lagringen, som kontrollerar ägaren): hänvisningar till andra
    deluppdrag prövas bara mot det. Inget skrivs.
    """
    if brief.target_team not in OPEN_INTAKE or brief.target_team not in services:
        raise InvalidInputError(f"Teamet {brief.target_team} tar inte emot öppna uppdrag. Se teamkatalogen.")
    _check_texts(brief)
    visible = open_skills(ecosystem, skills, services[brief.target_team], brief.target_team)
    references = _references(brief, gateways, visible)
    items = {item["id"]: item for item in current_items(state)}
    if brief.replaces:
        _check_replaced(state, items, brief)
    dependencies = _dependencies(state, items, brief, gateways.regulatory)
    inputs = {"goal": brief.goal, "references": references, "constraints": brief.constraints,
              "expected_output": brief.expected_output, "replaces": brief.replaces, "depends_on": dependencies}
    return inputs, OPEN_TASK, SCHEMA


def open_request(item: dict, limits: Limits, *, ecosystem: Ecosystem, skills: SkillRegistry,
                 service: ServiceLayer, **links: Any) -> RunRequest:
    """Körningsbeställningen för ett sparat öppet uppdrag. `links` binder körningen till uppdragets rot."""
    inputs = item["inputs"]
    team = item["team"]
    sources = ", ".join(r["handle"] for r in inputs["references"])
    return RunRequest(
        task_id=item["id"], target_team=team, limits=limits, goal=inputs["goal"],
        background="\n".join(filter(None, (
            "Beställarens källhänvisningar: " + sources if sources else "",
            "Resultat du får läsa med read_team_result (id: delar): " + "; ".join(
                f"{d['id']}: {', '.join(allowed_parts_of(d))}" for d in inputs["depends_on"]) if inputs["depends_on"] else "",
        ))),
        constraints=(*TRUSTED_CONSTRAINTS, *(f"Beställarens avgränsning: {c}" for c in inputs["constraints"])),
        expected_output=inputs["expected_output"], result_schema=SCHEMA,
        references=tuple(r["handle"] for r in inputs["references"]),
        only_skills=tuple(skill for skill in open_skills(ecosystem, skills, service, team)
                          if skill != TEAM_RESULT_SKILL or inputs.get("depends_on")),
        allowed_effects=OPEN_EFFECTS, **links,
    )


def stale_reasons(state: dict, regulatory=None) -> dict[str, str]:
    """Id och skäl för de deluppdrag i aktuell beställningsversion som inte längre kan förlitas på.

    Ett deluppdrag är inaktuellt när det ersatts (`replaces`), när det sparade resultatet inte stämmer med sin
    kontrollsumma, när en källa det bygger på ändrats eller saknas (om `regulatory` ges), när ett underlag det bygger
    på (`depends_on`, eller en tolkning för en premieeffekt) har ändrats eller saknas, eller när det själv bygger på
    något inaktuellt, även i flera led. Inget ändras och inget sparas: skälen räknas fram vid varje läsning.
    """
    items = {item["id"]: item for item in current_items(state)}
    reasons: dict[str, str] = {}
    for item in items.values():
        if replaced := item["inputs"].get("replaces"):
            reasons.setdefault(replaced, f"ersatt av {item['id']}")
    live: dict[str, str | None] = {}
    for item in items.values():
        result = item.get("result")
        if result and item.get("result_hash") and canonical_hash(result) != item["result_hash"]:
            reasons.setdefault(item["id"], "det sparade resultatet stämmer inte med sin kontrollsumma")
        if dependency_depth(items, item) > LIMITS.max_depth:
            reasons.setdefault(item["id"], "beroendekedjan är cirkulär eller för lång")
        if regulatory is None:
            continue
        for handle, sha256 in _saved_sources(item):
            if handle not in live:
                try:
                    live[handle] = regulatory.read_document(ReadRegulatoryDocumentInput(handle=handle)).document.sha256
                except (GatewayError, OSError):
                    live[handle] = None
            if live[handle] is None:
                reasons.setdefault(item["id"], f"källan {handle} finns inte längre")
            elif live[handle] != sha256:
                reasons.setdefault(item["id"], f"källan {handle} har ändrats")
    changed = True
    while changed:
        changed = False
        for item in items.values():
            if item["id"] in reasons:
                continue
            for dependency, result_hash in _built_on(item):
                source = items.get(dependency)
                if source is None:
                    why = f"beroendet {dependency} finns inte i uppdraget"
                elif dependency in reasons:
                    why = f"beror på inaktuellt {dependency}"
                elif source["status"] != "completed" or source["result_hash"] != result_hash:
                    why = f"beroendets resultat {dependency} har ändrats"
                else:
                    continue
                reasons[item["id"]] = why
                changed = True
                break
    return {ident: why for ident, why in reasons.items() if ident in items}


def _built_on(item: dict) -> list[tuple[str, str]]:
    """Underlag ett deluppdrag är bundet till, med kontrollsumman det bands vid. Ger ingen läsrätt."""
    inputs = item["inputs"]
    found = [(d["id"], d["result_hash"]) for d in inputs.get("depends_on", [])]
    if item["capability"] == IMPACT:
        found.append((inputs["basis"], inputs["hash"]))
    return found


def _saved_sources(item: dict) -> list[tuple[str, str]]:
    """Källorna ett deluppdrag bygger på: beställningens, och de som resultatet citerade eller teamet läste."""
    inputs = item["inputs"]
    found = [(r["handle"], r["sha256"]) for r in inputs.get("references", [])]
    if inputs.get("source"):
        found.append((inputs["source"], inputs["source_hash"]))
    evidence = ((item.get("result") or {}).get("output") or {}).get("evidence") or {}
    for key in ("sources", "read_sources"):
        found += [(s["handle"], s["sha256"]) for s in evidence.get(key) or []]
    return list(dict.fromkeys(found))


def dependency_depth(items: Mapping[str, dict], item: dict, _seen: frozenset[str] = frozenset()) -> int:
    """Antal beroendeled under uppdraget: 0 utan beroenden, annars 1 + djupet hos det djupaste beroendet."""
    if item["id"] in _seen:
        return LIMITS.max_depth + 1  # en cykel räknas som för djup
    deps = [items[d["id"]] for d in item["inputs"].get("depends_on", []) if d["id"] in items]
    return 1 + max(dependency_depth(items, d, _seen | {item["id"]}) for d in deps) if deps else 0


def _check_texts(brief: OpenBrief) -> None:
    texts = [brief.goal, *brief.constraints, brief.expected_output or ""]
    try:
        for text in texts:
            _check_content(text)
    except GatewayError as exc:
        raise InvalidInputError(str(exc)) from exc
    if found := personal_data_findings(texts):
        raise InvalidInputError(f"Beställningen ser ut att innehålla personuppgifter ({', '.join(found)}). "
                                "Öppna uppdrag är utan personuppgifter.")


def _references(brief: OpenBrief, gateways, visible: tuple[str, ...]) -> list[dict]:
    """Källhandtag som verkligen finns i regelregistret och som teamet själv har verktyg att läsa."""
    if brief.references and READ_DOCUMENT not in visible:
        raise InvalidInputError(f"Teamet {brief.target_team} kan inte läsa källdokument i ett öppet uppdrag")
    found = []
    for handle in dict.fromkeys(brief.references):
        try:
            document = gateways.regulatory.read_document(ReadRegulatoryDocumentInput(handle=handle)).document
        except GatewayError as exc:
            raise InvalidInputError(f"Källan {handle} finns inte eller kan inte läsas") from exc
        found.append({"handle": document.handle, "sha256": document.sha256, "version": document.version})
    return found


def _replaced(state: dict) -> dict[str, str]:
    return {item["inputs"]["replaces"]: item["id"] for item in current_items(state)
            if item["capability"] == OPEN_TASK and item["inputs"].get("replaces")}


def _check_replaced(state: dict, items: dict, brief: OpenBrief) -> None:
    old = items.get(brief.replaces)
    if old is None:
        raise InvalidInputError("Det ersatta deluppdraget finns inte i den aktuella beställningsversionen")
    if old["capability"] != OPEN_TASK or old["team"] != brief.target_team:
        raise InvalidInputError("Bara ett tidigare öppet uppdrag till samma team kan ersättas")
    if old["status"] in {"running", "interrupted"}:
        raise ConflictError("Det ersatta deluppdraget körs eller har avbrutits. Stäm av det först")
    replacer = _replaced(state).get(brief.replaces)
    # Samma nyckel är en upprepning eller ett ändrat innehåll: det avgör nyckelns egen bindning i `Coordination.order`.
    if replacer and items[replacer]["key"] != brief.key:
        raise ConflictError("Det deluppdraget är redan ersatt")
    if any(brief.replaces in (bound["basis"], bound.get("effect"))
           for bound in (*state["decisions"], *state["reviews"])):
        raise ConflictError("Ett beslut eller en granskning bygger på det deluppdraget")
    if brief.replaces in {d.id for d in brief.depends_on}:
        raise InvalidInputError("Ett uppdrag kan inte bero på det det ersätter")
    if any(_reaches(items, d.id, brief.replaces) for d in brief.depends_on):
        raise InvalidInputError("Ett uppdrag kan inte bygga på ett resultat som i sin tur bygger på det ersatta")


def _reaches(items: Mapping[str, dict], start: str, target: str, _seen: frozenset[str] = frozenset()) -> bool:
    """Om `start` är `target` eller bygger på det, direkt eller i flera led."""
    if start == target:
        return True
    if start in _seen or start not in items:
        return False
    return any(_reaches(items, dependency, target, _seen | {start}) for dependency, _ in _built_on(items[start]))


def _dependencies(state: dict, items: dict, brief: OpenBrief, regulatory=None) -> list[dict]:
    stale = stale_reasons(state, regulatory)
    result = []
    ids = [d.id for d in brief.depends_on]
    if len(set(ids)) != len(ids):
        raise InvalidInputError("Samma beroende får anges en gång, med alla delar som ska få läsas")
    for dep in brief.depends_on:
        item = items.get(dep.id)
        if item is None:
            raise InvalidInputError("Beroendet finns inte i den aktuella beställningsversionen")
        if item["status"] != "completed" or not item["result_hash"]:
            raise InvalidInputError("Beroendet är inte färdigt")
        if dep.id in stale:
            raise ConflictError(f"Beroendet är inaktuellt: {stale[dep.id]}")
        result.append({"id": dep.id, "result_hash": item["result_hash"], "allowed_parts": list(dep.allowed_parts)})
    if result and 1 + max(dependency_depth(items, items[d["id"]]) for d in result) > LIMITS.max_depth:
        raise InvalidInputError(f"Beroendekedjan överskrider gränsen på {LIMITS.max_depth} led")
    return result


def allowed_parts_of(dependency: dict) -> tuple[str, ...]:
    """Delarna ett sparat beroende ger läsrätt till. Saknas listan (äldre post) gäller minsta mängden."""
    return tuple(dependency.get("allowed_parts") or DEFAULT_PARTS)


def order_open(state: dict, data, gateways, support: OpenTasks) -> tuple[dict[str, Any], str, str]:
    """`order_open` ur verktygsindata till `(inputs, förmåga, schema)`. Ingen uppdragsspecifik förgrening: teamet väljer
    själv verktyg inom sin profil (`open_request`). Både `replaces` och ett beroende måste peka på ett tidigare
    öppet uppdrag i samma beställningsversion."""
    if data.source or data.basis or data.review_kind:
        raise InvalidInputError("order_open tar varken source, basis eller review_kind")
    items = {item["id"]: item for item in current_items(state)}
    for dep in data.depends_on:
        if dep.id not in items or items[dep.id]["capability"] != OPEN_TASK:
            raise InvalidInputError("Ett beroende måste vara ett tidigare öppet uppdrag i den här beställningsversionen")
    try:
        brief = OpenBrief(key=data.key, target_team=data.target_team or "", goal=data.goal or "",
                          references=data.references, constraints=data.constraints,
                          expected_output=data.expected_output, replaces=data.replaces, depends_on=data.depends_on)
    except ValueError as exc:
        raise InvalidInputError(f"Ogiltig öppen beställning: {exc}") from exc
    return open_inputs(state, brief, gateways=gateways, ecosystem=support.ecosystem, skills=support.skills,
                       services=support.services)


def repeats_order(existing: dict, data, brief: int) -> bool:
    """Om `order_open` med den här nyckeln redan är registrerad med samma innehåll i samma beställningsversion.

    Jämför det beställaren angav, inte källornas eller beroendenas nuvarande läge: en upprepad beställning ger
    alltid det befintliga deluppdraget (och dess eventuella `stale`), aldrig en ny körning eller ett nytt fel för att
    det redan ersatt det gamla. Ett nytt försök på ändrat underlag får en ny nyckel och `replaces`.
    """
    if existing["capability"] != OPEN_TASK or existing["brief"] != brief or data.source or data.basis:
        return False
    inputs = existing["inputs"]
    expected = data.expected_output.strip() if data.expected_output else None
    return (
        existing["team"] == data.target_team and inputs["goal"] == (data.goal or "").strip()
        and [r["handle"] for r in inputs["references"]] == list(dict.fromkeys(data.references))
        and inputs["constraints"] == [c.strip() for c in data.constraints]
        and inputs["expected_output"] == expected and inputs.get("replaces") == data.replaces
        and [(d["id"], list(allowed_parts_of(d))) for d in inputs["depends_on"]]
        == [(d.id, list(d.allowed_parts)) for d in data.depends_on]
    )


def contract_fingerprint() -> str:
    """Kontrollsumma för de öppna uppdragens kontrakt: svarsformat, intag, fasta villkor och gränser.

    Ingår i körpolicyn när funktionen är på. Ett sparat uppdrag som återupptas efter en ändring kräver manuell
    avstämning. Verktygsschemana lägger `CompanyMissions` till, som har verktygsregistret.
    """
    return canonical_hash({
        "team_answer": TeamAnswer.model_json_schema(), "answer": CoordinationAnswer.model_json_schema(),
        "read_input": ReadTeamResultInput.model_json_schema(),
        "intake": {team: item.purpose for team, item in OPEN_INTAKE.items()},
        "constraints": list(TRUSTED_CONSTRAINTS), "default_parts": list(DEFAULT_PARTS),
        "limits": [LIMITS.max_chars, LIMITS.max_references, LIMITS.max_depth],
    })
