"""SQLAlchemy-modell för aktuariens månadskontroller (A8 steg b, B-059 punkt 2–3, P6-A8-001 A8-6).

Se 02_system/databasschema.md §9m.

`actuarial_checks` sparar en kontroll per stängt månadsslut och slag. Det första slaget är kapitalbufferten
`capital_buffer` (E_min, PR-ITP1-028): underlagets kontrollsumma (journalens stängda läge, planerna, grunderna
och bolagskontot), resultatets kontrollsumma, E_min med stressgap och likviditetsdel, bolagskontot och bristen,
och aggregat per uttagsdelens läge med småcellsskydd – aldrig individrader. Rollen `agent_aktuarie` får läsa
tabellen.

Status `draft` → `reviewed` (aktuariens granskning G1, människa, binder kontrollsumman) → `superseded` (när
en senare granskning för samma period ersätter den). Samma underlag och resultat ger ingen ny rad.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base

CHECK_KINDS = ("capital_buffer",)
CHECK_STATUSES = ("draft", "reviewed", "superseded")
_JSON = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
_MONEY = Numeric(20, 2)


def _in(column: str, values) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class ActuarialCheck(Base):
    """En aktuariell månadskontroll per stängt månadsslut; bara aggregat."""

    __tablename__ = "actuarial_checks"
    __table_args__ = (
        CheckConstraint(_in("kind", CHECK_KINDS), name="ck_actuarial_checks_kind"),
        CheckConstraint(_in("status", CHECK_STATUSES), name="ck_actuarial_checks_status"),
        CheckConstraint("status = 'draft' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)",
                        name="ck_actuarial_checks_reviewed"),
        CheckConstraint("length(source_checksum) = 64 AND length(checksum) = 64", name="ck_actuarial_checks_checksums"),
        CheckConstraint("e_min_sek >= 0 AND stress_gap_sek >= 0 AND liquidity_sek >= 0 AND shortfall_sek >= 0 "
                        "AND e_min_sek >= stress_gap_sek + liquidity_sek",
                        name="ck_actuarial_checks_amounts"),
        UniqueConstraint("kind", "period_end", "version", name="uq_actuarial_checks_version"),
        UniqueConstraint("kind", "checksum", name="uq_actuarial_checks_checksum"),
        # Högst en granskad kontroll per slag och period; en senare granskning ersätter den
        Index("uq_actuarial_checks_one_reviewed", "kind", "period_end", unique=True,
              postgresql_where=text("status = 'reviewed'"), sqlite_where=text("status = 'reviewed'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    #: Underlaget: journalens gällande stängning, planerna, grunderna och bolagskontot
    source_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    #: SHA-256 av `content`; granskningen binder den
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(_JSON, nullable=False)
    e_min_sek: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    stress_gap_sek: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    liquidity_sek: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    #: Bolagskontot för månaden efter perioden, med insättningar efter stängningen
    company_balance_sek: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    #: max(0, E_min − bolagskontot): bristen som ger ärendet `capital_buffer`
    shortfall_sek: Mapped[Decimal] = mapped_column(_MONEY, nullable=False)
    checks_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    case_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("cases.id"), nullable=True)
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    reviewed_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("actuarial_checks.id"),
                                                            nullable=True)

    def __repr__(self) -> str:
        return f"<ActuarialCheck {self.kind} {self.period_end} v{self.version} {self.status}>"
