"""Appfabriken för handläggar-UI:t.

    app = create_app()                                  # inställningar ur miljön, databas enligt HANDLAGGARE_DB
    app = create_app(service=ServiceLayer(...), settings=WebSettings(...))   # t.ex. i tester

Bara lokalt: servern binds till 127.0.0.1 (`python -m web`), Host-huvudet
måste vara en lokal adress (skydd mot DNS-rebinding) och varje skrivformulär
bär en token per process (skydd mot att en annan webbplats postar hit).
Normala webbstarter använder verifierade plattformssessioner för båda rollerna.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agents.capital_dialogue import CapitalDialogue
from agents.case_workspace import CaseWorkspace
from agents.development import DEFAULT_RUN_DIR
from agents.handler_dialogue import HandlerDialogue
from agents.mission_archive import MissionArchive
from ai import AIClient
from reporting.premium_deliveries import PremiumDeliveries
from services import ServiceLayer
from services.change_releases import ChangeReleases
from services.change_requests import ChangeRequests, has_change_tables
from services.development_demo import DemoDelivery
from web import roles
from web.agent import CaseAgent
from web.config import REPO_ROOT, WebConfigError, WebSettings
from web.development_github import GitHubReader
from web.handler import STATIC_DIR, new_csrf_token, render
from web.operator_auth import OperatorAuth
from web.operator_forms import HEADERS, Submissions
from web.portal import authorize, unavailable
from web.presenters import ErrorView
from web.routes import (
    actuarial_dialogue,
    handler_dialogue,
    actuary,
    actuary_valuations,
    auth,
    capital,
    capital_dialogue,
    capital_orders,
    case_workspace,
    cases,
    changes,
    company_dialogue,
    company_missions,
    decision_rights,
    development,
    enrollment,
    environments,
    insured,
    journal,
    mission_archive,
    operator,
    parameters,
    pensions,
    premium_payments,
    premium_reports,
)

log = logging.getLogger("web")


def create_app(
    service: ServiceLayer | None = None, settings: WebSettings | None = None, case_agent: CaseAgent | None = None,
    case_workspace_console: CaseWorkspace | None = None,
    actuarial_dialogue_console=None,
    handler_dialogue_console=None,
    company_ai: AIClient | None = None,
) -> FastAPI:
    """case_agent: handläggaragenten för ärenden. Byggs med tjänstelagret om inget anges;
    med ett givet tjänstelager utan agent visas ärendena utan knappen *Starta agent*.

    """
    settings = settings or WebSettings.from_env()
    if company_ai is not None and (settings.database != "demo" or settings.operator_password_hash is None):
        raise WebConfigError("Bolagspiloten kräver demo och operatörsinloggning")
    if service is None:
        from web.database import build_services

        service, built_agent = build_services(settings)
        case_agent = case_agent or built_agent
    change_requests = None
    if service._session_factory:
        from web.database import DEVELOPMENT_DATABASES

        if settings.database in DEVELOPMENT_DATABASES and has_change_tables(service._session_factory):
            change_requests = ChangeRequests(service._session_factory)
    app = FastAPI(title="Artificiellalecta – handläggare", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.service = service
    app.state.change_requests = change_requests
    app.state.change_releases = (
        # Merge och införande i appen finns bara i demo, med testdubblar. I förhandsmiljön mergas
        # kandidaten med git och förs in efter Karls OK, utanför utvecklingsytan.
        ChangeReleases(change_requests, DemoDelivery(settings.demo_path))
        if change_requests is not None and settings.database == "demo" else None
    )
    app.state.company_missions = None
    if change_requests is not None and settings.database == "demo" and settings.operator_password_hash is not None:
        from web.database import build_company_missions

        app.state.company_missions = build_company_missions(
            settings, service, change_requests, app.state.change_releases, ai=company_ai,
        )
    app.state.development_runs = DEFAULT_RUN_DIR
    app.state.development_github = GitHubReader(
        settings.development_github_repository, settings.development_github_token,
    ) if app.state.change_requests is not None else None
    app.state.case_agent = case_agent
    app.state.case_workspace = case_workspace_console or (
        CaseWorkspace.build(service, case_agent) if case_agent is not None and service._session_factory else None
    )
    app.state.actuarial_dialogue = actuarial_dialogue_console
    app.state.capital_dialogue = None
    if settings.database == "demo" and service._session_factory:
        capital_console = CapitalDialogue(service, settings.demo_path, dataset_ref=settings.dataset_ref)
        if not settings.keep_schema or capital_console.has_storage():
            app.state.capital_dialogue = capital_console
    # Handläggarens samtal (B-063): samma handläggaragent och ärendekö som ärendedialogen
    app.state.handler_dialogue = handler_dialogue_console or (
        HandlerDialogue(service, case_agent, app.state.case_workspace, environment_id=settings.database,
                        dataset_ref=settings.dataset_ref)
        if case_agent is not None and app.state.case_workspace is not None else None
    )
    app.state.actuary_submissions = Submissions()
    app.state.mission_archive = MissionArchive(service._session_factory) if service._session_factory else None
    app.state.settings = settings
    app.state.premium_deliveries = PremiumDeliveries(REPO_ROOT / "logs" / "simulation" / "paket-c")
    app.state.csrf_token = new_csrf_token()
    app.state.operator_auth = OperatorAuth(
        settings.operator_id, settings.operator_password_hash,
        handler_id=settings.handler_login_id,
        handler_password_hash=settings.handler_password_hash if settings.portal_login else None,
        team_accounts=settings.team_accounts if settings.portal_login else (),
    )
    app.state.roles = roles.load()

    app.middleware("http")(authorize)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
    if settings.business_day is not None:  # bara demodatabasen (WebSettings), paket B steg 8 Z13
        from simulation.business_day import BusinessDayMiddleware

        app.add_middleware(BusinessDayMiddleware, day=settings.business_day)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(auth.router)
    app.include_router(enrollment.router)  # före insured: /forsakrade/ny är inget personnummer
    app.include_router(insured.router)
    app.include_router(changes.router)
    app.include_router(journal.router)
    app.include_router(cases.router)
    app.include_router(premium_payments.router)
    app.include_router(pensions.router)
    app.include_router(premium_reports.router)
    app.include_router(case_workspace.router)
    app.include_router(parameters.router)
    app.include_router(environments.router)
    app.include_router(operator.router)
    app.include_router(decision_rights.router)
    app.include_router(mission_archive.router)
    app.include_router(company_missions.router)
    app.include_router(company_dialogue.router)
    app.include_router(development.router)
    app.include_router(capital.router)
    app.include_router(capital_dialogue.router)
    app.include_router(capital_orders.router)
    app.include_router(actuary.router)
    app.include_router(actuarial_dialogue.router)
    app.include_router(handler_dialogue.router)
    app.include_router(actuary_valuations.router)

    @app.get("/_instance")
    def instance(request: Request):
        """Startskriptets miljökontroll; inga databasfrågor eller anslutningsuppgifter."""
        return JSONResponse(
            {"application": "artificiellalecta-handlaggare", "database": request.app.state.settings.database,
             "environment_switching": True, "portal_login": request.app.state.settings.portal_login},
            headers={"Cache-Control": "no-store"},
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        if request.url.path in {"/logga-in", "/logga-ut"}:
            # Ingen databasläsning eller återgivning av formulärvärden på autentiseringsfel.
            return auth.login_page(request, message="Förfrågan kunde inte genomföras. Ladda om inloggningssidan.",
                                   status_code=exc.status_code)
        title = {403: "Ej tillåtet", 404: "Sidan finns inte"}.get(exc.status_code, "Fel")
        detail = exc.detail if isinstance(exc.detail, str) else "Förfrågan kunde inte hanteras."
        if request.method in {"GET", "HEAD"}:
            notice = unavailable(request, exc.status_code, detail)
            if notice is not None:
                return notice
        if exc.status_code == 404 and detail == "Not Found":
            detail = "Adressen finns inte i handläggar-UI:t."
        error = ErrorView("error", title, detail, exc.status_code, nothing_changed=False)
        if request.url.path.startswith((premium_reports.BASE, capital.ROOT)):
            response = render(request, "error.html", {"error": error}, status_code=exc.status_code, check_database=False)
            response.headers.update(HEADERS)
            return response
        if request.url.path.startswith(development.BASE):
            return development.respond(request, "error.html", {"error": error}, status_code=exc.status_code)
        response = render(request, "error.html", {"error": error}, status_code=exc.status_code)
        if request.url.path.startswith((company_missions.BASE, company_missions.OLD_BASE, company_dialogue.ROOT, mission_archive.BASE, "/floden", "/team/aktuarie")):
            response.headers.update(HEADERS)
        return response

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        if request.url.path.startswith(premium_reports.BASE):
            error = ErrorView("error", "Rapportunderlaget kunde inte läsas",
                              "Kontrollera den lokala körkatalogen och rapportregistret.", 503, nothing_changed=False)
            response = render(request, "error.html", {"error": error}, status_code=503, check_database=False)
            response.headers.update(HEADERS)
            return response
        if request.url.path.startswith(capital.ROOT):
            error = ErrorView("error", "Kapitalets arbetsyta kunde inte läsas",
                              "Kontrollera det lokala arkivet innan du försöker igen.", 503, nothing_changed=False)
            response = render(request, "error.html", {"error": error, "operator_page": True}, status_code=503,
                              check_database=False)
            response.headers.update(HEADERS)
            return response
        if request.url.path.startswith(development.BASE):
            error = ErrorView("error", "Utvecklingsytan är tillfälligt otillgänglig",
                              "Kontrollera ärendelistan innan du registrerar ärendet igen.", 503, nothing_changed=False)
            return development.respond(request, "error.html", {"error": error}, status_code=503)
        if request.url.path.startswith(("/arenden", "/godkannanden")):
            error = ErrorView("error", "Arbetsytan kunde inte läsas",
                              "Kontrollera anslutning och uppdragens status innan du försöker igen.",
                              503, nothing_changed=False)
            response = render(request, "error.html", {"error": error}, status_code=503)
            response.headers["Cache-Control"] = "no-store"
            return response
        if request.url.path.startswith((company_missions.BASE, company_missions.OLD_BASE, company_dialogue.ROOT, mission_archive.BASE, "/floden", "/team/aktuarie")):
            error = ErrorView("error", "Uppdraget kunde inte läsas", "Kontrollera uppdragslistan innan du försöker igen.",
                              503, nothing_changed=False)
            response = render(request, "error.html", {"error": error}, status_code=503)
            response.headers.update(HEADERS)
            return response
        if request.url.path in {"/logga-in", "/logga-ut"}:
            log.error("operator_auth_unavailable")
            return auth.login_page(request, message="Inloggningen är tillfälligt otillgänglig.", status_code=503)
        log.exception("Oväntat fel i handläggar-UI:t")
        error = ErrorView("error", "Oväntat fel", f"{type(exc).__name__}: {exc}", 500, nothing_changed=False)
        return render(request, "error.html", {"error": error}, status_code=500)

    return app
