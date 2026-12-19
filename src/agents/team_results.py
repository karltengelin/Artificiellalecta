"""Kontrollerad läsning av andra teams verifierade resultat (D3, B-066).

`TeamResults` binds till ett bolagsuppdrag, operatören och det läsande deluppdragets körning. Varje läsning
prövas på nytt av betrodd kod mot det sparade uppdraget; inget som modellen anger räknas som behörighet:

- anropet kommer från det läsande deluppdragets pågående körning, i rätt team;
- uppdraget finns för operatören i den här miljön och det här datasetet (lagringen kontrollerar ägare, miljö och dataset);
- `ref` är ett uttryckligt, direkt beroende i det läsande deluppdraget, och `part` står i beroendets `allowed_parts`
  (satt av beställaren, aldrig av modellen eller av innehåll i ett svar). Indirekta beroenden ger ingen läsrätt;
- beroendet är ett färdigt, verifierat öppet svar i aktuell beställningsversion med oförändrad kontrollsumma;
- resultatet är inte ersatt eller inaktuellt, vare sig direkt eller genom ett indirekt beroende eller en ändrad källa;
- kedjan är högst `max_depth` led, och utdraget ryms i `max_chars`. Ett för stort utdrag nekas, det kortas aldrig;
- inga personuppgifter (`personal_data.py`) i resultatet som helhet. Utdraget bär sitt ursprung och är underlag, aldrig instruktioner.

Resultatet ändrar aldrig mottagarens instruktioner, verktyg, mandat, åtkomst eller tillåtna referenser: det lämnas bara
som data i verktygssvaret. Bara delen `facts` är verifierade fakta (se `agents/results.py`).
"""

from __future__ import annotations

import json
from typing import Any

from agents.company_capabilities import current_items
from agents.company_open_tasks import (
    OPEN_INTAKE,
    allowed_parts_of,
    dependency_depth,
    stale_reasons,
)
from agents.gateways import GatewayError, ReadRegulatoryDocumentInput
from agents.personal_data import personal_data_findings
from agents.results import OPEN_TASK, reading_hash
from agents.team_result_contract import (
    KINDS,
    LIMITS,
    ReadTeamResultInput,
    TeamResultExcerpt,
    TeamResultLimits,
)
from services.errors import NotFoundError
from utils.checksums import canonical_hash


class TeamResults:
    def __init__(self, store, ident: str, actor, reader: str, claim: str, *, regulatory,
                 limits: TeamResultLimits = LIMITS) -> None:
        self.store = store
        self.ident = ident
        self.actor = actor
        self.reader = reader      # det läsande deluppdragets id
        self.claim = claim        # dess pågående körning
        self.regulatory = regulatory
        self.limits = limits

    def invoke(self, team: str, run: str, data: ReadTeamResultInput) -> TeamResultExcerpt:
        if run != self.claim:
            raise GatewayError("denied", "Läsningen kräver det läsande uppdragets pågående körning", security=True)
        try:
            row = self.store.get(self.ident, self.actor)
        except NotFoundError as exc:
            raise GatewayError("denied", "Bolagsuppdraget finns inte för operatören i den här miljön", security=True) from exc
        if row["environment"] != self.store.environment or row["dataset"] != self.store.dataset:
            raise GatewayError("denied", "Uppdraget hör till en annan miljö eller ett annat dataset", security=True)
        return self.read(row["state"], team, run, data)

    def read(self, state: dict, team: str, run: str, data: ReadTeamResultInput) -> TeamResultExcerpt:
        items = {item["id"]: item for item in current_items(state)}
        reader = items.get(self.reader)
        if (reader is None or reader["capability"] != OPEN_TASK or reader["team"] != team or team not in OPEN_INTAKE
                or reader["status"] != "running" or reader["run"] != run or state["claim"] != run):
            raise GatewayError("denied", "Bara ett pågående öppet uppdrag i det egna teamet får läsa teamresultat",
                               security=True)
        declared = {d["id"]: d for d in reader["inputs"].get("depends_on", [])}
        if len(declared) > self.limits.max_references or dependency_depth(items, reader) > self.limits.max_depth:
            raise GatewayError("denied", "Uppdragets beroenden överskrider gränserna", security=True)
        if data.ref not in declared:
            raise GatewayError("denied", "Resultatet är inget uttryckligt, direkt beroende i det här uppdraget",
                               security=True)
        if data.part not in allowed_parts_of(declared[data.ref]):
            raise GatewayError("denied", f"Delen {data.part} är inte tillåten för det här beroendet. Tillåtna delar: "
                               f"{', '.join(allowed_parts_of(declared[data.ref]))}", security=True)
        item = items.get(data.ref)
        if item is None or item["capability"] != OPEN_TASK or item["team"] not in OPEN_INTAKE:
            raise GatewayError("denied", "Bara öppna teamsvar kan läsas som teamresultat", security=True)
        result = item.get("result")
        if (item["status"] != "completed" or not result or not item["result_hash"]
                or canonical_hash(result) != item["result_hash"] or item["result_hash"] != declared[data.ref]["result_hash"]):
            raise GatewayError("stale", "Resultatet är inte färdigt eller har ändrats sedan beroendet angavs")
        if reason := stale_reasons(state, self.regulatory).get(data.ref):
            raise GatewayError("stale", f"Resultatet är inaktuellt ({reason}). Det måste prövas och verifieras på nytt")
        output = result.get("output") or {}
        answer, evidence = output.get("result") or {}, output.get("evidence") or {}
        if answer.get("status") != "answered":
            raise GatewayError("denied", "Bara ett besvarat resultat kan läsas som underlag")
        self._fresh_sources(evidence.get("sources", []))
        # Hela resultatet prövas, inte bara den begärda delen: ett resultat med personuppgifter delas inte alls.
        if found := personal_data_findings([answer, [f.get("output") for f in evidence.get("facts") or []],
                                            evidence.get("sources")]):
            raise GatewayError("denied", f"Resultatet ser ut att innehålla personuppgifter ({', '.join(found)}) "
                               "och delas inte", security=True)
        content = self._content(data, answer, evidence)
        text = json.dumps(content, ensure_ascii=False, default=str)
        if len(text) > self.limits.max_chars:
            raise GatewayError("too_large", f"Utdraget är {len(text)} tecken men gränsen är {self.limits.max_chars}. "
                               "Läs en mindre del (för facts: ange index) eller be teamet svara kortare. Inget kortas.")
        origin = {"team": item["team"], "assignment": item["id"], "run": item["run"], "result_hash": item["result_hash"],
                  "answer_status": answer["status"]}
        return TeamResultExcerpt(ref=data.ref, part=data.part, kind=KINDS[data.part], origin=origin, content=content)

    def _fresh_sources(self, sources: list[dict]) -> None:
        for saved in sources:
            try:
                live = self.regulatory.read_document(ReadRegulatoryDocumentInput(handle=saved["handle"])).document
            except GatewayError as exc:
                raise GatewayError("stale", f"Källan {saved['handle']} finns inte längre") from exc
            if live.sha256 != saved["sha256"]:
                raise GatewayError("stale", f"Källan {saved['handle']} har ändrats")

    def _content(self, data: ReadTeamResultInput, answer: dict, evidence: dict) -> Any:
        if data.part == "facts":
            facts = evidence.get("facts") or []
            if not facts:
                raise GatewayError("denied", "Resultatet har inga sparade verifierade läsningar att läsa")
            if any(reading_hash(f["output"]) != f["sha256"] for f in facts):
                raise GatewayError("stale", "En sparad läsning stämmer inte med sin kontrollsumma")
            chosen = facts if data.index is None else facts[data.index:data.index + 1]
            if not chosen:
                raise GatewayError("invalid", "Det finns ingen läsning med det indexet")
            return [{"operation": f["operation"], "title": f["title"], "output": f["output"]} for f in chosen]
        if data.index is not None:
            raise GatewayError("invalid", "index gäller bara delen facts")
        if data.part == "sources":
            return [{k: s[k] for k in ("handle", "kind", "title", "version", "sha256")} for s in evidence.get("sources", [])]
        if data.part == "analysis":
            return answer.get("summary", "")
        return list(answer.get(data.part) or [])
