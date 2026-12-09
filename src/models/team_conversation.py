"""Teamens samtal med sin agent (projekt 12 steg 5, B-063 H7).

En gemensam samtalsmodell med teamet som kolumn. Försäkringsteamet använder den först: handläggarens
samtal på startsidan och sidochattarna i vyerna. Aktuariens samtal ligger kvar i aktuariedialogens
tabeller. Ärendets sidochatt sparas som förut i `case_messages` och `case_work`.
"""

from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base

_JSON = JSON().with_variant(JSONB(), "postgresql")


class TeamConversation(Base):
    __tablename__ = "team_conversations"
    __table_args__ = (Index("ix_team_conversations_owner", "team", "created_by"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TeamTurn(Base):
    __tablename__ = "team_turns"
    __table_args__ = (
        UniqueConstraint("conversation_id", "submission_key", name="uq_team_turn_submission"),
        CheckConstraint("status IN ('queued','running','completed','needs_human','failed','interrupted')",
                        name="ck_team_turn_status"),
        Index("uq_team_turn_active", "conversation_id", unique=True,
              postgresql_where=text("status IN ('queued','running')"),
              sqlite_where=text("status IN ('queued','running')")),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("team_conversations.id"), index=True)
    submission_key: Mapped[str] = mapped_column(String(100))
    instruction: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="queued")
    submitted_by: Mapped[str] = mapped_column(String(100))
    run_id: Mapped[str] = mapped_column(String(64), unique=True)
    result: Mapped[dict] = mapped_column(_JSON, default=dict)
    revision: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
