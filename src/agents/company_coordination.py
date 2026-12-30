"""Samordningsverktyget arbetar med ett betrott anspråk och en aktuell beställning."""

from uuid import uuid4

from agents.company_capabilities import (
    ACTIVATE,
    CAPITAL_REPORT,
    DEVELOP,
    IMPACT,
    INTERPRET,
    QUESTION,
    accepted_interpretation,
    check_drafts,
    checked_effect,
    current_items,
    fresh_sources,
    interpretation,
    interpretation_for,
    supports_development,
    supports_parameter,
)
from agents.company_open_tasks import (
    OpenTasks,
    order_open,
    repeats_order,
    stale_reasons,
)
from agents.company_tools import TEAM, CoordinationInput, CoordinationResult
from agents.gateways import GatewayError, ReadRegulatoryDocumentInput
from agents.gateways.drafts import _check_content
from agents.results import OPEN_TASK, CoordinationAnswer
from capital.report_case import ATLAS_SCOPE, atlas_access
from services.errors import ConflictError, InvalidInputError, ServiceError
from utils.checksums import canonical_hash

MAX_ASSIGNMENTS = 8


def current_staleness(state, regulatory, *, capital=None, actor=None) -> dict[str, str]:
    """Id och skäl för de aktuella deluppdrag vars underlag inte längre gäller, räknat mot läget just nu."""
    stale = stale_reasons(state, regulatory)
    for item in current_items(state):
        if item["capability"] == CAPITAL_REPORT and item["status"] == "completed" and capital:
            active = capital.workspace(actor).current_request(atlas_access(actor.id, "operator"))
            if active.model_dump(mode="json") != item["inputs"]["request"]:
                stale.setdefault(item["id"], "kapitalrapporten har fått en ny källversion")
    return stale


def final_problems(state, status: str, refs, stale: dict[str, str]) -> list[str]:
    """Skäl att neka ett slutsvar, ur det sparade läget och inte ur vad modellen sett i körningen.

    Ett svar får aldrig hänvisa till ett inaktuellt eller ersatt deluppdrag. Ett `answered` ska dessutom redovisa
    allt utfört arbete som fortfarande gäller. En tolkning som en citerad premieeffekt bygger på räknas som
    redovisad genom den. Inaktuellt arbete behöver inte göras om: det får utelämnas, och betrodd kod noterar det.
    """
    items = {item["id"]: item for item in current_items(state)}
    problems = [f"deluppdraget {ref} är inaktuellt ({stale[ref]}) och får inte användas" for ref in refs if ref in stale]
    if status == "answered":
        covered = set(refs) | {items[ref]["inputs"]["basis"] for ref in refs
                               if ref in items and items[ref]["capability"] == IMPACT}
        problems += [f"deluppdraget {ident} ({item['key']}) är utfört och gäller fortfarande men saknas i "
                     "assignment_refs; läs det med status och redovisa det"
                     for ident, item in items.items()
                     if item["status"] == "completed" and ident not in stale and ident not in covered]
    return problems


class Coordination:
    def __init__(self, store, gateways, ident, actor, run, *, teams, capital=None, open_tasks: OpenTasks | None = None):
        self.store = store
        self.gateways = gateways
        self.ident = ident
        self.actor = actor
        self.run = run
        self.teams = teams
        self.capital = capital
        self.open_tasks = open_tasks  # None: öppna uppdrag är avstängda (standard)

    def invoke(self, team: str, run: str, data: CoordinationInput) -> CoordinationResult:
        if team != TEAM or run != self.run:
            raise GatewayError("denied", "Samordningsverktyget kräver orkestratörens aktuella anspråk", security=True)
        if data.action == "order_open" and self.open_tasks is None:
            raise GatewayError("denied", "Öppna uppdrag är inte aktiverade i den här miljön", security=True)
        try:
            if data.action in ("status", "catalog"):
                state = self.store.get(self.ident, self.actor)["state"]
                if state["claim"] != run:
                    raise ConflictError("Anspråket har avslutats")
                output = self.status(state) if data.action == "status" else {
                    "teams": self.teams, **({"open_tasks": self.open_tasks.intake()} if self.open_tasks else {})}
                return CoordinationResult(data=output)
            with self.store.edit(self.ident, self.actor, claim=run) as state:
                result = (self.order(state, data) if data.action in ("order", "order_open")
                          else self.review(state, data))
            return CoordinationResult(data=result)
        except ServiceError as exc:
            raise GatewayError("contract", str(exc)) from exc

    def stale(self, state) -> dict[str, str]:
        return current_staleness(state, self.gateways.regulatory, capital=self.capital, actor=self.actor)

    def answer_problems(self, team: str, run: str, result) -> list[str]:
        """Harness kontroll av orkestratörens slutsvar mot det sparade uppdraget (anropas av `agents.loop`)."""
        if team != TEAM or run != self.run or not isinstance(result, CoordinationAnswer):
            return []
        try:
            state = self.store.get(self.ident, self.actor)["state"]
            return final_problems(state, result.status, result.assignment_refs, self.stale(state))
        except (ServiceError, GatewayError) as exc:
            return [f"uppdragets aktuella läge kunde inte kontrolleras: {exc}"]

    def status(self, state):
        items = []
        stale = self.stale(state)
        for item in current_items(state):
            view = {k: item[k] for k in ("id", "key", "capability", "team", "status", "run", "result_hash")}
            inputs = item["inputs"]
            if inputs.get("replaces"):
                view["replaces"] = inputs["replaces"]
            if item.get("superseded_by"):
                view["superseded_by"] = item["superseded_by"]
            if inputs.get("depends_on"):
                view["depends_on"] = [{"id": d["id"], "allowed_parts": d["allowed_parts"]} for d in inputs["depends_on"]]
            if reason := stale.get(item["id"]):
                view["stale"] = reason
            # Inaktuellt innehåll lämnas inte ut: det får inte användas, och beställningen räcker för att planera om.
            if item["result"] and (reason is None or item["capability"] == CAPITAL_REPORT):
                output = item["result"].get("output")
                if output:
                    view["sources"] = output["evidence"]["sources"]
                    estimate = output["evidence"].get("estimate")
                    if estimate:
                        view["estimate_status"] = estimate["totals_status"]
                        view["estimate_period"] = [estimate["period_from"], estimate["period_to"]]
                    else:
                        view["result"] = output["result"]
                else:
                    view["message"] = item["result"]["summary"]
                    view["uncertainties"] = item["result"].get("uncertainties", [])
            else:
                # Ett segment har inget minne av tidigare beställningar: utan resultat visas vad som beställdes.
                view.update({k: inputs[k] for k in ("goal", "source", "constraints", "expected_output") if inputs.get(k)})
                if inputs.get("references"):
                    view["references"] = [r["handle"] for r in inputs["references"]]
            if item["capability"] == CAPITAL_REPORT and item["status"] == "completed" and reason:
                view.update(status="needs_information", message="Ny källversion kräver en ny kapitalbeställning.")
            items.append(view)
        return {"assignments": items, "reviews": state["reviews"],
                "decisions": [d for d in state["decisions"] if d["brief"] == len(state["briefs"])],
                "external": state["external"], "effects": state["effects"]}

    def order(self, state, data):
        team = data.target_team
        if not data.key or data.review_kind:
            raise InvalidInputError("Ange mottagande team och en stabil beställningsnyckel")
        if data.action != "order_open" and (data.references or data.constraints or data.expected_output
                                            or data.depends_on or data.replaces):
            raise InvalidInputError("Fälten för öppna uppdrag kräver action order_open")
        if data.action == "order_open":
            existing = state["assignments"].get(data.key)
            if existing and repeats_order(existing, data, len(state["briefs"])):
                reason = self.stale(state).get(existing["id"])
                return {"id": existing["id"], "status": existing["status"], **({"stale": reason} if reason else {})}
            inputs, name, schema = order_open(state, data, self.gateways, self.open_tasks)
        elif team == "compliance":
            if not data.source or not data.goal or data.basis:
                raise InvalidInputError("Ange bevakningskälla och ett mål för tolkningen")
            _check_content(data.goal)
            source = self.gateways.regulatory.read_document(ReadRegulatoryDocumentInput(handle=data.source)).document
            if source.kind != "bevakning" or not source.fictional:
                raise InvalidInputError("I piloten får Compliance bara utreda fiktiva bevakningskällor")
            inputs = {"source": data.source, "source_hash": source.sha256, "goal": data.goal}
            name, schema = INTERPRET, "CompanyInterpretation"
        elif team == "aktuarie" and data.basis is None:
            # Öppen fråga (B-062 G13c): aktuarien svarar ur bestånd, värderingar, antaganden och kapitalbuffert.
            if data.source or not data.goal:
                raise InvalidInputError("Ange frågan till aktuarien som goal, utan källa eller underlag")
            _check_content(data.goal)
            inputs = {"goal": data.goal}
            name, schema = QUESTION, "ActuarialAnswer"
        elif team == "aktuarie":
            if data.source:
                raise InvalidInputError("Aktuarien behöver en granskad tolkning som underlag för premieanalysen")
            item = interpretation_for(state, data.basis)
            if not supports_parameter(interpretation(item)) or not accepted_interpretation(state, item):
                raise InvalidInputError("Premieeffekt kräver en mänskligt godkänd tolkning av exakt en stödd parameter")
            inputs = {"basis": item["id"], "hash": item["result_hash"]}
            if data.goal:
                _check_content(data.goal)
                inputs["goal"] = data.goal
            name, schema = IMPACT, "PortfolioImpactResult"
        elif team == "kapital" and self.capital is not None:
            if data.source != ATLAS_SCOPE.case_id or not data.goal or data.basis:
                raise InvalidInputError(
                    "Precisera kapitalfrågan. Piloten tar emot Atlas Copco B:s rapport för tredje kvartalet 2026."
                )
            _check_content(data.goal)
            access = atlas_access(self.actor.id, "operator")
            previous = state["assignments"].get(data.key)
            request = (previous["inputs"]["request"] if previous and previous["capability"] == CAPITAL_REPORT
                       else self.capital.workspace(self.actor).current_request(access).model_dump(mode="json"))
            inputs = {"goal": data.goal, "request": request}
            name, schema = CAPITAL_REPORT, "CapitalDraftAnswer"
        else:
            raise InvalidInputError("Teamet tar inte emot direkta beställningar i den här piloten. Se teamkatalogen.")
        brief = len(state["briefs"])
        fingerprint = canonical_hash({"name": name, "brief": brief, "inputs": inputs})
        if existing := state["assignments"].get(data.key):
            if existing["fingerprint"] != fingerprint:
                raise ConflictError("Beställningsnyckeln är redan bunden till ett annat underlag")
            return {"id": existing["id"], "status": existing["status"]}
        equivalent = next((i for i in current_items(state) if i["fingerprint"] == fingerprint), None)
        if equivalent:
            raise ConflictError(f"Underlaget är redan beställt med nyckeln {equivalent['key']}")
        if len(state["assignments"]) >= MAX_ASSIGNMENTS:
            raise ConflictError("Uppdragets tak för specialistbeställningar är nått")
        if state["external"] is not None or state["reviews"]:
            raise ConflictError("En granskning eller verkställighet väntar redan")
        item = {"id": uuid4().hex, "key": data.key, "brief": brief, "capability": name,
                "team": team, "schema": schema, "fingerprint": fingerprint,
                "inputs": inputs, "ordered_by_run": self.run, "status": "queued", "run": None,
                "result": None, "result_hash": None}
        state["assignments"][data.key] = item
        if name == OPEN_TASK and inputs["replaces"]:
            # Det ersatta deluppdraget behåller resultat, källor och körning som historik men gäller inte längre.
            old = next(i for i in current_items(state) if i["id"] == inputs["replaces"])
            old.update(status="superseded", superseded_by=item["id"])
        return {"id": item["id"], "status": item["status"]}

    def review(self, state, data):
        kind = data.review_kind
        if kind is None or data.target_team or data.key or data.source or data.goal:
            raise InvalidInputError("Ange vilken granskning och vilket deluppdrag som avses")
        basis = interpretation_for(state, data.basis)
        if any(d["basis"] == basis["id"] and d["decision"] == "approved" and d["kind"] in (ACTIVATE, DEVELOP)
               for d in state["decisions"]):
            raise ConflictError("Det här regelunderlaget har redan antagits")
        proposal = interpretation(basis)
        fresh_sources(self.gateways.regulatory, basis["result"]["output"]["evidence"]["sources"])
        check_drafts(self.gateways.drafts, basis)
        effect = None
        if kind == DEVELOP:
            if not supports_development(proposal):
                raise InvalidInputError("Kodöverlämning kräver en renodlad kodändring med regelutkast och giltighet")
        else:
            if not supports_parameter(proposal):
                raise InvalidInputError("Granskningen stöder exakt en befintlig parameter; blandade ändringar kräver bedömning")
            if kind == ACTIVATE:
                effect = checked_effect(state, basis)
                if not accepted_interpretation(state, basis) or effect is None or not proposal.draft_names:
                    raise InvalidInputError("Regelbeslutet kräver regelutkast, godkänd tolkning och utredd premieeffekt")
            elif accepted_interpretation(state, basis):
                raise ConflictError("Tolkningen för detta underlag är redan godkänd")
        if any(item["status"] == "queued" for item in current_items(state)) or state["external"] is not None:
            raise ConflictError("Ett deluppdrag eller en verkställighet väntar")
        review = {"kind": kind, "basis": basis["id"], "basis_hash": basis["result_hash"],
                  "brief": len(state["briefs"]), "effect": effect["id"] if effect else None,
                  "effect_hash": effect["result_hash"] if effect else None}
        review["hash"] = canonical_hash(review)
        if state["reviews"] and state["reviews"] != [review]:
            raise ConflictError("En annan granskning väntar redan")
        state["reviews"] = [review]
        return {"review": review}
