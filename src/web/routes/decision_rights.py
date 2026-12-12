"""Beslutsrätt per roll (B-065 K11, AP2): läsvy i Bolaget.

Visar samma uppgifter som `02_system/beslutsratt_per_roll.md`, räknade ur webbens tjänstelager
(åtkomstregistret med golven och regelstatusen), körpolicyn, teamens databasroller och webbens roller
(`agents.decision_rights`). Sidan läser bara konfiguration – ingen databas och inga modellanrop – och
ändrar ingenting. En ändrad beslutsrätt görs i registret eller körpolicyn genom granskad merge.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from agents.decision_rights import build
from web.handler import render, service

router = APIRouter()


@router.get("/central/beslutsratt")
async def decision_rights_page(request: Request):
    rights = await run_in_threadpool(build, service(request))
    teams = {team.team: team for team in rights.teams}
    return render(request, "decision_rights.html", {"rights": rights, "teams": teams}, check_database=False)
