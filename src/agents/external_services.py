"""Skelett för köpta verktyg och externa tjänster (02_system/externa_tjanster_monster.md).

Ett externt verktyg är en leverantör av en förmåga, aldrig en del av styrningen. Bolaget
beskriver förmågan (`ExternalCapability`), en adapter per leverantör översätter, en
simulator ersätter leverantören i tester, varje anrop journalförs med kontrollsummor och
en MCP-anslutning släpper bara igenom namngivna verktyg vars förteckning inte ändrats.

Allt som kommer från leverantören är obetrott: indata valideras strikt, svaret valideras
mot bolagets egen utdatamodell (okända fält nekas) och serverns egna beskrivningar används
aldrig. Förmågan blir ett vanligt `GatewayTool`, så mandat, validering och loggning
återanvänds. Ingenting här ansluter till ett verkligt nätverk.

Dataklasserna är ännu bara ett textfält som anslutningen tillåter eller nekar. Strukturen
för vilka klasser som får lämna bolaget är en idé för senare (idelista.md).
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, ValidationError

from agents.gateways.common import GatewayError
from agents.gateways.tools import GatewayContext, GatewayTool


def digest(value: Any) -> str:
    """SHA-256 över kanonisk JSON (sorterade nycklar), så att samma innehåll alltid ger samma summa."""
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class StrictModel(BaseModel):
    """Bas för in- och utdatamodeller: okända fält nekas."""

    model_config = ConfigDict(extra="forbid")


@dataclass(frozen=True)
class ExternalCapability:
    """Vad bolaget behöver, oberoende av leverantör."""

    name: str
    description: str  # skrivs av bolaget, aldrig hämtad från leverantören
    side_effect: str  # som OperationKind
    pii: bool
    data_class: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]


class ExternalAdapter(Protocol):
    """En tunn modul per leverantör. Tar emot validerade argument och returnerar råa data."""

    name: str
    version: str

    def call(self, capability: str, arguments: dict[str, Any]) -> dict[str, Any]: ...


class SimulatedAdapter:
    """Deterministisk simulator utan nätverk, för tester och demos."""

    def __init__(self, responses: Mapping[str, Callable[[dict[str, Any]], dict[str, Any]]],
                 *, name: str = "simulated", version: str = "1") -> None:
        self.name = name
        self.version = version
        self._responses = dict(responses)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def call(self, capability: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((capability, arguments))
        if capability not in self._responses:
            raise GatewayError("unavailable", f"Simulatorn saknar förmågan {capability}")
        return self._responses[capability](arguments)


@dataclass(frozen=True)
class ExternalCallRecord:
    """En journalpost. Innehållet lagras aldrig, bara kontrollsummor."""

    at: str
    capability: str
    adapter: str
    adapter_version: str
    team: str
    run_id: str
    request_sha256: str
    response_sha256: str | None
    outcome: str  # ok | denied | failed | invalid_response
    detail: str = ""


class ExternalCallJournal:
    """Journal över externa anrop: i minnet och, om en sökväg anges, som JSON-rader."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.records: list[ExternalCallRecord] = []
        self._lock = threading.Lock()

    def append(self, record: ExternalCallRecord) -> None:
        with self._lock:
            self.records.append(record)
            if self.path is not None:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(record.__dict__, ensure_ascii=False) + "\n")


@dataclass(frozen=True)
class ExternalService:
    """En leverantörsanslutning: adapter, tillåtna dataklasser och journal."""

    adapter: ExternalAdapter
    allowed_data_classes: frozenset[str]
    journal: ExternalCallJournal

    def invoke(self, ctx: GatewayContext, capability: ExternalCapability, data: BaseModel) -> BaseModel:
        arguments = data.model_dump(mode="json")
        request_sha = digest(arguments)

        def record(outcome: str, response_sha: str | None = None, detail: str = "") -> None:
            self.journal.append(ExternalCallRecord(
                at=datetime.now(UTC).isoformat(timespec="seconds"), capability=capability.name,
                adapter=self.adapter.name, adapter_version=self.adapter.version, team=ctx.team,
                run_id=ctx.run_id, request_sha256=request_sha, response_sha256=response_sha,
                outcome=outcome, detail=detail))

        if capability.data_class not in self.allowed_data_classes:
            record("denied", detail=f"dataklass {capability.data_class}")
            raise GatewayError("security", f"Dataklassen {capability.data_class} får inte lämna bolaget via "
                               f"{self.adapter.name}", security=True)
        try:
            raw = self.adapter.call(capability.name, arguments)
        except GatewayError as exc:
            record("failed", detail=exc.code)
            raise
        except Exception as exc:  # leverantörsfel får aldrig läcka text som kan innehålla uppgifter
            record("failed", detail=type(exc).__name__)
            raise GatewayError("unavailable", f"Anropet till {self.adapter.name} misslyckades") from exc
        try:
            result = capability.output_model.model_validate(raw)
        except ValidationError as exc:
            record("invalid_response", response_sha=digest(raw), detail="svaret följde inte kontraktet")
            raise GatewayError("invalid", f"Svaret från {self.adapter.name} följde inte kontraktet") from exc
        record("ok", response_sha=digest(raw))
        return result

    def tool(self, capability: ExternalCapability, pod: str) -> GatewayTool:
        """Gör förmågan till ett vanligt gatewayverktyg i given podd."""
        return GatewayTool(
            name=capability.name, pod=pod, description=capability.description,
            side_effect=capability.side_effect, pii=capability.pii, input_model=capability.input_model,
            call=lambda ctx, data: self.invoke(ctx, capability, data))


def manifest_digest(advertised: Iterable[Mapping[str, Any]]) -> str:
    """Kontrollsumma över leverantörens hela verktygsförteckning (namn och indataschema, inte beskrivningar)."""
    entries = sorted(({"name": t.get("name"), "inputSchema": t.get("inputSchema")} for t in advertised),
                     key=lambda entry: str(entry["name"]))
    return digest(entries)


@dataclass(frozen=True)
class McpConnection:
    """Regler för en leverantörs MCP-server. Servern monteras aldrig rå.

    `allowed` kopplar serverns verktygsnamn till bolagets förmåga. `pinned_manifest` är
    kontrollsumman på förteckningen som en människa godkänt.
    """

    server: str
    allowed: Mapping[str, ExternalCapability]
    pinned_manifest: str

    def verify(self, advertised: list[dict[str, Any]]) -> None:
        """Stoppar anslutningen om förteckningen ändrats eller saknar ett tillåtet verktyg."""
        if manifest_digest(advertised) != self.pinned_manifest:
            raise GatewayError("security", f"Verktygsförteckningen från {self.server} har ändrats och "
                               "måste godkännas av en människa", security=True)
        names = {t.get("name") for t in advertised}
        missing = sorted(set(self.allowed) - names)
        if missing:
            raise GatewayError("security", f"{self.server} saknar tillåtna verktyg: {', '.join(missing)}",
                               security=True)

    def capabilities(self, advertised: list[dict[str, Any]]) -> list[ExternalCapability]:
        """De tillåtna förmågorna, med bolagets egna beskrivningar. Övriga verktyg är osynliga."""
        self.verify(advertised)
        return [self.allowed[name] for name in sorted(self.allowed)]


__all__ = [
    "ExternalAdapter", "ExternalCallJournal", "ExternalCallRecord", "ExternalCapability", "ExternalService",
    "McpConnection", "SimulatedAdapter", "StrictModel", "digest", "manifest_digest",
]
