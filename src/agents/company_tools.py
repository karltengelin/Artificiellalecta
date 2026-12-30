"""Verktygskontrakt för bolagsorkestratörens uppdragsgateway."""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agents.gateways.regulatory import HANDLE_PATTERN
from agents.team_result_contract import LIMITS, DependencyRef

TEAM = "operator_central"
SKILL = "coordinate_company_work"


# Det modellen ser så länge öppna uppdrag är avstängda (standard). Ingen docstring i någon av klasserna: den hamnar
# som "description" i verktygsschemat.
class TypedCoordinationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["catalog", "status", "order", "review"]
    target_team: str | None = Field(default=None, max_length=40)
    review_kind: Literal["approve_interpretation", "prepare_parameter_activation", "prepare_development"] | None = None
    key: str | None = Field(default=None, pattern=r"^[a-z0-9_-]{1,48}$")
    source: str | None = Field(default=None, pattern=HANDLE_PATTERN)
    basis: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    goal: str | None = Field(default=None, max_length=500)


# Hela kontraktet. Varje anrop prövas mot det, så att order_open med spärren av nekas som säkerhetsbrott och inte bara
# som ett okänt värde. Modellen ser det bara när öppna uppdrag är på; nya öppna val läggs här.
class CoordinationInput(TypedCoordinationInput):
    action: Literal["catalog", "status", "order", "order_open", "review"]
    # Bara för action order_open, och bara när katalogen anger open_tasks. Avstängt som standard (E1).
    references: list[str] = Field(default_factory=list, max_length=6, description="order_open: källhandtag")
    constraints: list[Annotated[str, Field(min_length=1, max_length=300)]] = Field(
        default_factory=list, max_length=4, description="order_open: avgränsningar")
    expected_output: str | None = Field(default=None, max_length=300, description="order_open: önskat svar")
    depends_on: list[DependencyRef] = Field(
        default_factory=list, max_length=LIMITS.max_references,
        description="order_open: tidigare öppna deluppdrag och de delar (allowed_parts) som får läsas")
    replaces: str | None = Field(
        default=None, pattern=r"^[a-f0-9]{32}$",
        description="order_open: id för ett tidigare öppet deluppdrag till samma team som den nya beställningen "
        "ersätter, till exempel när status visar det som stale. För en komplettering: använd depends_on i stället")


class CoordinationResult(BaseModel):
    data: dict[str, Any]
