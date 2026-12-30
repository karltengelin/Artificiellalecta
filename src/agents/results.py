"""Stegresultat för agentkörningar (Fas 3c 3c-T, flaggskeppsflöde.md §7, harness.md §10.3).

Ett uppdrag kan begära ett resultatschema (`RunRequest.result_schema`). Modellens slutsvar
tvingas då till schemat av AI-lagret, och harness kontrollerar det mot det körningen
faktiskt gjorde innan resultatet godtas:

- Varje angiven källa ska ha lästs i körningen med `read_regulatory_document`. Källans
  version och kontrollsumma tas ur gatewayens svar, inte ur modellens text.
- Varje angivet utkast ska ha skrivits i körningen med `write_draft`; referensen tas ur kvittot.
- Orkestratorns svar får stödja sig på bolagets aggregat (`READINGS`) som lästs i körningen.
  Varje tal i svaret ska då finnas i en läst källa eller i en läsning.
- Beståndsinsikten bär beräkningen från `estimate_parameter_change_impact` oförändrad.
  Modellen skriver insikten i ord; tal kommer bara från betrodd kod (harness.md §9.2).

Ett resultat som inte håller blir `needs_human` med skälen – aldrig ett godkänt steg.
Strukturerat underlag är fortfarande ingen beslutstoken: grindarna i flödet (3c-2) beslutar.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterable
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agents.dispatcher import CallStatus, DispatchOutcome
from agents.profile import EffectiveProfile
from agents.team_result_contract import KINDS, SUPPORTING_PARTS
from services.operations.product_parameters import ParameterKey

READ_DOCUMENT = "read_regulatory_document"
READ_TEAM_RESULT = "read_team_result"
WRITE_DRAFT = "write_draft"
ESTIMATE = "estimate_parameter_change_impact"
#: Bolagets aggregat som orkestratorn läser själv (B-062 G13b). Läsningen blir underlag i svaret.
READINGS = {
    "get_company_metrics": "Bolagets mått",
    "get_portfolio_snapshot": "Beståndet",
    "get_premium_flows": "Premieflöden",
    "get_capital_buffer_check": "Kapitalbuffertens kontroll",
    "get_case_overview": "Ärendeläget",
    "get_receivables_overview": "Premiefordringarna",
    "get_pension_overview": "Uttagsflödet",
    # Aktuariens läsningar när centralen ställer en öppen fråga (B-062 G13c)
    "list_valuation_runs": "Värderingskörningarna",
    "get_valuation_run": "Värderingskörningen",
    "get_valuation_close": "Kvartalsbokslutets underlag",
    "list_valuation_bases": "Antagandebiblioteket",
    "get_valuation_basis": "Värderingsgrunden",
}
#: Rapporter, presentationer och flödesbilder (B-062 G14); talen i dem kontrolleras som i svaret
DOCUMENTS = {"create_documentation", "create_presentation", "create_flow_diagram"}
#: Centralens öppna fråga till aktuarien; orkestratorns tal ska finnas i aktuariens svar
QUESTION = "answer_actuarial_question"
#: Öppet uppdrag till ett team (D1): kontraktet i company_open_tasks, svaret är TeamAnswer
OPEN_TASK = "answer_open_task"
LIST_DOCUMENTS = "list_regulatory_documents"
#: Frikopplade svarsförmågor: orkestratorns tal ska finnas i teamets svar (se _answer_texts)
FREE_ANSWERS = {QUESTION, OPEN_TASK}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ProposedParameterChange(_Strict):
    key: ParameterKey = Field(description="Parametern som ändras, t.ex. premium_age_end")
    current_value: Decimal = Field(description="Värdet som gäller i dag enligt get_product_parameters")
    new_value: Decimal = Field(description="Värdet enligt källan")
    valid_from: date = Field(description="Första premiemånad som omfattas (månadsförsta)")
    rule_id: str = Field(description="Produktregeln som bär värdet, t.ex. PR-ITP1-013")
    rationale: str = Field(description="Var i källan ändringen står och hur den tolkas")


class InterpretationProposal(_Strict):
    """Steg 1: compliance tolkar en källa till produktregler och parametrar."""

    summary: str = Field(description="Ändringen och tolkningen i några meningar")
    affected_rules: list[str] = Field(description="Produktregler som berörs, t.ex. PR-ITP1-013 och PR-ITP1-016")
    parameter_changes: list[ProposedParameterChange] = Field(description="Föreslagna parameterändringar")
    customer_impact: str = Field(description="Vad ändringen betyder för de försäkrade, utan personuppgifter")
    uncertainties: list[str] = Field(description="Osäkerheter och frågor till operatören")
    source_handles: list[str] = Field(description="Handtag för dokument du har läst i den här körningen")
    draft_names: list[str] = Field(description="Filnamn för utkast du har skrivit i den här körningen")


class PortfolioImpactResult(_Strict):
    """Steg 2: aktuarien tar fram beståndsinsikten för den godkända ändringen."""

    insight: str = Field(description="Insikten i ord. Tal hämtas ur beräkningen – räkna inte själv")
    key_findings: list[str] = Field(description="De viktigaste iakttagelserna, med år där det passar")
    uncertainties: list[str] = Field(description="Begränsningar och antaganden som påverkar slutsatsen")
    source_handles: list[str] = Field(description="Handtag för dokument du har läst i den här körningen")
    draft_names: list[str] = Field(description="Filnamn för utkast du har skrivit i den här körningen")


class CompanyInterpretation(InterpretationProposal):
    change_kind: Literal["parameter", "code", "mixed", "unsupported", "interpretation_only"]
    effective_on: date | None = Field(description="Giltighet enligt källan, eller null om den ännu är okänd")
    code_dependency: str = Field(max_length=1200, description="Vilken ny logik eller annan förmåga som behövs")


class CaseAnswer(_Strict):
    """Deluppdrag i ett ärende. Ett modellsvar bevisar aldrig att ärendet är genomfört."""

    status: Literal["answered", "needs_information", "needs_human"]
    summary: str = Field(min_length=1, max_length=12000)
    questions: list[str] = Field(max_length=8)
    limitations: list[str] = Field(max_length=8)


class ActuarialAnswer(_Strict):
    """Öppet aktuariellt uppdrag, med verifierbara analysreferenser."""

    status: Literal["answered", "needs_information", "needs_human"]
    summary: str = Field(min_length=1, max_length=12000)
    questions: list[str] = Field(max_length=8)
    limitations: list[str] = Field(max_length=12)
    analysis_refs: list[str] = Field(max_length=15, description="Id:n som arbetsbänken gav eller läste i denna körning")


class TeamAnswer(_Strict):
    """Svar på ett öppet uppdrag till ett team (D1, `agents.company_open_tasks`).

    Teamet kan svara, avstå, efterfråga information eller peka på ytterligare team. Avståendet och
    frågorna ska ha innehåll, och rekommenderade team är förslag – aldrig en beställning.
    """

    status: Literal["answered", "declined", "needs_information", "needs_human"]
    summary: str = Field(min_length=1, max_length=4000, description="Slutsatsen i några meningar")
    questions: list[str] = Field(max_length=8, description="Frågor till beställaren vid needs_information")
    limitations: list[str] = Field(
        max_length=12, description="Begränsningar och osäkerheter. Vid declined: skälet till att du avstår")
    source_handles: list[str] = Field(max_length=12, description="Handtag för dokument du har läst i körningen")
    suggest_teams: list[str] = Field(
        max_length=4, description="Team (id ur team_ids) vars kompetens uppgiften också kräver. Tom lista om inga")


class HandlerAnswer(_Strict):
    """Handläggarens samtal och sidochattar (projekt 12 steg 5, B-063).

    Talen i svaret ska finnas i det som lästes i körningen. `subjects` är personer, försäkringar eller
    ärenden ur det lästa som handläggaren kan välja att fråga vidare om; modellen läser dem aldrig själv
    utan att handläggaren väljer (B-063 H2).
    """

    status: Literal["answered", "needs_information", "needs_human"]
    summary: str = Field(min_length=1, max_length=12000)
    questions: list[str] = Field(max_length=8)
    limitations: list[str] = Field(max_length=8)
    subjects: list[str] = Field(max_length=6, description=(
        "Personnummer (12 siffror), försäkringsnummer (AL-NNNNNN) eller ärendenummer (CASE-NNNNNN) ur det du läst i "
        "körningen som handläggaren kan välja att fråga vidare om. Tom lista om inga."))


#: Handläggarens läsningar som blir underlag i svaret (B-063)
HANDLER_READINGS = {
    "list_cases": "Ärendelistan", "list_insured_persons": "Beståndslistan", "list_invoices": "Fakturorna",
    "get_receivables": "Fordringarna", "get_case": "Ärendet", "get_insured_overview": "Försäkringsöversikten",
    "get_premium_history": "Premiehistoriken", "get_salary_reports": "Löneunderlagen",
    "calculate_premium_preview": "Premieberäkningen", "get_product_parameters": "Produktparametrarna",
    "start_case_work": "Startade ärendeuppdrag",
}


class CoordinationAnswer(_Strict):
    status: Literal["answered", "waiting", "needs_information", "needs_human"]
    summary: str = Field(min_length=1, max_length=2500)
    source_handles: list[str] = Field(max_length=12)
    assignment_refs: list[str] = Field(max_length=10)


class CapitalDraftAnswer(_Strict):
    status: Literal["prepared", "needs_human"]
    summary: str = Field(min_length=1, max_length=1500)
    draft_ref: str | None = Field(description="Verktygets utkastkvittens, eller null vid väntan utan utkast")


class CapitalDialogueAnswer(_Strict):
    status: Literal["answered", "needs_human"]
    summary: str = Field(min_length=1, max_length=2500)


CAPITAL_READINGS = {
    "read_capital_market": "Källtäckning för rapportanalysen",
    "read_capital_watch": "Morgonbevakningens täckning och uppföljning",
    "read_capital_order": "Kontrollerat orderunderlag",
    "preview_capital_order": "Riskprövad orderberäkning",
    "search_capital_news": "Publika börs- och centralbanksflöden",
    "read_capital_portfolio": "Simulerad portfölj och orderläge",
    "read_capital_lakebase_status": "Kapitalets driftstatus i Lakebase",
    "read_capital_approved_period": "Godkänt periodunderlag för kapital",
}


RESULT_SCHEMAS: dict[str, type[_Strict]] = {
    "CapitalDraftAnswer": CapitalDraftAnswer,
    "CapitalDialogueAnswer": CapitalDialogueAnswer,
    "CoordinationAnswer": CoordinationAnswer,
    "CompanyInterpretation": CompanyInterpretation,
    "ActuarialAnswer": ActuarialAnswer,
    "TeamAnswer": TeamAnswer,
    "CaseAnswer": CaseAnswer,
    "HandlerAnswer": HandlerAnswer,
    "InterpretationProposal": InterpretationProposal,
    "PortfolioImpactResult": PortfolioImpactResult,
}


class ResultError(Exception):
    """Resultatet stämmer inte med körningen."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems = tuple(problems)
        super().__init__("; ".join(self.problems))


def schema_for(name: str | None) -> type[_Strict] | None:
    if name is None:
        return None
    try:
        return RESULT_SCHEMAS[name]
    except KeyError:
        raise ValueError(f"Okänt resultatschema: {name!r} (kända: {', '.join(RESULT_SCHEMAS)})") from None


def summary_of(result: BaseModel) -> str:
    return getattr(result, "summary", None) or getattr(result, "insight", None) or getattr(result, "conclusion", "")


def verify(
    result: BaseModel, profile: EffectiveProfile, dispatches: Iterable[DispatchOutcome],
    *, current: Callable[[BaseModel], Iterable[str]] | None = None,
) -> dict[str, Any]:
    """Resultatet med harness bevis – eller ResultError med alla skäl.

    `current` är betrodd kods kontroll mot läget utanför körningen (i dag orkestratörens sparade uppdrag): skäl att
    neka som inte syns i körningens egna verktygssvar.
    """
    operation_of = {d.skill: d.operation for d in profile.decisions}
    sources: dict[str, dict] = {}
    source_text: dict[str, list[str]] = {}
    drafts: dict[str, dict] = {}
    estimate: dict | None = None
    read_case = False
    analyses = {}
    assignments = {}
    capital_drafts = set()
    readings: list[dict] = []
    documents: list[dict] = []
    outputs: list[dict] = []  # allt som lästes eller räknades, för teamens dokument
    team_results: list[dict] = []
    for outcome in dispatches:
        for call in outcome.calls:
            if call.status != CallStatus.DONE:
                continue
            output = json.loads(call.result.content).get("output") or {}
            operation = operation_of.get(call.skill)
            if operation == READ_TEAM_RESULT:
                # Ett annat teams resultat är underlag. Bara delen facts (verifierade läsningar) kan ge stöd åt tal, och
                # då bara i ett TeamAnswer. Ursprung, versioner, kontrollsummor och agenttext räknas aldrig (B-066).
                part = output.get("part")
                team_results.append({k: output.get(k) for k in ("ref", "part", "kind", "origin")})
                if (isinstance(result, TeamAnswer) and part in SUPPORTING_PARTS and output.get("kind") == KINDS[part]
                        and isinstance(output.get("content"), list)):
                    readings += [{"operation": f["operation"], "title": f["title"], "output": f["output"], "relayed": True}
                                 for f in output["content"] if isinstance(f, dict) and "output" in f]
                continue
            if operation in {"save_equity_draft", "save_portfolio_draft"} and output.get("draft_ref"):
                capital_drafts.add(output["draft_ref"])
            if operation == "coordinate_company_work":
                for item in output.get("data", {}).get("assignments", []):
                    assignments[item["id"]] = item
            if operation == "actuarial_workbench":
                delivery = output.get("payload", {})
                if "id" in delivery and "content" in delivery:
                    analyses[delivery["id"]] = delivery
            read_case |= operation == "get_case"
            if operation in DOCUMENTS:
                documents.append(output)
            elif operation != WRITE_DRAFT:
                outputs.append(output)
            if operation in READINGS and isinstance(result, (CoordinationAnswer, ActuarialAnswer)):
                readings.append({"operation": operation, "title": READINGS[operation], "output": output})
            elif (isinstance(result, TeamAnswer) and operation not in {READ_DOCUMENT, WRITE_DRAFT, LIST_DOCUMENTS}
                  and operation not in DOCUMENTS):
                # Allt teamet läste eller räknade fram är underlag. Dokumenttext räknas via källtexten nedan.
                readings.append({"operation": operation, "title": READINGS.get(operation, operation), "output": output})
            if operation in CAPITAL_READINGS and isinstance(result, CapitalDialogueAnswer):
                readings.append({"operation": operation, "title": CAPITAL_READINGS[operation], "output": output})
            if operation in HANDLER_READINGS and isinstance(result, HandlerAnswer):
                title = HANDLER_READINGS[operation]
                if operation in {"get_case", "start_case_work"} and isinstance(output, dict) and output.get("case_number"):
                    title = f"{title} · {output['case_number']}"
                readings.append({"operation": operation, "title": title, "output": output})
            if operation == READ_DOCUMENT:
                doc = output["document"]
                sources[doc["handle"]] = {
                    "handle": doc["handle"], "kind": doc["kind"], "title": doc["title"], "version": doc["version"],
                    "sha256": doc["sha256"], "fictional": doc["fictional"],
                }
                if isinstance(result, (CoordinationAnswer, TeamAnswer)):
                    source_text.setdefault(doc["handle"], []).append(output["text"])
            elif operation == WRITE_DRAFT:
                drafts[output["name"]] = {"name": output["name"], "title": output["title"],
                                          "reference": output["reference"], "sha256": output["sha256"]}
            elif operation == ESTIMATE:
                estimate = output
    handles, names = getattr(result, "source_handles", ()), getattr(result, "draft_names", ())
    problems = [f"källan {h} är inte läst i körningen" for h in handles if h not in sources]
    problems += [f"utkastet {n} är inte skrivet i körningen" for n in names if n not in drafts]
    evidence: dict[str, Any] = {
        "sources": [sources[h] for h in handles if h in sources],
        "drafts": [drafts[n] for n in names if n in drafts],
    }
    if isinstance(result, InterpretationProposal) and not result.source_handles:
        problems.append("tolkningen anger ingen läst källa")
    if isinstance(result, CaseAnswer) and not read_case:
        problems.append("ärendet har inte lästs med get_case i körningen")
    if isinstance(result, CapitalDraftAnswer):
        if (result.status == "prepared" or result.draft_ref is not None) and result.draft_ref not in capital_drafts:
            problems.append("beredningen saknar en utkastkvittens från den här körningen")
        evidence["capital_draft"] = result.draft_ref
    if isinstance(result, CapitalDialogueAnswer):
        if result.status == "answered" and not readings:
            problems.append("svaret kräver minst en läsning från kapitaldialogens verktyg")
        values, dates = _values_and_dates([r["output"] for r in readings])
        problems += [f"talet {n} i svaret saknar stöd i kapitalunderlaget"
                     for n in _unsupported([result.summary], values, dates)]
        evidence["readings"] = [{"operation": r["operation"], "title": r["title"], "sha256": _sha(r["output"])}
                                for r in readings]
    if isinstance(result, CoordinationAnswer):
        refs = result.assignment_refs
        problems += [f"deluppdraget {ref} har inte lästs i körningen" for ref in refs if ref not in assignments]
        if result.status == "answered" and not (handles or readings or any(
                assignments.get(ref, {}).get("status") == "completed" for ref in refs)):
            problems.append("svaret kräver en läst bolagskälla, en läsning av bolagets aggregat "
                            "eller ett läst specialistresultat")
        # Varje tal i svaret ska stå i något av det som lästes: en läsning, ett läst källutdrag eller ett läst
        # delsvar. Det gäller alla status och alla kombinationer av team (D1: tidigare kontrollerades bara svar
        # som hänvisade till inga eller bara öppna aktuariefrågor). Premie- och kapitalanalyser undantas: de
        # beskrivs i ord med hänvisning till den sparade beräkningen.
        source_snippets = [snippet for h in handles for snippet in source_text.get(h, ())]
        source_snippets += [text for ref in refs for text in _answer_texts(assignments.get(ref, {}))]
        values, dates = _values_and_dates([r["output"] for r in readings])
        capabilities = [assignments.get(ref, {}).get("capability") for ref in refs]
        if any(capability in {"estimate_premium_effect", "analyze_capital_report"} for capability in capabilities):
            problems += [f"beskriv analysen i ord och hänvisa till den sparade beräkningen i stället för talet {n}"
                         for n in _unsupported([result.summary], set(), set())]
        else:
            doc_numbers = {n for n in _unsupported([result.summary], values, dates)
                           if not _in_texts(n, source_snippets)}
            answers = ("aktuariens svar" if capabilities and all(c == QUESTION for c in capabilities)
                       else "teamens svar")
            places = ["det lästa källutdraget", *(["bolagets aggregat"] if readings else []),
                      *([answers] if refs else [])]
            where = "i " + (" eller i ".join(places) if len(places) < 3 else
                            f"{places[0]}, i {places[1]} eller i {places[2]}")
            problems += [f"talet {n} saknar stöd {where}" for n in sorted(doc_numbers)]
        for document in documents:
            problems += [f"talet {n} i {document['name']} saknar stöd i det som lästes i körningen"
                         for n in _unsupported(document["figures"], values, dates) if not _in_texts(n, source_snippets)]
        evidence["documents"] = [{k: v for k, v in d.items() if k != "figures"} for d in documents]
        evidence["assignments"] = [assignments[ref] for ref in refs if ref in assignments]
        evidence["readings"] = [{"operation": r["operation"], "title": r["title"], "sha256": _sha(r["output"])}
                                for r in readings]
    if isinstance(result, TeamAnswer):
        values, dates = _values_and_dates([r["output"] for r in readings if not r.get("relayed")])
        relayed_values, relayed_dates = _values_and_dates([r["output"] for r in readings if r.get("relayed")], strict=True)
        values, dates = values | relayed_values, dates | relayed_dates
        snippets = [text for texts in source_text.values() for text in texts]
        problems += [f"talet {n} i svaret finns varken i en läsning eller i ett läst källutdrag"
                     for n in _unsupported([result.summary, *result.limitations], values, dates, loose=_LOOSE_TEAM)
                     if not _in_texts(n, snippets)]
        if result.status == "answered" and not (handles or readings):
            problems.append("ett svar kräver minst en läst källa eller en läsning eller beräkning i körningen")
        if result.status == "declined" and not result.limitations:
            problems.append("ett avstående kräver skälet i limitations")
        if result.status == "needs_information" and not result.questions:
            problems.append("needs_information kräver minst en fråga i questions")
        unknown = [t for t in result.suggest_teams if t not in profile.team_ids or t == profile.team]
        problems += [f"rekommenderat team {t} finns inte bland bolagets team eller är det egna teamet"
                     for t in unknown]
        evidence["readings"] = [{"operation": r["operation"], "title": r["title"], "sha256": _sha(r["output"]),
                                 **({"relayed": True} if r.get("relayed") else {})} for r in readings]
        # Teamets egna läsningar sparas så att ett annat team kan läsa dem som verifierade fakta (D3). Vidareförda
        # läsningar sparas inte: ett resultat är bara fakta hos det team som själv läste eller räknade fram dem.
        facts = [{"operation": r["operation"], "title": r["title"], "sha256": _sha(r["output"]), "output": r["output"]}
                 for r in readings if not r.get("relayed")]
        if len(json.dumps(facts, default=str)) <= MAX_STORED_FACT_BYTES:
            evidence["facts"] = facts
        else:
            evidence["facts"], evidence["facts_omitted"] = [], len(facts)
        # Även källor som lästes utan att citeras bär talen: ändras någon av dem blir svaret inaktuellt (E2).
        evidence["read_sources"] = [{"handle": h, "sha256": s["sha256"]} for h, s in sources.items()]
        evidence["team_results"] = team_results
        evidence["suggest_teams"] = list(dict.fromkeys(result.suggest_teams))
    if isinstance(result, ActuarialAnswer):
        problems += [f"analysen {ref} har inte lästs eller skapats i körningen"
                     for ref in result.analysis_refs if ref not in analyses]
        cited = [analyses[ref]["content"] for ref in result.analysis_refs if ref in analyses]
        cited += [r["output"] for r in readings]
        evidence["readings"] = [{"operation": r["operation"], "title": r["title"], "sha256": _sha(r["output"])}
                                for r in readings]
        if cited:
            values, dates = _values_and_dates(cited)
            problems += [f"talet {n} i svaret finns inte i analysunderlaget"
                         for n in _unsupported([result.summary, *result.limitations], values, dates,
                                               loose=_LOOSE_ACTUARY)]
        else:
            problems += [f"talet {n} saknar läst analysunderlag"
                         for n in _unsupported([result.summary], {Decimal(0), Decimal(1)}, set())]
        evidence["analyses"] = [{k: v for k, v in analyses[ref].items() if k != "content"}
                                for ref in result.analysis_refs if ref in analyses]
    if isinstance(result, HandlerAnswer):
        # Talkontroll som för aktuarien: talen ska finnas i det som lästes eller räknades i körningen (B-063)
        values, dates = _values_and_dates(outputs)
        problems += [f"talet {n} i svaret saknar stöd i det som lästes i körningen"
                     for n in _unsupported([result.summary, *result.limitations], values, dates,
                                           loose=_LOOSE_HANDLER)]
        read_text = json.dumps(outputs, ensure_ascii=False, default=str)
        problems += [f"{subject} har inte lästs i körningen" for subject in result.subjects
                     if not _SUBJECT.fullmatch(subject) or subject not in read_text]
        evidence["readings"] = [{"operation": r["operation"], "title": r["title"], "sha256": _sha(r["output"])}
                                for r in readings]
        evidence["sources"] = list(sources.values())
    if documents and not isinstance(result, CoordinationAnswer):
        # Teamens rapporter och bilder: talen ska finnas i det som lästes eller räknades i körningen (G14)
        values, dates = _values_and_dates(outputs)
        problems += [f"talet {n} i {document['name']} saknar stöd i det som lästes i körningen"
                     for document in documents for n in _unsupported(document["figures"], values, dates)]
        evidence["documents"] = [{k: v for k, v in d.items() if k != "figures"} for d in documents]
    if isinstance(result, PortfolioImpactResult):
        if estimate is None:
            problems.append("ingen beräkning med estimate_parameter_change_impact i körningen")
        evidence["estimate"] = estimate
    if current is not None:
        problems += current(result)
    if problems:
        raise ResultError(problems)
    return {
        "schema": type(result).__name__,
        "result": result.model_dump(mode="json"),
        "evidence": evidence,
    }


#: Det handläggaren kan välja ur ett svar (B-063 H2): personnummer, försäkrings- eller ärendenummer
_SUBJECT = re.compile(r"\d{12}|AL-\d{6}|CASE-\d{6}")
#: Tal som får stå i texten utan att vara mätvärden: småcellsgränsen 1–9/10 och fönstret 11/12 månader
#: Tak för vad ett resultat sparar av teamets egna läsningar som fakta åt andra team. Större mängd sparas inte alls.
MAX_STORED_FACT_BYTES = 24_000
_STRUCTURAL_NUMBERS = {Decimal(n) for n in (1, 9, 10, 11, 12)}
#: Fasta tal som får stå utan stöd när de inte följs av ett mått (belopp, procent, antal). Per svarstyp.
_LOOSE_TEAM = frozenset(Decimal(n) for n in (0, 1, 2, 100))
_LOOSE_ACTUARY = frozenset(Decimal(n) for n in (0, 1, 2, 10, 95, 100))
_LOOSE_HANDLER = frozenset(Decimal(n) for n in (0, 1, 2, 10, 20, 24, 100))
#: Ett tal som följs av ett av dessa ord är ett mått. Det får aldrig godtas som struktur, fast tal eller del av
#: ett datum: det ska stå som just det talet i en läsning eller ett läst underlag.
_MEASURE = re.compile(
    r"\s?(?:kr|kronor|sek|usd|eur|mkr|msek|tkr|miljon\w*|miljard\w*|tusen|%|procent|promille|prisbasbelopp|"
    r"basbelopp|ibb|försäkrade|arbetsgivare|ärenden|personer)(?!\w)", re.IGNORECASE)
_ISO_DATE = re.compile(r"(?<![\w-])(\d{4})-(\d{2})(?:-(\d{2}))?(?![\w-])")
_SPACES = r"[ \u00a0\u202f]"  # mellanslag, hårt och smalt hårt mellanslag
_NUMBER = re.compile(rf"(?<![\w§.,-])\d{{1,3}}(?:{_SPACES}\d{{3}})+(?:[.,]\d+)?(?![\w-])"
                     r"|(?<![\w§.,-])\d+(?:[.,]\d+)?(?![\w-])")




def _answer_texts(view: dict) -> list[str]:
    """Texter och tal i ett läst delsvar som orkestratorn får återge som fakta.

    Bara det som redan är kontrollerat räknas: i ett team- eller aktuariesvar `summary` och `limitations`
    (talen i dem har prövats mot teamets läsningar), i en tolkning dess strukturerade parameterändringar och
    giltighetsdag. Frågor, rekommenderade team, referenser och fri text i en tolkning (osäkerheter, kundpåverkan,
    motiveringar) ger inget stöd: ett tal som bara står där är obekräftat.
    """
    result = view.get("result") or {}
    found: list[str] = []

    def leaves(node: Any) -> None:
        if isinstance(node, dict):
            for value in node.values():
                leaves(value)
        elif isinstance(node, (list, tuple)):
            for value in node:
                leaves(value)
        elif node is not None and not isinstance(node, bool):
            found.append(str(node))

    if "parameter_changes" in result:
        structured = ("key", "current_value", "new_value", "valid_from", "rule_id")
        leaves([[{k: change.get(k) for k in structured} for change in result["parameter_changes"]],
                result.get("effective_on")])
    else:
        found += [result.get("summary") or "", *(result.get("limitations") or ())]
    return found


def _to_decimal(raw: str) -> Decimal:
    return Decimal(re.sub(_SPACES, "", raw).replace(",", "."))


def _in_texts(number: str, snippets: Iterable[str]) -> bool:
    """Talet eller datumet står som en egen uppgift i någon text: samma värde, hela tal för hela tal.

    Ett tal godtas inte för att det är en del av ett annat tal (45 i 0,045, 169 000 i 1 169 000), och
    5 matchar inte 0,05: ingen omräkning mellan procent och decimaler görs utan verifierad enhet.
    Decimalkomma och decimalpunkt är samma tecken, och mellanrum i grupperade tal ignoreras.
    """
    if _ISO_DATE.fullmatch(number):
        return any(m[0] == number for text in snippets for m in _ISO_DATE.finditer(text))
    wanted = _to_decimal(number)
    return any(_to_decimal(m[0]) == wanted for text in snippets for m in _NUMBER.finditer(_ISO_DATE.sub(" ", text)))


def _sha(value: Any) -> str:
    """Kontrollsumma för en läsning, så att svaret går att knyta till exakt det som lästes."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


#: Nycklar vars värden är teknik, inte verksamhet: versioner, kontrollsummor, identifierare och handtag.
_TECHNICAL_KEYS = frozenset({
    "sha256", "hash", "result_hash", "checksum", "version", "schema_version", "revision", "id", "run", "run_id",
    "ref", "handle", "reference", "draft_ref", "delivery_id", "assignment", "origin", "policy", "contract",
})


def reading_hash(value: Any) -> str:
    return _sha(value)


def _values_and_dates(outputs: Iterable[dict[str, Any]], *, strict: bool = False) -> tuple[set[Decimal], set[date]]:
    """Alla tal och datum i verktygssvaren – belopp exakt och avrundade till hela kronor.

    `strict` gäller läsningar som kommer från ett annat team: tekniska nycklar (versioner, kontrollsummor,
    identifierare) räknas inte, och siffror plockas inte ur fri text. Bara riktiga tal, decimalsträngar och datum.
    """
    values: set[Decimal] = set()
    dates: set[date] = set()

    def walk(node: Any, key: str = "") -> None:
        if strict and key in _TECHNICAL_KEYS:
            return
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, bool) or node is None:
            return
        elif isinstance(node, (int, float)):
            values.add(Decimal(str(node)))
        elif isinstance(node, str):
            if key == "read_at":
                dates.add(datetime.fromisoformat(node).date())
            elif _ISO_DATE.fullmatch(node) and node.count("-") == 2:
                d = date.fromisoformat(node)
                dates.add(d)
                if key == "period_to":  # exklusivt slut: periodens sista dag
                    dates.add(d - timedelta(days=1))
            else:
                try:
                    value = Decimal(node)
                except InvalidOperation:  # etiketter som 1960–1969: talen i etiketten får nämnas
                    if strict:
                        return
                    values.update(Decimal(n) for n in re.findall(r"\d+", node))
                    return
                values.update({value, value.quantize(Decimal(1))})

    for output in outputs:
        walk(output)
    return values, dates


def _unsupported(texts: Iterable[str], values: set[Decimal], dates: set[date],
                 loose: frozenset[Decimal] = frozenset()) -> list[str]:
    """Tal och ISO-datum i texterna som saknar stöd.

    Ett tal utan följande mått kan stödjas av ett värde, av ett fast tal (`loose`), av en strukturell gräns
    eller av en del av ett datum. Ett tal med mått (kr, procent, antal försäkrade och liknande) kan bara
    stödjas av ett värde ur en läsning: de undantagen får inte släppa igenom ett påhittat belopp.
    """
    allowed = set(_STRUCTURAL_NUMBERS) | set(loose) | values
    allowed |= {Decimal(part) for d in dates for part in (d.year, d.month, d.day)}
    months = {(d.year, d.month) for d in dates}
    found: list[str] = []
    for text in texts:
        for match in _ISO_DATE.finditer(text):
            year, month, day = int(match[1]), int(match[2]), match[3]
            ok = (year, month) in months if day is None else any(
                (d.year, d.month, d.day) == (year, month, int(day)) for d in dates)
            if not ok:
                found.append(match[0])
        plain = _ISO_DATE.sub(" ", text)
        for match in _NUMBER.finditer(plain):
            raw = match[0]
            try:
                value = _to_decimal(raw)
            except InvalidOperation:  # pragma: no cover – mönstret ger bara tal
                found.append(raw)
                continue
            pool = values if _MEASURE.match(plain, match.end()) else allowed
            if value not in pool:
                found.append(raw)
    return found
