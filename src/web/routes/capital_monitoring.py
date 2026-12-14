"""Den dagliga bevakningen och aktieanalytikerns analysuppdrag i Certa."""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from agents.capital_lakebase import analyse_company
from agents.errors import HarnessError
from ai import AIError
from capital import active_orders, monitoring
from services.errors import ConflictError, NotFoundError, ServiceError
from web.handler import render, settings
from web.operator_auth import Role, area_action, area_actor, signed_in_session
from web.operator_forms import HEADERS
from web.routes.auth import auth_form

ROOT = "/team/kapital/omvarldsbevakning"
router = APIRouter()
logger = logging.getLogger(__name__)


def _url(request):
    config = settings(request)
    if not config.capital_order_test:
        raise HTTPException(404, "Bevakningen tillhör Certas förhandsmiljö.")
    return config.capital_order_test_url


@router.get(ROOT)
def board(request: Request):
    area_actor(request)
    target = _url(request)
    error = None
    try:
        with active_orders.pilot_session(target) as session:
            report, jobs = monitoring.latest(session), monitoring.analyses(session)
    except ServiceError:
        report, jobs = None, ()
        error = "Bevakningsjournalen är tillfälligt otillgänglig."
    now = datetime.now(UTC)
    job_errors = {job["id"]: message for job in jobs if (message := monitoring.analysis_error(job, now))}
    poll_jobs = any(job["status"] != "completed" and job["id"] not in job_errors for job in jobs)
    response = render(request, "capital_monitoring.html", {
        "root": ROOT, "capital_page": "monitoring", "report": report, "jobs": jobs,
        "error": error, "can_assign": signed_in_session(request).role in (Role.CAPITAL, Role.OPERATOR),
        "assigned": {job["id"] for job in jobs}, "job_errors": job_errors, "poll_jobs": poll_jobs,
    }, status_code=503 if error else 200, check_database=False)
    response.headers.update(HEADERS)
    return response


def _process(target, claim):
    answer = None
    try:
        answer = analyse_company(claim)
    except (AIError, HarnessError):
        logger.info("Kapitalets analysuppdrag kunde inte slutföras")
    try:
        with active_orders.pilot_session(target, write=True) as session:
            monitoring.complete_analysis(session, claim, answer, datetime.now(UTC))
    except ServiceError:
        logger.info("Kapitalets analyskvitto kunde inte sparas")


@router.post(ROOT + "/analys")
async def assign(request: Request, background_tasks: BackgroundTasks):
    target = _url(request)
    form = await auth_form(request, {"csrf_token", "evidence_id", "retry"})
    actor = area_action(request, form)
    if signed_in_session(request).role not in (Role.CAPITAL, Role.OPERATOR):
        raise HTTPException(403, "Analysuppdrag kräver kapitalförvaltare eller operatör.")
    ident = form.get("evidence_id", "")
    if len(ident) != 64 or any(char not in "0123456789abcdef" for char in ident):
        raise HTTPException(422, "Fyndets källreferens saknas eller är ogiltig.")

    def claim():
        now = datetime.now(UTC)
        try:
            with active_orders.pilot_session(target, write=True) as session:
                if form.get("retry") != "1":
                    monitoring.request_analysis(session, ident, actor.id, now)
                return monitoring.claim_analysis(session, ident, now)
        except NotFoundError as exc:
            raise HTTPException(404, str(exc)) from None
        except ConflictError as exc:
            raise HTTPException(409, str(exc)) from None
        except ServiceError:
            raise HTTPException(503, "Bevakningsjournalen kunde inte sparas.") from None

    work = await run_in_threadpool(claim)
    if work:
        background_tasks.add_task(_process, target, work)
    return RedirectResponse(f"{ROOT}#analys-{ident}", status_code=303, headers=HEADERS)
