"""Uppdrag och resultat för en agentkörning (harness.md §6.1, §10.1).

`RunRequest` fylls av betrodd kod – handläggar-UI:t, ett flöde eller ett skript –
aldrig av modellen. Identitet, team, scope och gränser kommer härifrån; uppdragets
text kan inte överstyra dem. Ett uppdrag kan bara skärpa: neka fler skills,
smalna av sidoeffekterna och sänka gränserna.

`RunResult` är det strukturerade svaret. Texten i `summary` är ingen beslutstoken:
"utfört" bevisas av tjänstelagrets resultat och körjournalen, inte av modellens ord.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agents.ecosystem import Limits
from services.contract import OperationKind


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RunRequest(_Strict):
    schema_version: Literal[1] = 1
    task_id: str = Field(min_length=1)
    target_team: str
    agent: str | None = None  # None = teamets ledande agent (teamets ytterdörr, B-026 §3.2)
    goal: str = Field(min_length=1)
    background: str = ""
    constraints: tuple[str, ...] = ()
    expected_output: str | None = None
    # Resultatschema för slutsvaret (agents.results, 3c-T), t.ex. InterpretationProposal.
    # AI-lagret tvingar svaret till schemat och harness prövar det mot körningen.
    result_schema: str | None = None
    references: tuple[str, ...] = ()
    case_id: str | None = None
    # Resursmandat för personuppgifter: vilka personer/försäkringar körningen får röra.
    # Referensen löses av betrodd kod (3b-3); utan den visas inga PII-verktyg.
    execution_scope_ref: str | None = None
    # Godkänt parameterförslag (3c-T): beståndsinsikten får bara räkna på just den ändringen.
    # Referensen löses av betrodd kod till ett ParameterChangeMandate; utan den är verktyget dolt.
    parameter_change_ref: str | None = None
    # Handläggarens arbetslistor (B-063 H5): referensen löses av betrodd kod till ett WorklistMandate
    # för den inloggade handläggaren; utan den är listverktygen dolda.
    worklist_ref: str | None = None
    root_run_id: str | None = None
    parent_run_id: str | None = None
    continuation_of: str | None = None  # körningen detta segment fortsätter (3b-5)
    depth: int = Field(default=0, ge=0)
    budget_reservation_usd: float | None = Field(default=None, gt=0)
    # Team som körningen får delegera till (3c-1, B-039 val C). Tomt = verktyget dolt.
    # Kan bara vara en delmängd av agentens delegates_to i körpolicyn.
    delegation_targets: tuple[str, ...] = ()
    # Betrodd beställning till en registrerad specialist i det egna teamet.
    specialist_target: str | None = None
    # Skärpningar – kan aldrig öppna något
    deny_skills: tuple[str, ...] = ()
    # Bara dessa verktyg visas, om de annars är tillåtna. None = ingen avsmalning. Håller också
    # nere antalet strikta scheman per anrop (Anthropic avvisar för stor grammatik, 2026-11-02).
    only_skills: tuple[str, ...] | None = None
    allowed_effects: frozenset[OperationKind] | None = None  # None = ingen extra avsmalning
    limits: Limits = Limits()


class DelegationInput(_Strict):
    """Det modellen fyller i när den delegerar (3c-1, harness.md §10.1, B-039).

    Identitet, task-id, rot, förälder, djup, gränser och mandat sätts av harness – aldrig här.
    Referenser är pekare, inte rättigheter: barnet läser dem bara om dess egna verktyg tillåter det.
    """

    target_team: str = Field(description="Teamet som ska utföra uppdraget, t.ex. aktuarie")
    goal: str = Field(min_length=1, max_length=1000, description="Vad mottagaren ska åstadkomma")
    background: str = Field(
        max_length=2000, description="Det mottagaren behöver veta, sammanfattat – inte hela historiken"
    )
    constraints: list[str] = Field(max_length=8, description="Avgränsningar, en per rad (högst 300 tecken var)")
    expected_output: str | None = Field(max_length=500, description="Svarsform i ord, eller null")
    result_schema: str | None = Field(
        description="Namn på ett känt resultatschema, eller null för ett svar i fri text"
    )
    references: list[str] = Field(
        max_length=10, description="Handtag och id:n, t.ex. K-SIM-ITP-2027 eller PR-ITP1-016 – inga personuppgifter"
    )


class RunStatus(StrEnum):
    COMPLETED = "completed"
    WAITING_APPROVAL = "waiting_approval"  # affärsändringen är inte gjord – människan avgör
    NEEDS_COMPLIANCE = "needs_compliance"
    NEEDS_HUMAN = "needs_human"
    BLOCKED = "blocked"
    FAILED = "failed"
    LIMIT_REACHED = "limit_reached"
    RECONCILIATION_REQUIRED = "reconciliation_required"  # utfall okänt – stäm av, kör inte om


class RunResult(_Strict):
    schema_version: Literal[1] = 1
    task_id: str
    run_id: str
    status: RunStatus
    summary: str = ""
    evidence_refs: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()
    uncertainties: tuple[str, ...] = ()
    proposals: tuple[str, ...] = ()
    pending_approvals: tuple[str, ...] = ()  # approval-id i tjänstelagrets kö
    cost_usd: float = Field(default=0.0, ge=0)
    # Strukturerat stegresultat när uppdraget begär ett schema (agents.results, 3c-T):
    # modellens del validerad mot schemat och harness bevis (lästa källor, utkast, beräkning)
    output: dict | None = None
