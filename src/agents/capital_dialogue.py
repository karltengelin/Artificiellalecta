"""Varaktiga samtal med portföljförvaltningsagenten i lokal Demo."""

import logging
import re
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import inspect, select, update
from sqlalchemy.exc import IntegrityError

from agents.actuarial_dialogue import ActuarialDialogue
from agents.assignments import run_assignment
from agents.delegation import PERSONAL_NUMBER
from agents.ecosystem import Ecosystem
from agents.gateways import GatewayError, Gateways
from agents.gateways.drafts import _check_content
from agents.run import RunRequest, RunStatus
from agents.skills import SkillRegistry
from ai import get_client
from capital.dialogue_sources import READS, CapitalDialogueSources, CapitalDialogueTools
from capital.report_case import workspace_path
from models import TeamConversation, TeamTurn
from services import OperationKind
from services.errors import AccessDeniedError, ConflictError, InvalidInputError, NotFoundError

log = logging.getLogger(__name__)
TEAM = "kapital"
ACTIVE = ("queued", "running")
STATUSES = {"queued": "Köat", "running": "Agenten arbetar", "completed": "Svar finns",
            "needs_human": "Behöver uppföljning", "failed": "Körningen misslyckades", "interrupted": "Avbrutet"}
_ID = re.compile(r"[0-9a-f]{32}")


class CapitalDialogue:
    environment_id = "demo"

    def __init__(self, service, demo_path, *, dataset_ref, ai_factory=get_client):
        self.service, self.session_factory = service, service._session_factory
        self.dataset_ref, self.ai_factory = dataset_ref, ai_factory
        path = workspace_path(demo_path)
        self.sources = CapitalDialogueSources(path)
        self.journal_dir = path.parent / "logs" / path.with_suffix(".capital_dialogue_runs").name

    def has_storage(self):
        with self.session_factory() as session:
            schema = inspect(session.connection())
            return all(schema.has_table(model.__tablename__) for model in (TeamConversation, TeamTurn))

    @staticmethod
    def _human(actor):
        if actor.type != "human":
            raise AccessDeniedError("Kapitalsamtalet kräver verifierad användare.")

    def _conversation(self, session, ident, actor):
        self._human(actor)
        row = session.get(TeamConversation, ident)
        if row is None or row.team != TEAM or row.created_by != actor.id:
            raise NotFoundError("Samtalet finns inte.")
        return row

    def listing(self, actor):
        self._human(actor)
        with self.session_factory() as session:
            rows = session.scalars(select(TeamConversation).where(
                TeamConversation.team == TEAM, TeamConversation.created_by == actor.id
            ).order_by(TeamConversation.created_at.desc(), TeamConversation.id).limit(100))
            return [{"id": row.id, "title": row.title} for row in rows]

    def view(self, ident, actor):
        with self.session_factory() as session:
            row = self._conversation(session, ident, actor)
            turns = session.scalars(select(TeamTurn).where(TeamTurn.conversation_id == ident)
                                    .order_by(TeamTurn.created_at, TeamTurn.id)).all()
            return {"id": row.id, "title": row.title, "statuses": STATUSES,
                    "active": any(turn.status in ACTIVE for turn in turns),
                    "turns": [{"id": turn.id, "run_id": turn.run_id, "instruction": turn.instruction,
                               "status": turn.status,
                               "result": {key: turn.result[key] for key in ("summary", "output") if key in turn.result},
                               "context": [{"id": item["id"], "label": item["label"]}
                                           for item in turn.result.get("context", [])]} for turn in turns]}

    def submit(self, ident, message, *, actor, key, view_key=None, context=None, reading=None):
        self._human(actor)
        context = ActuarialDialogue._context(context)
        message = message.strip()
        if not (1 <= len(message) <= 6000 and _ID.fullmatch(key) and _ID.fullmatch(ident)):
            raise InvalidInputError("Ange ett meddelande och en giltig samtalsreferens.")
        if PERSONAL_NUMBER.search(message) or "@" in message:
            raise InvalidInputError("Ställ frågan utan personnummer eller e-postadress.")
        try:
            _check_content(message)
        except GatewayError as exc:
            raise InvalidInputError("Meddelandet innehåller otillåtet innehåll.") from exc
        try:
            with self.session_factory() as session:
                row = session.scalar(select(TeamConversation).where(TeamConversation.id == ident).with_for_update())
                if row is None:
                    session.add(TeamConversation(id=ident, team=TEAM, title=message[:100], created_by=actor.id))
                    session.flush()
                elif row.team != TEAM or row.created_by != actor.id:
                    raise NotFoundError("Samtalet finns inte.")
                existing = session.scalar(select(TeamTurn).where(TeamTurn.conversation_id == ident,
                                                                 TeamTurn.submission_key == key))
                if existing:
                    old_ids = [item["id"] for item in existing.result.get("context", [])]
                    if (existing.instruction != message or existing.result.get("view_key") != view_key
                            or old_ids != [item["id"] for item in context]):
                        raise ConflictError("Beställnings-id används redan.")
                    return existing.id
                if session.scalar(select(TeamTurn.id).where(TeamTurn.conversation_id == ident,
                                                            TeamTurn.status.in_(ACTIVE))):
                    raise ConflictError("Vänta på svaret eller avbryt den pågående frågan.")
                turn_id = uuid4().hex
                session.add(TeamTurn(id=turn_id, conversation_id=ident, submission_key=key,
                                     instruction=message, submitted_by=actor.id, status="queued",
                                     run_id="run-" + uuid4().hex[:20], created_at=datetime.now(UTC),
                                     result={"context": context, "view_key": view_key, "reading": reading}))
                return turn_id
        except IntegrityError as exc:
            raise ConflictError("En samtidig fråga registrerades. Läs samtalet igen.") from exc

    def process(self, turn_id):
        with self.session_factory() as session:
            claim = session.execute(update(TeamTurn).where(TeamTurn.id == turn_id, TeamTurn.status == "queued",
                TeamTurn.conversation_id.in_(select(TeamConversation.id).where(TeamConversation.team == TEAM)))
                .values(status="running", revision=TeamTurn.revision + 1))
            if claim.rowcount != 1:
                return
            turn = session.get(TeamTurn, turn_id)
            prior = session.scalars(select(TeamTurn).where(TeamTurn.conversation_id == turn.conversation_id,
                TeamTurn.id != turn_id, TeamTurn.status.in_(("completed", "needs_human")))
                .order_by(TeamTurn.created_at.desc(), TeamTurn.id.desc()).limit(6)).all()
            history = "\n\n".join(f"Tidigare fråga: {t.instruction}\nTidigare svar: {t.result.get('summary', '')}"
                                  for t in reversed(prior))[-12000:]
            context = "\n\n".join(item["text"] for item in turn.result["context"])
            request = RunRequest(task_id=turn_id, target_team=TEAM, goal=turn.instruction,
                background="\n\n".join(filter(None, (context, history))),
                only_skills=READS, allowed_effects=frozenset({OperationKind.READ}), result_schema="CapitalDialogueAnswer",
                constraints=("Du svarar på frågor i läsläge i lokal Demo. Läs ett relevant underlag med verktygen.",
                             "Vyns etiketter och tidigare svar är vägledning. Kontrollera talen i verktygssvaren.",
                             "Förklara luckor i källrätt eller källtäckning. Portföljen och orderna är simulerade.",
                             "Påstå inte att du har ändrat något. Förklara vid behov var operatören fattar beslut."))
        try:
            ecosystem = Ecosystem.load()
            skills = SkillRegistry.build(ecosystem, self.service.registry)
            gateway = CapitalDialogueTools(self.sources, turn.submitted_by, turn.run_id, turn.result["reading"])
            outcome = run_assignment(self.ai_factory(), ecosystem, skills, self.service, request,
                                     gateways=Gateways(capital=gateway), run_id=turn.run_id,
                                     journal_dir=self.journal_dir).result
            result = outcome.model_dump(mode="json")
            answered = (outcome.output or {}).get("result", {}).get("status") == "answered"
            status = "completed" if outcome.status == RunStatus.COMPLETED and answered else "needs_human"
        except Exception as exc:
            log.warning("Kapitaldialog %s misslyckades (%s)", turn.run_id, type(exc).__name__)
            status, result = "failed", {"summary": "Samtalet fick inget svar. Kontrollera modellanslutningen och försök igen."}
        with self.session_factory() as session:
            session.execute(update(TeamTurn).where(TeamTurn.id == turn_id, TeamTurn.status == "running")
                            .values(status=status, result=turn.result | result))

    def interrupt(self, ident, turn_id, actor):
        with self.session_factory() as session:
            self._conversation(session, ident, actor)
            session.execute(update(TeamTurn).where(TeamTurn.id == turn_id,
                TeamTurn.conversation_id == ident, TeamTurn.status.in_(ACTIVE)).values(status="interrupted"))
