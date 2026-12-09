"""Dispatcher: prövar och kör modellens verktygsanrop (Fas 3b-3, harness.md §3.1, §6.2 steg 5–7).

    dispatcher = Dispatcher(profile, service, run_id="run-1", scope=scope)
    outcome = dispatcher.dispatch(response.tool_calls)
    history.append(Message.from_tool_results(outcome.results))

Samma prövning görs vid varje anrop, även om modellen redan sett verktyget –
listfiltrering ensam räcker inte. Modellen kan hitta på ett namn, skicka fel
personnummer eller återanvända ett anrop som var tillåtet tidigare.

Ordningen för en grupp anrop i samma modellsvar:
  1. Hela gruppen prövas först: dubbla call-id, okänt eller dolt verktyg, okända
     fält, ändrad policy och resursmandat är säkerhetsbrott (DENIED); ett ogiltigt
     värde är ett vanligt fel som modellen kan rätta (INVALID). Båda stoppar gruppen
     innan något körs – alla anrop får ett svar med skälet.
  2. Giltiga anrop körs sekventiellt via tjänstelagret, som agenten. Policyn prövas
     igen före varje anrop.
  3. Första förslaget som väntar på godkännande stoppar resten; de får svaret
     "inte utfört – väntar på godkännande".
  4. Resultatet prövas mot resursmandatet innan det lämnas till modellen.
En grupp är ingen affärstransaktion: ett tidigare utfört anrop står kvar om ett
senare fallerar. Identiteten (Actor.agent med team) kommer från profilen, aldrig
från modellen.

Delegeringsverktyget (3c-1, B-039) körs av `agents.delegation.Delegator`, som loopen
skapar när uppdraget har delegeringsmål. Ett barn som slutar `waiting_approval`,
`needs_human` eller `reconciliation_required` ger anropet läget DELEGATION_STOPPED:
resten av gruppen körs inte och loopen avslutar föräldern med barnets status.

Gatewayverktyg (regelverk, dokument, 3c-T) körs med team och run-id från betrodd kod.
Gatewayens säkerhetsnej blir DENIED, övriga nej ERROR. En skill med parametermandat
prövas mot uppdragets godkända parameterförslag före anropet; utan mandat nekas den.

`observer` (körjournalen, 3b-6) får `tool_denied`, `tool_intent` *före* anropet till
tjänstelagret och `tool_completed`/`approval_wait` efteråt. Fallerar den före anropet
körs ingenting; fallerar den efter är utfallet okänt för journalen och loopen kräver
avstämning.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from pydantic import BaseModel

from agents.errors import HarnessError, ScopeError, SkillDeniedError, SkillInputError
from agents.gateways import GatewayError, Gateways
from agents.journal import digest, mask, text_ref
from agents.profile import EffectiveProfile, SkillDecision
from agents.scope import ExecutionScope, ParameterChangeMandate, WorklistMandate
from agents.run import RunStatus
from agents.skills import GatewaySkill, HarnessSkill, ServiceSkill, Skill
from ai import ToolCall, ToolResult
from services import Actor, OperationContext, ServiceError, ServiceLayer

GROUP_STOPPED = "Inte utfört: ett annat anrop i samma svar avvisades, så inget i gruppen kördes."
WAITING = "Inte utfört: ett tidigare anrop i samma svar väntar på handläggarens godkännande."
STOPPED = "Inte utfört: ett tidigare delegerat uppdrag i samma svar stoppade körningen."
NO_DELEGATION = "Delegering är inte tillgänglig i den här körningen"


class CallStatus(StrEnum):
    DONE = "done"
    PENDING_APPROVAL = "pending_approval"
    DENIED = "denied"  # nekat av harness före tjänstelagret – säkerhetsgräns
    INVALID = "invalid"  # ogiltigt värde i argumenten – modellen kan rätta; ingenting kört
    ERROR = "error"  # tjänstelagret avböjde (stopp, krock, saknas) – ingenting ändrat
    WITHHELD = "withheld"  # utfört, men resultatet låg utanför scopet och lämnades inte ut
    NOT_EXECUTED = "not_executed"
    DELEGATION_STOPPED = "delegation_stopped"  # barnet väntar, behöver människa eller avstämning (3c-1)


@dataclass(frozen=True)
class DelegationOutcome:
    """Utfallet av en delegering (3c-1) – det dispatchern gör ett verktygssvar av.

    `call_status`: done, error (modellen kan ta hänsyn), denied (säkerhetsgräns) eller
    stopped (barnets status stoppar föräldern, se `stop`).
    """

    task_id: str
    call_status: str
    payload: dict[str, Any]
    child_run_id: str | None = None
    child_status: str | None = None
    stop: RunStatus | None = None
    pending_approvals: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()
    error_type: str | None = None
    reused: bool = False


@dataclass(frozen=True)
class CallOutcome:
    call_id: str
    skill: str
    status: CallStatus
    result: ToolResult
    approval_id: str | None = None
    reasons: tuple[str, ...] = ()
    error_type: str | None = None  # vid INVALID/ERROR: felklassen, t.ex. "BlockedError"
    stop: RunStatus | None = None  # vid DELEGATION_STOPPED: barnets status som föräldern tar över
    delegated_approvals: tuple[str, ...] = ()  # förslag som ett delegerat uppdrag lämnade i kön


@dataclass(frozen=True)
class DispatchOutcome:
    calls: tuple[CallOutcome, ...]

    @property
    def results(self) -> tuple[ToolResult, ...]:
        """Ett svar per call-id, i modellens ordning."""
        return tuple(c.result for c in self.calls)

    @property
    def pending_approvals(self) -> tuple[str, ...]:
        own = tuple(c.approval_id for c in self.calls if c.approval_id)
        return own + tuple(a for c in self.calls for a in c.delegated_approvals)

    @property
    def stop(self) -> CallOutcome | None:
        """Första anropet vars delegerade uppdrag stoppade körningen (3c-1)."""
        return next((c for c in self.calls if c.status == CallStatus.DELEGATION_STOPPED), None)

    @property
    def waiting_approval(self) -> bool:
        return any(c.status == CallStatus.PENDING_APPROVAL for c in self.calls)

    @property
    def denied(self) -> bool:
        return any(c.status == CallStatus.DENIED for c in self.calls)

    @property
    def withheld(self) -> bool:
        return any(c.status == CallStatus.WITHHELD for c in self.calls)

    @property
    def error_types(self) -> tuple[str, ...]:
        """Felklasser för anrop som avvisades som ogiltiga eller avböjdes av tjänstelagret."""
        return tuple(c.error_type for c in self.calls if c.error_type)


@dataclass(frozen=True)
class _Checked:
    call: ToolCall
    skill: Skill
    action: BaseModel


class Dispatcher:
    def __init__(
        self,
        profile: EffectiveProfile,
        service: ServiceLayer,
        *,
        run_id: str,
        case_id: str | None = None,
        parent_run_id: str | None = None,
        scope: ExecutionScope | None = None,
        parameter_change: ParameterChangeMandate | None = None,
        worklist: WorklistMandate | None = None,
        gateways: Gateways | None = None,
        observer: Callable[..., Any] | None = None,
        delegator: Any | None = None,
    ) -> None:
        """`scope` och `parameter_change` byggs av betrodd kod och måste vara det uppdraget pekar ut.

        `delegator` (agents.delegation.Delegator) kör delegeringsverktyget; utan den nekas det.
        """
        if (scope.ref if scope else None) != profile.execution_scope_ref:
            raise HarnessError(
                "Resursmandatet stämmer inte med uppdraget "
                f"(uppdraget: {profile.execution_scope_ref!r}, scope: {scope.ref if scope else None!r})"
            )
        if (parameter_change.ref if parameter_change else None) != profile.parameter_change_ref:
            raise HarnessError(
                "Parameterförslaget stämmer inte med uppdraget "
                f"(uppdraget: {profile.parameter_change_ref!r}, "
                f"mandat: {parameter_change.ref if parameter_change else None!r})"
            )
        if (worklist.ref if worklist else None) != profile.worklist_ref:
            raise HarnessError("Arbetslistmandatet stämmer inte med uppdraget (worklist_ref)")
        if scope is not None and scope.case_id is not None and case_id is not None and scope.case_id != case_id:
            raise HarnessError("Resursmandatet gäller ett annat ärende än körningen")
        self.profile = profile
        self.service = service
        self.scope = scope
        self.parameter_change = parameter_change
        self.worklist = worklist
        self._gateways = gateways
        self._delegator = delegator
        self.actor = Actor.agent(profile.agent_id, team=profile.team)
        self.run_id = run_id
        self.case_id = case_id
        self.parent_run_id = parent_run_id
        self._observe = observer or (lambda type, **fields: None)

    def dispatch(self, calls: Sequence[ToolCall]) -> DispatchOutcome:
        checked: list[_Checked | CallOutcome] = []
        seen: set[str] = set()
        for call in calls:
            try:
                if call.id in seen:
                    raise SkillDeniedError(f"Dubbelt call-id '{call.id}'", skill=call.name)
                seen.add(call.id)
                checked.append(self._check(call))
            except SkillInputError as exc:
                checked.append(_denied(call, exc) if exc.security else _invalid(call, exc))
            except (SkillDeniedError, ScopeError) as exc:
                checked.append(_denied(call, exc))

        if any(isinstance(c, CallOutcome) for c in checked):
            for c in checked:
                if isinstance(c, CallOutcome):
                    self._observe("tool_denied", tool_call_id=c.call_id, skill=c.skill, status=c.status.value,
                                  error_type=c.error_type, reasons=[mask(r) for r in c.reasons])
            return DispatchOutcome(tuple(
                c if isinstance(c, CallOutcome)
                else _outcome(c.call, CallStatus.NOT_EXECUTED, {"status": "not_executed", "message": GROUP_STOPPED})
                for c in checked
            ))

        outcomes: list[CallOutcome] = []
        halted: str | None = None
        for c in checked:
            if halted:
                outcomes.append(_outcome(c.call, CallStatus.NOT_EXECUTED, {"status": "not_executed", "message": halted}))
                continue
            outcome = self._execute(c)
            self._observe_result(outcome)
            if outcome.status == CallStatus.PENDING_APPROVAL:
                halted = WAITING
            elif outcome.status == CallStatus.DELEGATION_STOPPED:
                halted = STOPPED
            outcomes.append(outcome)
        return DispatchOutcome(tuple(outcomes))

    # --- prövning ----------------------------------------------------------------

    def _check(self, call: ToolCall) -> _Checked:
        skill = self.profile.require(call.name)
        action = skill.parse(call.arguments)
        decision = self.profile.decision(call.name)
        self._check_policy(decision)
        if decision.worklist_mandate:
            # Handläggarens arbetslista (B-063 H5): mandatet är handläggarens, inte en person
            if self.worklist is None:
                raise ScopeError(f"'{call.name}' kräver handläggarens arbetslistmandat men körningen saknar det")
        elif decision.pii:
            if self.scope is None:
                raise ScopeError(f"'{call.name}' har personuppgifter men körningen saknar resursmandat")
            self.scope.check_input(call.name, action.data)
        if decision.parameter_mandate:
            if self.parameter_change is None:
                raise ScopeError(f"'{call.name}' kräver ett godkänt parameterförslag men körningen saknar det")
            self.parameter_change.check_input(call.name, action.data)
        return _Checked(call=call, skill=skill, action=action)

    def _check_policy(self, decision: SkillDecision) -> None:
        """Ingen ny förmåga mitt i en körning, och en indragning gäller direkt (harness.md §3.5).

        Gateway- och delegeringsverktyg har ingen nivå i tjänstelagret – deras policy står i
        körpolicyn, gatewayen och `agents.delegation`.
        """
        if decision.source != "service":
            return
        now = self.service.decision(decision.operation)
        if now.effective != decision.service_level:
            raise SkillDeniedError(
                f"Policyn för '{decision.skill}' har ändrats under körningen "
                f"({decision.service_level.value} → {now.effective.value}) – profilen måste byggas om",
                skill=decision.skill,
                reasons=("policyn ändrad under körningen",),
            )

    # --- körning ----------------------------------------------------------------

    def _execute(self, c: _Checked) -> CallOutcome:
        decision = self.profile.decision(c.call.name)
        try:
            self._check_policy(decision)
        except SkillDeniedError as exc:
            return _denied(c.call, exc)
        self._observe(
            "tool_intent", tool_call_id=c.call.id, skill=c.skill.name, operation=c.skill.target,
            kind=c.skill.kind.value, effective=decision.service_level.value, source=decision.source,
            input_hash=digest(c.action.data.model_dump(mode="json")), reason=text_ref(c.action.reason),
        )
        if isinstance(c.skill, GatewaySkill):
            return self._execute_gateway(c)
        if isinstance(c.skill, HarnessSkill):
            return self._execute_delegation(c)
        ctx = OperationContext(actor=self.actor, run_id=self.run_id, case_id=self.case_id)
        try:
            result = c.skill.execute(self.service, ctx, c.action)
        except ServiceError as exc:
            return _outcome(
                c.call, CallStatus.ERROR, {"status": "error", "message": str(exc)},
                error=True, error_type=type(exc).__name__,
            )

        payload = ServiceSkill.result_payload(result)
        if result.pending:
            return _outcome(c.call, CallStatus.PENDING_APPROVAL, payload, approval_id=result.approval_id)
        if decision.pii and not decision.worklist_mandate:
            try:
                self.scope.check_output(c.call.name, payload)
            except ScopeError as exc:
                return _outcome(
                    c.call, CallStatus.WITHHELD, {"status": "withheld", "message": str(exc)},
                    error=True, reasons=(str(exc),),
                )
        return _outcome(c.call, CallStatus.DONE, payload)

    def _execute_gateway(self, c: _Checked) -> CallOutcome:
        if self._gateways is None:
            self._gateways = Gateways()
        ctx = self._gateways.context(self.profile.team, self.run_id, agent=self.profile.agent_id,
                                     parent_run_id=self.parent_run_id)
        try:
            output = c.skill.execute(ctx, c.action)
        except GatewayError as exc:
            if exc.security:
                return _denied(c.call, exc)
            return _outcome(
                c.call, CallStatus.ERROR, {"status": "error", "message": exc.message},
                error=True, error_type=f"GatewayError:{exc.code}",
            )
        return _outcome(c.call, CallStatus.DONE, GatewaySkill.result_payload(output))

    def _execute_delegation(self, c: _Checked) -> CallOutcome:
        if self._delegator is None:
            return _denied(c.call, SkillDeniedError(NO_DELEGATION, skill=c.call.name, reasons=(NO_DELEGATION,)))
        d = (
            self._delegator.delegate_specialist(c.call.id)
            if c.skill.target == "delegate_to_specialist" else self._delegator.delegate(c.call.id, c.action.data)
        )
        if d.call_status == "done":
            return _outcome(c.call, CallStatus.DONE, d.payload)
        if d.call_status == "stopped":
            return _outcome(c.call, CallStatus.DELEGATION_STOPPED, d.payload, reasons=d.reasons,
                            stop=d.stop, delegated_approvals=d.pending_approvals)
        if d.call_status == "denied":
            return _outcome(c.call, CallStatus.DENIED, d.payload, error=True, reasons=d.reasons)
        return _outcome(c.call, CallStatus.ERROR, d.payload, error=True, reasons=d.reasons, error_type=d.error_type)

    def _observe_result(self, outcome: CallOutcome) -> None:
        if outcome.status == CallStatus.PENDING_APPROVAL:
            self._observe("approval_wait", tool_call_id=outcome.call_id, skill=outcome.skill,
                          approval_id=outcome.approval_id, business_change_executed=False)
        elif outcome.status == CallStatus.DENIED:
            self._observe("tool_denied", tool_call_id=outcome.call_id, skill=outcome.skill,
                          status=outcome.status.value, reasons=[mask(r) for r in outcome.reasons])
        else:
            self._observe("tool_completed", tool_call_id=outcome.call_id, skill=outcome.skill,
                          status=outcome.status.value, error_type=outcome.error_type,
                          output_hash=digest(outcome.result.content))


def _denied(call: ToolCall, exc: Exception) -> CallOutcome:
    reasons = tuple(getattr(exc, "reasons", ()) or (str(exc),))
    return _outcome(call, CallStatus.DENIED, {"status": "denied", "message": str(exc)}, error=True, reasons=reasons)


def _invalid(call: ToolCall, exc: SkillInputError) -> CallOutcome:
    return _outcome(
        call, CallStatus.INVALID, {"status": "invalid", "message": str(exc)},
        error=True, error_type="InvalidInput",
    )


def _outcome(
    call: ToolCall,
    status: CallStatus,
    payload: dict[str, Any],
    *,
    error: bool = False,
    approval_id: str | None = None,
    reasons: tuple[str, ...] = (),
    error_type: str | None = None,
    stop: RunStatus | None = None,
    delegated_approvals: tuple[str, ...] = (),
) -> CallOutcome:
    content = json.dumps(payload, ensure_ascii=False, default=str)
    return CallOutcome(
        call_id=call.id,
        skill=call.name,
        status=status,
        result=ToolResult(call_id=call.id, content=content, is_error=error),
        approval_id=approval_id,
        reasons=reasons,
        error_type=error_type,
        stop=stop,
        delegated_approvals=delegated_approvals,
    )
