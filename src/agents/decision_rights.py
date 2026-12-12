"""Beslutsrätt per roll (B-065 K11, AP2): vad agenten gör själv, föreslår och vad bara en människa gör.

Förteckningen räknas fram – den skrivs aldrig för hand:

- **Nivån** per operation kommer från tjänstelagret (`ServiceLayer.decision()`): åtkomstregistret
  (`src/services/access_register.yaml`) med golven i B-028. Samma logik som åtkomstkontrollen.
- **Vad ett team ser** kommer från körpolicyn (`src/agents/ecosystem.yaml`) genom `compile_profile`,
  med ett uppdrag som har teamets fulla mandat: resursmandat, arbetslistmandat, parametermandat,
  delegeringsmål och teamets databasroll. Det som är stängt även då står med sina skäl.
- **Människans roll** och vilka förslag den får godkänna kommer från webbens roller (`src/web/roles.yaml`).
- **Databasrollen** kommer från `utils.agent_roles`.

`render_markdown()` ger `02_system/beslutsratt_per_roll.md` (deterministisk, inget datum).
`tests/test_decision_rights.py` fallerar om filen inte stämmer med registret och körpolicyn.
Webben visar samma uppgifter på `/central/beslutsratt`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from agents.ecosystem import REPO_ROOT, Ecosystem, Limits
from agents.profile import EffectiveProfile, Outcome, SkillDecision, compile_profile
from agents.run import RunRequest
from agents.skills import SkillRegistry
from services import AgentAccess, MemoryEventLog, ServiceLayer
from services.access import DEFAULT_REGISTER_PATH
from services.db import AGENT_ROLES
from utils.agent_roles import ROLE_GRANTS

DEFAULT_PATH = REPO_ROOT / "02_system" / "beslutsratt_per_roll.md"
ROLES_PATH = REPO_ROOT / "src" / "web" / "roles.yaml"

#: Agentteamet som hör till människans roll i webben (projekt 12, B-062 G4). Roller utan team står ändå med.
TEAM_OF_ROLE = {
    "operator": "operator_central",
    "handlaggare": "forsakring",
    "aktuarie": "aktuarie",
    "kapitalforvaltare": "kapital",
    "compliance": "compliance",
}

_REGISTER_LINE = re.compile(r"^\s+([a-z][a-z0-9_]*):\s*(AGENT|APPROVAL|HUMAN_ONLY)\s*(?:#\s*(.*))?$")
_MANDATE = "beslutsrätt"  # referens i det beräknade uppdraget; löses aldrig till ett verkligt mandat


@dataclass(frozen=True)
class OperationRight:
    operation: str
    kind: str
    pii: bool
    effective: str
    why: str  # golvets skäl, annars registrets kommentar


@dataclass(frozen=True)
class ToolRight:
    skill: str
    operation: str
    kind: str
    source: str  # service, gateway eller harness
    condition: str  # mandatet som krävs vid körning
    approvers: tuple[str, ...] = ()  # människans roller som får godkänna förslaget
    reasons: tuple[str, ...] = ()  # varför stängt


@dataclass(frozen=True)
class AgentRights:
    agent_id: str
    name: str
    specialist: bool
    limits: Limits
    executes: tuple[ToolRight, ...]
    proposes: tuple[ToolRight, ...]
    closed: tuple[ToolRight, ...]


@dataclass(frozen=True)
class DatabaseRole:
    role: str
    select: tuple[str, ...]
    insert: tuple[str, ...]
    columns: tuple[str, ...]


@dataclass(frozen=True)
class TeamRights:
    team: str
    mandate: str
    human_role: str | None  # rollens id i roles.yaml
    human_label: str | None
    agents: tuple[AgentRights, ...]
    database_role: DatabaseRole | None


@dataclass(frozen=True)
class HumanRole:
    role: str
    label: str
    team: str | None
    approves: tuple[str, ...] | None  # None = alla förslag
    note: str | None


@dataclass(frozen=True)
class DecisionRights:
    package: str
    adoption: str
    human_only: tuple[OperationRight, ...]
    approval: tuple[OperationRight, ...]
    agent: tuple[OperationRight, ...]
    teams: tuple[TeamRights, ...]
    roles: tuple[HumanRole, ...]


def register_comments(path: Path = DEFAULT_REGISTER_PATH) -> dict[str, str]:
    """Kommentaren på registrets rad per operation – registrets egen motivering."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if match := _REGISTER_LINE.match(line):
            out[match.group(1)] = (match.group(3) or "").strip()
    return out


def load_roles(path: Path = ROLES_PATH) -> dict:
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("roles") or {}


def build(
    service: ServiceLayer | None = None,
    ecosystem: Ecosystem | None = None,
    roles: dict | None = None,
    register_path: Path = DEFAULT_REGISTER_PATH,
) -> DecisionRights:
    service = service or ServiceLayer(events=MemoryEventLog())
    ecosystem = ecosystem or Ecosystem.load()
    roles = load_roles() if roles is None else roles
    comments = register_comments(register_path)
    skills = SkillRegistry.build(ecosystem, service.registry)

    levels: dict[str, list[OperationRight]] = {level: [] for level in AgentAccess}
    for op in service.registry:
        decision = service.decision(op.name)
        why = "; ".join(decision.reasons) or comments.get(op.name, "")
        levels[decision.effective].append(
            OperationRight(op.name, op.kind.value, op.pii, decision.effective.value, why)
        )

    approvers = _approvers(roles)
    role_of_team = {team: role for role, team in TEAM_OF_ROLE.items()}
    teams = []
    for team_id in sorted(ecosystem.teams):
        team = ecosystem.teams[team_id]
        role_id = role_of_team.get(team_id)
        agents = [_agent_rights(service, ecosystem, skills, team_id, team.lead, None, approvers)]
        agents += [_agent_rights(service, ecosystem, skills, team_id, spec, team.lead, approvers)
                   for spec in team.specialists]
        grants = ROLE_GRANTS.get(team_id)
        teams.append(TeamRights(
            team=team_id,
            mandate=" ".join(team.mandate.split()),
            human_role=role_id,
            human_label=(roles.get(role_id) or {}).get("label") if role_id else None,
            agents=tuple(agents),
            database_role=DatabaseRole(
                role=grants.role, select=tuple(sorted(grants.select)), insert=tuple(sorted(grants.insert)),
                columns=tuple(f"{t} ({', '.join(cols)})" for t, cols in grants.columns),
            ) if grants else None,
        ))

    human_roles = []
    for role_id, spec in roles.items():
        decisions = spec.get("decisions")
        human_roles.append(HumanRole(
            role=role_id,
            label=spec.get("label", role_id),
            team=TEAM_OF_ROLE.get(role_id) if TEAM_OF_ROLE.get(role_id) in ecosystem.teams else None,
            approves=None if decisions == "all" else tuple(decisions or ()),
            note=spec.get("pending"),
        ))

    rules = service.rules
    if rules.adoption_decision:
        adoption = f"infört ({rules.adoption_decision}" + (
            f", gäller från {rules.valid_from.isoformat()})" if rules.valid_from else ")")
    else:
        adoption = "inte infört"
    return DecisionRights(
        package=rules.package or "okänt paket",
        adoption=adoption,
        human_only=tuple(levels[AgentAccess.HUMAN_ONLY]),
        approval=tuple(levels[AgentAccess.APPROVAL]),
        agent=tuple(levels[AgentAccess.AGENT]),
        teams=tuple(teams),
        roles=tuple(human_roles),
    )


def _approvers(roles: dict) -> dict[str, tuple[str, ...]]:
    """Operation → människans roller som får godkänna ett agentförslag (roles.yaml `decisions`)."""
    everything = [spec.get("label", r) for r, spec in roles.items() if spec.get("decisions") == "all"]
    out: dict[str, list[str]] = {}
    for role_id, spec in roles.items():
        decisions = spec.get("decisions")
        if isinstance(decisions, list):
            for op in decisions:
                out.setdefault(op, []).append(spec.get("label", role_id))
    return {op: tuple(everything + labels) for op, labels in out.items()} | {"*": tuple(everything)}


def _full_mandate(ecosystem: Ecosystem, team_id: str, agent_id: str, lead: str | None) -> RunRequest:
    """Ett beräknat uppdrag med teamets fulla mandat – det mesta en körning kan få."""
    agent = ecosystem.agent(agent_id)
    team = ecosystem.teams[team_id]
    common = dict(
        task_id="beslutsratt", target_team=team_id, goal="Beslutsrätt per roll",
        execution_scope_ref=_MANDATE, worklist_ref=_MANDATE, parameter_change_ref=_MANDATE,
        delegation_targets=tuple(t for t in agent.delegates_to if t in ecosystem.teams),
        only_skills=tuple(sorted({name for pod in ecosystem.pods.values() for name in pod.skills})),
    )
    if lead is None:
        return RunRequest(**common, specialist_target=team.specialists[0] if team.specialists else None)
    return RunRequest(**common, agent=agent_id, depth=1, parent_run_id="beslutsratt", root_run_id="beslutsratt")


def _agent_rights(base: ServiceLayer, ecosystem, skills, team_id, agent_id, lead, approvers) -> AgentRights:
    # Samma register och regelstatus som `base`; teamets roll bara för profilen, så att verktyg med
    # personuppgifter räknas som i en körning med teamets begränsade anslutning (harness.md §5.1)
    service = ServiceLayer(registry=base.registry, register=base.register, rules=base.rules,
                           events=MemoryEventLog())
    service.agent_role = AGENT_ROLES.get(team_id, (None, None))[0]
    profile = compile_profile(ecosystem, skills, service, request=_full_mandate(ecosystem, team_id, agent_id, lead),
                              specialist_from=lead)
    executes, proposes, closed = [], [], []
    for d in sorted(profile.decisions, key=lambda d: d.skill):
        if d.pod not in ecosystem.teams[team_id].pods:
            continue  # poddar som teamet inte har monterat hör inte till teamets beslutsrätt
        right = _tool(d, profile, approvers)
        {Outcome.EXECUTE: executes, Outcome.PROPOSE: proposes, Outcome.HIDDEN: closed}[d.outcome].append(right)
    return AgentRights(
        agent_id=agent_id, name=ecosystem.agent(agent_id).name, specialist=lead is not None,
        limits=profile.limits, executes=tuple(executes), proposes=tuple(proposes), closed=tuple(closed),
    )


def _tool(d: SkillDecision, profile: EffectiveProfile, approvers) -> ToolRight:
    conditions = []
    if d.worklist_mandate:
        conditions.append("handläggarens arbetslistmandat")
    elif d.pii:
        conditions.append("resursmandat: en person, 24 månader")
    if d.parameter_mandate:
        conditions.append("godkänt parameterförslag")
    if d.source == "gateway":
        conditions.append("gatewayverktyg utan nivå i tjänstelagret")
    if d.source == "harness":
        conditions.append("delegering inom rotbudgeten")
    reasons = tuple(r for r in d.reasons if not r.startswith("inte bland uppdragets verktyg"))
    return ToolRight(
        skill=d.skill, operation=d.operation, kind=d.kind.value, source=d.source,
        condition="; ".join(conditions) or "–",
        approvers=approvers.get(d.operation, approvers["*"]) if d.outcome == Outcome.PROPOSE else (),
        reasons=reasons,
    )


# --- Markdown ---------------------------------------------------------------------------------------

_HEADER = """\
# Beslutsrätt per roll

> **Genererad – ändra inte för hand.** Skapas med `python scripts/documentation/list_decision_rights.py`
> ur åtkomstregistret (`src/services/access_register.yaml`) med golven i B-028, körpolicyn
> (`src/agents/ecosystem.yaml`), teamens databasroller (`src/utils/agent_roles.py`) och webbens roller
> (`src/web/roles.yaml`). Kontrolleras av `tests/test_decision_rights.py`. Visas också i webben på
> `/central/beslutsratt`. Var skydden sitter och vilket prov som visar att de håller:
> [guardrailkartan](guardrailkarta.md) (B-065 K2 och K11).

Tre nivåer gäller varje operation i tjänstelagret (B-028):

- **Agenten gör själv** (`AGENT`) – inom teamets verktyg och mandat.
- **Agenten föreslår, en människa godkänner** (`APPROVAL`) – förslaget ligger i godkännandekön och
  verkställs först när en människa godkänner det. En agent kan aldrig godkänna.
- **Bara en människa** (`HUMAN_ONLY`) – agenten ser inte verktyget, och tjänstelagret nekar anropet.

Effektiv nivå är den strängaste av registrets nivå och golven: saknas i registret → `HUMAN_ONLY`;
`external` → minst `APPROVAL`; `write`/`external` vars produktregel inte är godkänd och giltig →
`HUMAN_ONLY`. En människa får alltid utföra allt (B-017); webbens roller avgränsar vilka arbetsytor
och vilka förslag varje roll når.
"""


def _cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|") or "–"


def _limits(limits: Limits) -> str:
    cost = f"{limits.max_cost_usd:.2f}".replace(".", ",")
    return (f"{limits.max_steps} modellsteg, {limits.max_tool_calls} verktygsanrop, "
            f"{cost} USD och {limits.max_wall_seconds} s per körning")


def _tool_name(t: ToolRight) -> str:
    return f"`{t.skill}`" + (f" → `{t.operation}`" if t.operation != t.skill else "")


def render_markdown(rights: DecisionRights) -> str:
    lines = [_HEADER, f"**Regelpaket:** {rights.package} – {rights.adoption}.", ""]

    lines += ["## Översikt per roll", "",
              "| Människans roll | Agentteam | Agenten gör själv | Agenten föreslår | Människan godkänner förslag |",
              "|---|---|---|---|---|"]
    by_team = {t.team: t for t in rights.teams}
    for role in rights.roles:
        team = by_team.get(role.team) if role.team else None
        lead = team.agents[0] if team else None
        approves = "alla" if role.approves is None else (
            ", ".join(f"`{op}`" for op in role.approves) or "inga – kräver operatören")
        lines.append("| " + " | ".join([
            _cell(role.label) + ("¹" if role.note else ""),
            f"`{team.team}` ({_cell(lead.name)})" if team else "–",
            str(len(lead.executes)) if lead else "–",
            str(len(lead.proposes)) if lead else "–",
            approves,
        ]) + " |")
    unmatched = [t for t in rights.teams if t.human_role is None]
    for team in unmatched:
        lead = team.agents[0]
        lines.append(f"| – | `{team.team}` ({_cell(lead.name)}) | {len(lead.executes)} | {len(lead.proposes)} | – |")
    lines.append("")
    notes = [f"¹ {_cell(role.label)}: {_cell(role.note)}" for role in rights.roles if role.note]
    lines += [*notes, ""] if notes else []

    lines += ["## Bara en människa", "",
              f"{len(rights.human_only)} operationer är `HUMAN_ONLY` för alla agenter. De visas aldrig som "
              "verktyg, och tjänstelagret nekar anropet och loggar försöket. Skälet är golvet när golvet "
              "skärper, annars registrets kommentar.", ""]
    for title, kinds in (("Beslut och ändringar", {"write", "external"}), ("Läsningar", {"read", "compute"})):
        rows = [r for r in rights.human_only if r.kind in kinds]
        lines += [f"### {title} ({len(rows)})", "", "| Operation | Typ | PII | Varför bara människa |",
                  "|---|---|---|---|"]
        lines += [f"| `{r.operation}` | `{r.kind}` | {'Ja' if r.pii else 'Nej'} | {_cell(r.why)} |" for r in rows]
        lines.append("")

    lines += ["## Agenten föreslår, en människa godkänner", "",
              "| Operation | Typ | PII | Registrets kommentar |", "|---|---|---|---|"]
    lines += [f"| `{r.operation}` | `{r.kind}` | {'Ja' if r.pii else 'Nej'} | {_cell(r.why)} |"
              for r in rights.approval]
    lines.append("")

    lines += ["## Per team", "",
              "Varje team visas med det mesta en körning kan få: resursmandat, arbetslistmandat, "
              "parametermandat, delegeringsmål och teamets databasroll. En vanlig körning får mindre. "
              "Taken kan bara sänkas av uppdraget.", ""]
    for team in rights.teams:
        lines += [f"### `{team.team}`" + (f" – {team.human_label}" if team.human_label else ""), "",
                  f"**Mandat:** {_cell(team.mandate)}", ""]
        if team.database_role:
            db = team.database_role
            insert = ", ".join(f"`{t}`" for t in db.insert)
            columns = f" Kolumner: {', '.join(db.columns)}." if db.columns else ""
            lines.append(f"**Databasroll:** `{db.role}` – SELECT på {len(db.select)} tabeller, INSERT bara på "
                         f"{insert}, ingen UPDATE eller DELETE.{columns}")
        else:
            lines.append("**Databasroll:** ingen egen roll i `utils.agent_roles` – teamet får inga verktyg "
                         "med personuppgifter.")
        lines.append("")
        for agent in team.agents:
            lines += [f"#### {_cell(agent.name)} (`{agent.agent_id}`)" + (" – specialist" if agent.specialist else ""),
                      "", f"Tak: {_limits(agent.limits)}.", ""]
            lines += ["| Agenten gör själv | Typ | Villkor |", "|---|---|---|"]
            lines += [f"| {_tool_name(t)} | `{t.kind}` | {_cell(t.condition)} |" for t in agent.executes]
            if not agent.executes:
                lines.append("| – | | |")
            lines += ["", "| Agenten föreslår | Typ | Godkänns av |", "|---|---|---|"]
            lines += [f"| {_tool_name(t)} | `{t.kind}` | {_cell(', '.join(t.approvers))} |" for t in agent.proposes]
            if not agent.proposes:
                lines.append("| – | | |")
            lines += ["", "| Stängt för agenten | Skäl |", "|---|---|"]
            lines += [f"| {_tool_name(t)} | {_cell('; '.join(t.reasons))} |" for t in agent.closed]
            if not agent.closed:
                lines.append("| – | |")
            lines.append("")

    lines += ["## Operationer som agenter får utföra", "",
              f"{len(rights.agent)} operationer har nivån `AGENT`. Ett team når bara dem som finns i dess "
              "poddar (se ovan).", "", "| Operation | Typ | PII |", "|---|---|---|"]
    lines += [f"| `{r.operation}` | `{r.kind}` | {'Ja' if r.pii else 'Nej'} |" for r in rights.agent]
    return "\n".join(lines) + "\n"

