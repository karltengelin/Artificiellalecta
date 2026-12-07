"""Varaktig aktuariedialog på samma harness som företagets övriga team."""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from agents.actuarial_workbench import Workbench
from agents.company_capabilities import ACTUARY_READS
from agents.ecosystem import Ecosystem, Limits
from agents.gateways import Gateways
from agents.loop import run_agent
from agents.profile import compile_profile
from agents.run import RunRequest, RunStatus
from agents.skills import SkillRegistry
from models import ActuarialAnalysis, ActuarialConversation, ActuarialTurn
from services import default_registry
from services.errors import (
    AccessDeniedError,
    ConflictError,
    InvalidInputError,
    NotFoundError,
)

log = logging.getLogger(__name__)
#: Vyns kontext från sidochatten (B-062 G12): högst åtta delar, var och en kort och utan styrtecken.
CONTEXT_ITEMS, CONTEXT_TEXT = 8, 3000
_CONTEXT_ID = re.compile(r"^[a-z0-9-]{1,40}$")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
STATUSES = {"queued": "Köat", "running": "Aktuarien arbetar", "completed": "Svar finns",
            "needs_human": "Behöver uppföljning", "failed": "Körningen misslyckades", "interrupted": "Avbrutet"}


class ActuarialDialogue:
    def __init__(self, trusted, agent_service, ai, *, journal_dir=None, environment_id=None, dataset_ref=None):
        self.trusted, self.agent_service, self.ai = trusted, agent_service, ai
        self.session_factory, self.journal_dir = trusted._session_factory, journal_dir
        self.environment_id, self.dataset_ref = environment_id, dataset_ref

    @staticmethod
    def _human(actor):
        if actor.type != "human":
            raise AccessDeniedError("Dialogen kräver verifierad operatör")

    def _conversation(self, session, ident, actor):
        self._human(actor)
        row = session.get(ActuarialConversation, ident)
        if row is None or row.created_by != actor.id:
            raise NotFoundError("Dialogen saknas")
        return row

    def listing(self, actor):
        self._human(actor)
        with self.session_factory() as session:
            return [{"id": r.id, "title": r.title, "created_at": r.created_at} for r in session.scalars(
                select(ActuarialConversation).where(ActuarialConversation.created_by == actor.id)
                .order_by(ActuarialConversation.created_at.desc()).limit(100))]

    def view(self, ident, actor):
        with self.session_factory() as session:
            row = self._conversation(session, ident, actor)
            turns = session.scalars(select(ActuarialTurn).where(ActuarialTurn.conversation_id == ident)
                                     .order_by(ActuarialTurn.created_at, ActuarialTurn.id)).all()
            deliveries = session.scalars(select(ActuarialAnalysis).where(ActuarialAnalysis.conversation_id == ident)
                                          .order_by(ActuarialAnalysis.created_at)).all()
            return {"id": row.id, "title": row.title,
                    "turns": [{**{k: getattr(t, k) for k in ("id", "instruction", "status", "result", "run_id",
                                                               "created_at")},
                               "context": [{"id": c["id"], "label": c["label"]} for c in t.result.get("context", ())]}
                              for t in turns],
                    "deliveries": [{k: getattr(d, k) for k in ("id", "kind", "title", "checksum", "run_id")}
                                   for d in deliveries], "statuses": STATUSES,
                    "active": any(t.status in {"queued", "running"} for t in turns)}

    @staticmethod
    def _context(items) -> list[dict]:
        """Vyns kontext byggs av webbens betrodda kod; här kontrolleras bara form och storlek."""
        items = list(items or ())
        if len(items) > CONTEXT_ITEMS:
            raise InvalidInputError(f"Vyns kontext får ha högst {CONTEXT_ITEMS} delar")
        clean = []
        for item in items:
            ident, label, text = str(item.get("id", "")), str(item.get("label", "")), str(item.get("text", ""))
            if (not _CONTEXT_ID.match(ident) or not 1 <= len(label) <= 80 or not 1 <= len(text) <= CONTEXT_TEXT
                    or _CONTROL.search(label + text)):
                raise InvalidInputError("Vyns kontext har fel form")
            clean.append({"id": ident, "label": label, "text": text})
        return clean

    def submit(self, ident, message, *, actor, key, context=None):
        from agents.gateways.drafts import _check_content

        self._human(actor)
        context = self._context(context)
        message = message.strip()
        if not 1 <= len(message) <= 6000 or len(key) != 32 or len(ident) != 32:
            raise InvalidInputError("Meddelandet ska vara 1–6 000 tecken och ha ett giltigt beställnings-id")
        try:
            int(key, 16)
            int(ident, 16)
        except ValueError as exc:
            raise InvalidInputError("Ogiltig dialogreferens") from exc
        _check_content(message)
        try:
            with self.session_factory() as session:
                conv = session.scalar(select(ActuarialConversation).where(ActuarialConversation.id == ident)
                                       .with_for_update())
                if conv is None:
                    conv = ActuarialConversation(id=ident, title=message[:100], created_by=actor.id)
                    session.add(conv)
                    session.flush()
                if conv.created_by != actor.id:
                    raise AccessDeniedError("Dialogen tillhör en annan operatör")
                existing = session.scalar(select(ActuarialTurn).where(
                    ActuarialTurn.conversation_id == ident, ActuarialTurn.submission_key == key))
                if existing:
                    if (existing.instruction != message or existing.submitted_by != actor.id
                            or existing.result.get("context", []) != context):
                        raise ConflictError("Beställnings-id används för ett annat meddelande")
                    return existing.id
                active = session.scalar(select(ActuarialTurn.id).where(
                    ActuarialTurn.conversation_id == ident, ActuarialTurn.status.in_(("queued", "running"))))
                if active:
                    raise ConflictError("Aktuarien arbetar fortfarande med föregående meddelande")
                turn = ActuarialTurn(id=uuid4().hex, conversation_id=ident, submission_key=key,
                    instruction=message, submitted_by=actor.id, status="queued", run_id="run-"+uuid4().hex[:20],
                    created_at=datetime.now(UTC),
                    result={"limits": Ecosystem.load().agent_limits("actuary_agent").model_dump(),
                            **({"context": context} if context else {})})
                session.add(turn)
                return turn.id
        except IntegrityError as exc:
            raise ConflictError("En samtidig beställning registrerades; läs dialogen igen") from exc

    def process(self, turn_id):
        with self.session_factory() as session:
            claimed = session.execute(update(ActuarialTurn).where(ActuarialTurn.id == turn_id,
                ActuarialTurn.status == "queued").values(status="running", revision=ActuarialTurn.revision+1))
            if claimed.rowcount != 1:
                return False
            turn = session.get(ActuarialTurn, turn_id)
            ident, message, run_id = turn.conversation_id, turn.instruction, turn.run_id
            limits = Limits(**turn.result["limits"])
            context = turn.result.get("context", [])
            previous = session.scalars(select(ActuarialTurn).where(ActuarialTurn.conversation_id == ident,
                ActuarialTurn.id != turn_id).order_by(ActuarialTurn.created_at.desc()).limit(8)).all()
            background = "\n\n".join("Operatör: "+t.instruction+"\nTidigare svar (kontrollera källan igen): "+
                str(t.result.get("summary", "")) for t in reversed(previous))[-18000:]
        if context:  # det operatören ser i vyn, först i bakgrunden (G12)
            view = "\n\n".join(f"[{c['label']}]\n{c['text']}" for c in context)
            background = ("Vyns kontext – det operatören ser på sidan när frågan ställs. Läs talen med dina "
                          "verktyg innan du använder dem:\n" + view + ("\n\n" + background if background else ""))
        try:
            eco = Ecosystem.load()
            request = RunRequest(task_id=turn_id, target_team="aktuarie", goal=message, background=background, limits=limits,
                # Bolagets aggregat läses direkt, så att talen i svaret har stöd i körningen (B-062 G9, G12)
                result_schema="ActuarialAnswer", only_skills=("actuarial_workbench", "list_regulatory_documents",
                "read_regulatory_document", "write_draft", *ACTUARY_READS),
                constraints=("Du arbetar i en öppen aktuariedialog. Välj analys utifrån uppdraget.",
                             "Läs catalog vid behov och recall/delivery för underlag från tidigare dialog.",
                             "Läs värderingar, kapitalbuffert och bolagets aggregat med läsverktygen när talen behövs.",
                             "Tidigare svar är underlag; kontrollera datareferenser innan de används.",
                             "Observerat utfall får inte skapas av dig. Redovisa konkret saknad data.",
                             "Grunder och värderingar fastställs av människa."),
                expected_output="Slutsats, underlag, osäkerhet och nästa steg. Ställ frågor när uppdraget behöver preciseras.")
            profile = compile_profile(eco, SkillRegistry.build(eco, default_registry), self.agent_service, request=request)
            gateways = Gateways(actuarial=Workbench(self.trusted, self.agent_service, ident))
            outcome = run_agent(self.ai, profile, self.agent_service, request, gateways=gateways,
                                run_id=run_id, journal_dir=self.journal_dir)
            result = outcome.result.model_dump(mode="json")
            state = "completed" if outcome.result.status == RunStatus.COMPLETED else "needs_human"
        except Exception:
            log.exception("actuarial_dialogue_run_failed", extra={"run_id": run_id})
            state, result = "failed", {"summary": "Körningen kunde inte slutföras. Kontrollera leveranser och körspår innan nytt uppdrag.",
                                        "run_id": run_id}
        if context:
            result = {**result, "context": context}
        with self.session_factory() as session:
            session.execute(update(ActuarialTurn).where(ActuarialTurn.id == turn_id,
                ActuarialTurn.status == "running").values(status=state, result=result))
        return True

    def interrupt(self, ident, turn_id, actor):
        with self.session_factory() as session:
            self._conversation(session, ident, actor)
            session.execute(update(ActuarialTurn).where(ActuarialTurn.id == turn_id,
                ActuarialTurn.conversation_id == ident, ActuarialTurn.status.in_(("queued", "running")))
                .values(status="interrupted"))

    def delivery(self, ident, delivery_id, actor):
        with self.session_factory() as session:
            self._conversation(session, ident, actor)
        return Workbench(self.trusted, self.agent_service, ident)._load(delivery_id)
