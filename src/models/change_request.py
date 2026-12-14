"""Ändringsärendena i projekt 11: ärenden, deras händelser och införandets händelser (B-065 AP9).

Tabellerna låg tidigare i en egen metadata som bara skapades i demofilen. De hör nu till bolagets
schema så att utvecklingsytan fungerar mot Postgres (D3: en förmåga är klar först mot Postgres), följer
med i backup och återställning och kan föras in i Lakebase med
`scripts/migrations/migrate_change_requests.py`. Kolumnerna är oförändrade. Tabellerna skrivs bara av
`services.change_requests` och `services.change_releases`; agentrollerna har inga rättigheter på dem.
"""

from sqlalchemy import JSON, Column, ForeignKey, Index, Integer, String, Table
from sqlalchemy.dialects.postgresql import JSONB

from .base import Base

_JSON = JSON().with_variant(JSONB(), "postgresql")

change_requests_table = Table(
    "change_requests", Base.metadata,
    Column("id", String(36), primary_key=True),
    Column("requested_by", String(100), nullable=False, index=True),
    Column("status", String(24), nullable=False),
    Column("created_at", String(32), nullable=False),  # ISO 8601 i UTC
    Column("draft", _JSON, nullable=False),
)
change_request_events = Table(
    "change_request_events", Base.metadata,
    Column("id", Integer, primary_key=True),
    Column("request_id", ForeignKey("change_requests.id"), nullable=False),
    Column("actor_id", String(100), nullable=False),
    Column("occurred_at", String(32), nullable=False),
    Column("action", String(12), nullable=False),
    Column("previous", String(300)),
    Column("current", String(300)),
    Index("ix_change_request_events_request_action_id", "request_id", "action", "id"),
)
change_release_events = Table(
    "change_release_events", Base.metadata,
    Column("id", Integer, primary_key=True),
    Column("request_id", ForeignKey("change_requests.id"), nullable=False, index=True),
    Column("actor_id", String(100), nullable=False),
    Column("occurred_at", String(32), nullable=False),
    Column("action", String(24), nullable=False),
    Column("payload", _JSON, nullable=False),
)

CHANGE_TABLES = (change_requests_table, change_request_events, change_release_events)
