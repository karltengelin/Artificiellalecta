"""OC-1/2: läsbar ledningsöversikt. Inga modell- eller verksamhetsskrivningar."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi import APIRouter, Request

from agents.ecosystem import Ecosystem
from ai import load_config
from management.finops_budget import D10_LIMIT_USD
from management.metrics import DEFINITIONS, company_observations, observation
from management.telemetry import TEAM_NAMES, read_telemetry
from web.handler import read, render, settings
from web.routes.capital import central_status

router = APIRouter()


def months(today: date) -> list[date]:
    index = today.year * 12 + today.month - 1
    return [date((index - i) // 12, (index - i) % 12 + 1, 1) for i in range(12)]


def cost_chart(telemetry):
    teams = {}
    for row in telemetry.rows:
        value, unknown = teams.get(row.team, (Decimal(0), 0))
        teams[row.team] = (value + row.known, unknown + row.unknown)
    maximum = max(telemetry.daily_known.values(), default=Decimal(0))
    return {"days": [(day, value, int(value / maximum * 100) if maximum else 0)
                     for day, value in sorted(telemetry.daily_known.items())],
            "teams": sorted(teams.items(), key=lambda item: (-item[1][0], item[0]))}


@router.get("/central")
@router.get("/central/team")
@router.get("/central/kostnader")
@router.get("/central/underlag")
def operator_overview(request: Request, month: str = "", matt: str = ""):
    config = settings(request)
    today = date.today()
    choices = months(today)
    try:
        selected = date.fromisoformat(month + "-01") if month else choices[0]
        if selected not in choices:
            raise ValueError("Otillåten period")
    except ValueError:
        return render(request, "operator.html", {"operator_page": True, "invalid_month": True}, status_code=422)
    period = (selected, date(selected.year + (selected.month == 12), selected.month % 12 + 1, 1))
    now = datetime.now(UTC)
    metrics = []
    source_failed = False
    try:
        data = read(request, "get_company_metrics", {"month": selected})
    except Exception:  # no fallback source or database error details
        source_failed = True
        data = None
    metrics.extend(company_observations(
        data, environment_id=config.database, dataset_ref=config.dataset_ref,
        period=period, today=today, now=now,
    ))
    for key in ("capital_market_value_sek", "fta_sek", "consolidation_ratio", "liquidity_coverage"):
        metrics.append(observation(key, environment_id=config.database, dataset_ref=config.dataset_ref,
                                   now=now, as_of_date=today, note=DEFINITIONS[key].source + "."))
    profile_error = False
    try:
        ecosystem = Ecosystem.load()
        configured = {key: ecosystem.agents[team.lead].name for key, team in ecosystem.teams.items()}
        profile_ref = ecosystem.checksum
    except Exception:  # noqa: BLE001 – trasig profil är okänd konfiguration, inte ett planerat team
        configured, profile_ref, profile_error = {}, None, True
    try:
        model_refs = set(load_config().models)
    except Exception:  # noqa: BLE001 – okänd modellkatalog får inga fria modellnamn ur loggen
        model_refs = set()
    telemetry = read_telemetry(config.operator_manifest, environment_id=config.database, dataset_ref=config.dataset_ref,
                               period=period, known_models=model_refs, now=now)
    cost_metrics = [observation(
        key, environment_id=config.database, dataset_ref=config.dataset_ref, now=now, period=period,
        value=value, availability="missing" if value is None else "stale" if telemetry.freshness == "stale" else "available",
        quality="unknown" if value is None else "provisional", data_through=telemetry.last_success_at,
        note="Känd del av synliga försök. Full SDK-/pristäckning saknas." if value is not None else "Källunderlag saknas.",
        evidence_refs=(f"local-telemetry-index:{now.isoformat()}",) if value is not None else (),
    ) for key, value in (("agent_cost_known_usd", telemetry.known), ("agent_unknown_attempts_count", telemetry.unknown))]
    teams = [{"id": key, "name": name, "configured": key in configured,
                  "lead": configured.get(key), "states": telemetry.runs.get(key, {})} for key, name in TEAM_NAMES.items()]
    pilot = request.app.state.company_missions
    response = render(request, "operator.html", {
        "operator_page": True, "active_view": request.url.path.rsplit("/", 1)[-1],
        "metrics": metrics, "cost_metrics": cost_metrics, "definitions": DEFINITIONS, "telemetry": telemetry, "teams": teams,
        "cost_chart": cost_chart(telemetry), "d10_limit": D10_LIMIT_USD,
        "months": choices, "selected_month": selected.strftime("%Y-%m"), "selected_metric": matt, "period": period,
        "now": now, "source_failed": source_failed, "profile_error": profile_error, "profile_ref": profile_ref,
        "dataset_ref": config.dataset_ref,
        "capital_status": central_status(request) if request.url.path == "/central" else None,
        "actuary_ready": request.app.state.actuarial_dialogue is not None,
        "company_ready": pilot is not None and pilot.ai is not None,
    })
    response.headers["Cache-Control"] = "no-store"
    return response
