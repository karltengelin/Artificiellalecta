"""Handläggarens samtal och sidochattar på samma harness som övriga team (projekt 12 steg 5, B-063).

Samtalet är handläggarens startsida. Agenten läser regler, parametrar, premieberäkning och
handläggarens arbetslistor (H1, H5). Nämner handläggaren en person, försäkring eller ett ärende bygger
betrodd kod ett lässcope för just det – en person och 24 månader – och modellen väljer aldrig själv vem
den läser (H2). På handläggarens begäran startar agenten ärendeuppdrag som körs av ärendets egen
handläggning under ärendepolicyns tak (H8). Samtalen sparas i den gemensamma samtalsmodellen (H7).
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, date, datetime
from uuid import uuid4

from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from agents.actuarial_dialogue import ActuarialDialogue
from agents.ecosystem import Ecosystem, Limits
from agents.errors import HarnessError
from agents.gateways import Gateways
from agents.loop import run_agent
from agents.profile import compile_profile
from agents.run import RunRequest, RunStatus
from agents.scope import MAX_SCOPE_MONTHS, WorklistMandate, _months_before, case_and_scope, scope_for_person
from agents.skills import SkillRegistry
from models import CaseWork, InsuredPerson, Policy, TeamConversation, TeamTurn
from services import Actor, OperationKind, default_registry
from services.errors import AccessDeniedError, ConflictError, InvalidInputError, NotFoundError, ServiceError

log = logging.getLogger(__name__)
TEAM = "forsakring"
STATUSES = {"queued": "Köat", "running": "Handläggaragenten arbetar", "completed": "Svar finns",
            "needs_human": "Behöver uppföljning", "failed": "Körningen misslyckades", "interrupted": "Avbrutet"}
#: Det handläggaren kan nämna i samtalet (B-063 H2): personnummer med tolv siffror (bindestreck tillåtet),
#: försäkringsnummer och ärendenummer
SUBJECT = re.compile(r"(?<![\w-])((?:19|20)\d{6}-?\d{4}|AL-\d{6}|CASE-\d{6})(?![\w-])")
#: Högst så många ärendeuppdrag startar agenten i ett svar (H8); fler kräver en ny fråga.
MAX_CASE_WORKS = 5
#: Läsningar och beräkningar i samtalet. Inga registreringar, fribrev eller rättelser (B-063 §4).
READS = ("get_insured_overview", "get_premium_history", "get_salary_reports", "get_case",
         "calculate_premium_preview", "get_product_parameters", "list_regulatory_documents",
         "read_regulatory_document", "list_cases", "list_insured_persons", "list_invoices", "get_receivables")


def _normal(subject: str) -> str:
    """Personnummer lagras med tolv siffror utan bindestreck, som i tjänstelagret."""
    return subject.replace("-", "") if subject[0].isdigit() else subject


class StartedCaseWork(BaseModel):
    case_number: str
    work_id: str
    status: str
    note: str


class CaseWorkStarter:
    """Gatewayen bakom `start_case_work`: betrodd kod lägger uppdraget i ärendets egen kö (H8).

    Uppdraget beställs av systemaktören `handler_dialogue:<handläggare>` med samtalsturen i
    beställningsnyckeln, så att samma fråga aldrig startar samma ärende två gånger. Ärendets
    handläggning körs efter svaret, med ärendets eget mandat och policyns granskningskrav.
    """

    def __init__(self, workspace, user: str, turn_id: str):
        self.workspace, self.user, self.turn_id = workspace, user, turn_id
        self.started: list[str] = []

    def invoke(self, team, run_id, data) -> StartedCaseWork:
        if team != TEAM:
            raise ValueError("Ärendeuppdrag startas bara av försäkringsteamet")
        if len(self.started) >= MAX_CASE_WORKS:
            raise ValueError(f"Högst {MAX_CASE_WORKS} ärendeuppdrag per svar; be handläggaren om en ny fråga")
        try:
            work_id = self.workspace._submit(
                data.case_number, data.instruction, actor=Actor.system(f"handler_dialogue:{self.user}"),
                key=f"{self.turn_id}:{data.case_number}", mode="handle")
        except HarnessError as exc:
            raise ValueError(str(exc)) from None
        if work_id not in self.started:
            self.started.append(work_id)
        return StartedCaseWork(case_number=data.case_number, work_id=work_id, status="queued",
                               note="Uppdraget är köat och körs efter svaret av ärendets handläggning.")


class HandlerDialogue:
    def __init__(self, trusted, agent, case_workspace=None, *, journal_dir=None, environment_id=None,
                 dataset_ref=None):
        self.trusted, self.agent, self.case_workspace = trusted, agent, case_workspace
        self.session_factory, self.journal_dir = trusted._session_factory, journal_dir
        self.environment_id, self.dataset_ref = environment_id, dataset_ref

    @staticmethod
    def _human(actor):
        if actor.type != "human":
            raise AccessDeniedError("Samtalet kräver verifierad handläggare")

    def _conversation(self, session, ident, actor):
        self._human(actor)
        row = session.get(TeamConversation, ident)
        if row is None or row.team != TEAM or row.created_by != actor.id:
            raise NotFoundError("Samtalet saknas")
        return row

    def listing(self, actor):
        self._human(actor)
        with self.session_factory() as session:
            return [{"id": r.id, "title": r.title, "created_at": r.created_at} for r in session.scalars(
                select(TeamConversation).where(TeamConversation.team == TEAM, TeamConversation.created_by == actor.id)
                .order_by(TeamConversation.created_at.desc()).limit(100))]

    def view(self, ident, actor):
        with self.session_factory() as session:
            row = self._conversation(session, ident, actor)
            turns = session.scalars(select(TeamTurn).where(TeamTurn.conversation_id == ident)
                                    .order_by(TeamTurn.created_at, TeamTurn.id)).all()
            works = {w.id: w for w in session.scalars(select(CaseWork).where(CaseWork.id.in_(
                [i for t in turns for i in t.result.get("case_works", ())])))} if turns else {}
            return {"id": row.id, "title": row.title, "statuses": STATUSES,
                    "turns": [{**{k: getattr(t, k) for k in ("id", "instruction", "status", "result", "run_id",
                                                              "created_at")},
                               "subject": t.result.get("subject"),
                               "context": [{"id": c["id"], "label": c["label"]} for c in t.result.get("context", ())],
                               "works": [{"id": w.id, "case_number": w.case_number, "status": w.status,
                                          "automatic": bool(w.result.get("automatic")),
                                          "sample_review": bool(w.result.get("sample_review"))}
                                         for w in (works.get(i) for i in t.result.get("case_works", ())) if w]}
                              for t in turns],
                    "active": any(t.status in {"queued", "running"} for t in turns)}

    def submit(self, ident, message, *, actor, key, context=None, subject=None, allow_work=True):
        """Beställ ett svar. `subject` väljs av handläggaren eller vyn, aldrig av modellen (H2)."""
        from agents.gateways.drafts import _CONTROL, _EXECUTABLE

        self._human(actor)
        context = ActuarialDialogue._context(context)
        message = message.strip()
        if not 1 <= len(message) <= 6000 or len(key) != 32 or len(ident) != 32:
            raise InvalidInputError("Meddelandet ska vara 1–6 000 tecken och ha ett giltigt beställnings-id")
        try:
            int(key, 16)
            int(ident, 16)
        except ValueError as exc:
            raise InvalidInputError("Ogiltig samtalsreferens") from exc
        if subject is not None and not SUBJECT.fullmatch(subject):
            raise InvalidInputError("Ogiltigt personnummer, försäkrings- eller ärendenummer")
        subject = _normal(subject) if subject else None
        # Personnummer är tillåtna i samtalet (B-063 H2); styrtecken och inbäddat innehåll är det inte.
        if _CONTROL.search(message) or _EXECUTABLE.search(message):
            raise InvalidInputError("Meddelandet innehåller otillåtna tecken eller inbäddat innehåll")
        extra = {**({"context": context} if context else {}), **({"subject": subject} if subject else {}),
                 **({} if allow_work else {"read_only": True})}
        try:
            with self.session_factory() as session:
                conv = session.scalar(select(TeamConversation).where(TeamConversation.id == ident).with_for_update())
                if conv is None:
                    conv = TeamConversation(id=ident, team=TEAM, title=message[:100], created_by=actor.id)
                    session.add(conv)
                    session.flush()
                if conv.team != TEAM or conv.created_by != actor.id:
                    raise AccessDeniedError("Samtalet tillhör en annan handläggare")
                existing = session.scalar(select(TeamTurn).where(TeamTurn.conversation_id == ident,
                                                                 TeamTurn.submission_key == key))
                if existing:
                    if (existing.instruction != message or existing.submitted_by != actor.id
                            or {k: existing.result.get(k) for k in extra} != extra):
                        raise ConflictError("Beställnings-id används för ett annat meddelande")
                    return existing.id
                active = session.scalar(select(TeamTurn.id).where(
                    TeamTurn.conversation_id == ident, TeamTurn.status.in_(("queued", "running"))))
                if active:
                    raise ConflictError("Handläggaragenten arbetar fortfarande med föregående meddelande")
                turn = TeamTurn(id=uuid4().hex, conversation_id=ident, submission_key=key, instruction=message,
                                submitted_by=actor.id, status="queued", run_id="run-" + uuid4().hex[:20],
                                created_at=datetime.now(UTC),
                                result={"limits": Ecosystem.load().agent_limits("case_handler").model_dump(), **extra})
                session.add(turn)
                return turn.id
        except IntegrityError as exc:
            raise ConflictError("En samtidig beställning registrerades; läs samtalet igen") from exc

    # --- körningen ----------------------------------------------------------------------------------

    def _subject(self, turn, previous) -> tuple[str | None, str | None]:
        """Personen, försäkringen eller ärendet frågan gäller, och en notis när det inte går att avgöra.

        Handläggarens val i vyn går först, sedan det som står i meddelandet, sedan samtalets senaste val.
        """
        if turn.result.get("subject"):
            return turn.result["subject"], None
        found = sorted({_normal(s) for s in SUBJECT.findall(turn.instruction)})
        if len(found) > 1:
            return None, ("Frågan nämner flera personer, försäkringar eller ärenden (" + ", ".join(found) + "). "
                          "Svara utan uppgifter om enskilda och be handläggaren fråga om en i taget.")
        if found:
            return found[0], None
        for item in previous:
            if item.result.get("subject_used"):
                return item.result["subject_used"], None
        return None, None

    def _scope(self, subject, user):
        """Lässcopet för det handläggaren valt: en person och 24 månader (B-063 H2)."""
        if subject.startswith("CASE-"):
            try:
                case, scope = case_and_scope(self.trusted, subject, assigned_by=user)
                return scope, case.case_number
            except HarnessError:  # stängt ärende eller ärende utan försäkrad: personen utan ärende
                from services import OperationContext

                case = self.trusted.execute("get_case", OperationContext(actor=Actor.system("harness_scope"),
                    reason=f"Lässcope i handläggarens samtal, valt av {user}", case_id=subject),
                    {"case_number": subject}).output
                if case.personal_id_number is None:
                    raise
                subject = case.personal_id_number
        if subject.startswith("AL-"):
            with self.session_factory() as session:
                subject = session.scalar(select(InsuredPerson.personal_id_number).join(
                    Policy, Policy.insured_person_id == InsuredPerson.id).where(Policy.policy_number == subject))
            if subject is None:
                raise NotFoundError("Försäkringen finns inte")
        today = date.today().replace(day=1)
        return scope_for_person(self.trusted, ref=f"scope-samtal-{uuid4().hex[:12]}", personal_id_number=subject,
                                from_month=_months_before(today, MAX_SCOPE_MONTHS - 1), to_month=today,
                                assigned_by=user), None

    def process(self, turn_id):
        with self.session_factory() as session:
            claimed = session.execute(update(TeamTurn).where(TeamTurn.id == turn_id, TeamTurn.status == "queued")
                                      .values(status="running", revision=TeamTurn.revision + 1))
            if claimed.rowcount != 1:
                return False
            turn = session.get(TeamTurn, turn_id)
            ident, message, run_id, user = turn.conversation_id, turn.instruction, turn.run_id, turn.submitted_by
            limits = Limits(**turn.result["limits"])
            context, read_only = turn.result.get("context", []), bool(turn.result.get("read_only"))
            chosen = {k: turn.result[k] for k in ("subject", "read_only") if k in turn.result}
            previous = session.scalars(select(TeamTurn).where(TeamTurn.conversation_id == ident,
                TeamTurn.id != turn_id).order_by(TeamTurn.created_at.desc()).limit(8)).all()
            subject, notice = self._subject(turn, previous)
            background = "\n\n".join("Handläggare: " + t.instruction + "\nTidigare svar (kontrollera källan igen): "
                                     + str(t.result.get("summary", "")) for t in reversed(previous))[-18000:]
        if context:  # det handläggaren ser i vyn, först i bakgrunden (G12)
            view = "\n\n".join(f"[{c['label']}]\n{c['text']}" for c in context)
            background = ("Vyns kontext – det handläggaren ser på sidan när frågan ställs. Läs uppgifterna med dina "
                          "verktyg innan du använder dem:\n" + view + ("\n\n" + background if background else ""))
        starter = None
        extra: dict = {}
        try:
            scope = case_id = None
            if subject:
                scope, case_id = self._scope(subject, user)
                extra["subject_used"] = subject
            worklist = WorklistMandate(ref=f"arbetslista-{turn_id[:12]}", assigned_by=user)
            work_allowed = not read_only and self.case_workspace is not None
            starter = CaseWorkStarter(self.case_workspace, user, turn_id) if work_allowed else None
            eco = Ecosystem.load()
            constraints = [
                "Du är handläggarens kollega i ett öppet samtal. Svara kort och konkret.",
                "Läs uppgifterna med verktygen innan du svarar; tidigare svar är bara underlag.",
                "Personuppgifter läser du bara för den person, försäkring eller det ärende handläggaren valt.",
                "Du registrerar, rättar och ändrar ingenting själv. Ändringar sker i ett ärende.",
                "Kundkontakt, pensioner, utbetalningar och beslut som kräver människa är handläggarens.",
            ]
            if starter is not None:
                constraints.append("Starta ärendeuppdrag med start_case_work bara när handläggaren uttryckligen "
                                   "ber dig handlägga ärenden; säg aldrig att ett ärende är klart innan utfallet finns.")
            if notice:
                constraints.append(notice)
            if subject:
                constraints.append(f"Handläggaren har valt {subject}. Läs bara den personens uppgifter.")
            only = READS + (("start_case_work",) if starter is not None else ())
            request = RunRequest(
                task_id=turn_id, target_team=TEAM, goal=message, background=background, limits=limits,
                result_schema="HandlerAnswer", only_skills=only, constraints=tuple(constraints),
                execution_scope_ref=scope.ref if scope else None, case_id=case_id,
                references=(case_id,) if case_id else (), worklist_ref=worklist.ref,
                allowed_effects=frozenset({OperationKind.READ, OperationKind.COMPUTE}
                                          | ({OperationKind.WRITE} if starter is not None else set())),
                expected_output="Svaret, underlaget och vad som saknas. Ställ frågor när uppdraget behöver preciseras.")
            service = self.agent.agent_service_factory()
            profile = compile_profile(eco, SkillRegistry.build(eco, default_registry), service, request=request)
            outcome = run_agent(self.agent.ai(), profile, service, request, scope=scope, worklist=worklist,
                                gateways=Gateways(case_work=starter), run_id=run_id,
                                journal_dir=self.journal_dir or self.agent.journal_dir)
            result = outcome.result.model_dump(mode="json")
            state = "completed" if outcome.result.status == RunStatus.COMPLETED else "needs_human"
        except (ServiceError, HarnessError) as exc:
            log.info("handler_dialogue_subject_unavailable", extra={"run_id": run_id})
            state, result = "needs_human", {"summary": f"Jag kunde inte läsa det du valde: {str(exc)[:300]}",
                                            "run_id": run_id}
        except Exception:
            log.exception("handler_dialogue_run_failed", extra={"run_id": run_id})
            state, result = "failed", {"summary": "Körningen kunde inte slutföras. Kontrollera körspåret innan "
                                                  "du frågar igen.", "run_id": run_id}
        started = list(starter.started) if starter is not None else []
        result = {**result, **chosen, **extra, **({"context": context} if context else {}),
                  **({"case_works": started} if started else {})}
        with self.session_factory() as session:
            session.execute(update(TeamTurn).where(TeamTurn.id == turn_id, TeamTurn.status == "running")
                            .values(status=state, result=result))
        for work_id in started:  # ärendenas egen handläggning, en i taget efter svaret (H8)
            try:
                self.case_workspace.process(work_id)
            except Exception:  # noqa: BLE001 – uppdraget står kvar i ärendet för uppföljning
                log.exception("handler_dialogue_case_work_failed", extra={"run_id": run_id})
        return True

    def interrupt(self, ident, turn_id, actor):
        with self.session_factory() as session:
            self._conversation(session, ident, actor)
            session.execute(update(TeamTurn).where(TeamTurn.id == turn_id, TeamTurn.conversation_id == ident,
                                                   TeamTurn.status.in_(("queued", "running")))
                            .values(status="interrupted"))
