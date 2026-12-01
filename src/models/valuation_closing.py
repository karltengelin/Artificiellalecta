"""SQLAlchemy-modell för kvartalsbokslutet på en basvärdering (A8 steg c, B-059 med tillägg 2026-12-01).

Se 02_system/databasschema.md §9n och P6-A8-001 A8-7–A8-8.

`valuation_closings` sparar bokslutets underlag för en basvärdering ur journalen: känsligheterna enligt
kontraktet A1 §8 (ΔFTA, ΔVÅ och ΔU per kohort med småcellsskydd) och avsättningsunderlaget, ett
verifikationsförslag utan konton för FTA, villkorad återbäring och underskott. För den första basen är
beloppen ingående balanser. Bara aggregat, aldrig individrader; `agent_aktuarie` får läsa tabellen.

Status `draft` → `approved` (grinden G2, människa, efter att basen låsts i G1 med `lock_valuation`) →
`superseded` (när ett senare godkännande för samma datum ersätter det). Samma underlag ger ingen ny rad.
Aktuariens rapport ur arbetsbänken kan bindas vid G2 med id och kontrollsumma.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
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
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base

CLOSING_STATUSES = ("draft", "approved", "superseded")
_JSON = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")


def _in(column: str, values) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class ValuationClosing(Base):
    """Bokslutets underlag för en basvärdering: känsligheter och avsättningsunderlag; bara aggregat."""

    __tablename__ = "valuation_closings"
    __table_args__ = (
        CheckConstraint(_in("status", CLOSING_STATUSES), name="ck_valuation_closings_status"),
        CheckConstraint("status = 'draft' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)",
                        name="ck_valuation_closings_approved"),
        CheckConstraint("length(source_checksum) = 64 AND length(checksum) = 64",
                        name="ck_valuation_closings_checksums"),
        CheckConstraint("(agent_report_id IS NULL) = (agent_report_checksum IS NULL)",
                        name="ck_valuation_closings_report"),
        UniqueConstraint("valuation_date", "version", name="uq_valuation_closings_version"),
        UniqueConstraint("checksum", name="uq_valuation_closings_checksum"),
        # Högst ett godkänt underlag per datum; ett senare godkännande ersätter det
        Index("uq_valuation_closings_one_approved", "valuation_date", unique=True,
              postgresql_where=text("status = 'approved'"), sqlite_where=text("status = 'approved'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("valuation_runs.id"), nullable=False,
                                              index=True)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    #: Underlaget: basens resultat, utdrag, grund och kurva, och den låsta IB som avsättningen utgår från
    source_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    #: SHA-256 av `content`; G2 binder den
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False)
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    approved_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approval_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Aktuarieagentens rapport ur arbetsbänken (`actuarial_analyses`), bunden vid G2
    agent_report_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_report_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("valuation_closings.id"),
                                                            nullable=True)

    def __repr__(self) -> str:
        return f"<ValuationClosing {self.valuation_date} v{self.version} {self.status}>"
