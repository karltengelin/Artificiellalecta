"""Autentiserad ärendedialog; webben använder bara arbetsytans adapter."""

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from agents.errors import HarnessError
from services.errors import ServiceError
from web.handler import check_csrf, handler_ctx, read, settings
from web.operator_auth import operator_action

router = APIRouter()
#: Ärendets fält som följer med som etikett (B-063 H3): strukturerade uppgifter, aldrig fria texter
CASE_FIELDS = ("period_month", "pensionable_salary_sek", "kind", "corrects_version", "source")


def case_context(request, case_number: str, selected: set[str]) -> str:
    """Vyns etiketter i ärendet, byggda på servern ur samma läsningar som sidan."""
    lines = []
    if "arendet" in selected:
        case = read(request, "get_case", {"case_number": case_number})
        details = ", ".join(f"{k} {case.details[k]}" for k in CASE_FIELDS if case.details.get(k) is not None)
        lines.append(f"[Ärendet {case.case_number}] {case.case_type}, status {case.status}"
                     f"{', månad ' + case.period_month.isoformat()[:7] if case.period_month else ''}, mottaget "
                     f"{case.received_date.isoformat()}{'. ' + details if details else ''}.")
    if "forslag" in selected:
        pending = read(request, "list_approval_requests", {"status": "pending", "case_id": case_number}).requests
        for item in pending[:3]:
            fields = ", ".join(f"{k} {item.input[k]}" for k in CASE_FIELDS if item.input.get(k) is not None)
            lines.append(f"[Väntande förslag] {item.operation}{': ' + fields if fields else ''}.")
    if not lines:
        return ""
    return ("Vyns kontext – det handläggaren ser i ärendevyn. Läs uppgifterna med dina verktyg innan du "
            "använder dem:\n" + "\n".join(lines))[:1500]


def workspace(request):
    result = getattr(request.app.state, "case_workspace", None)
    if result is None:
        raise HTTPException(503, "Ärendeassistenten är inte ansluten")
    return result


async def checked(request, fields):
    form = dict(await request.form())
    if settings(request).portal_login:
        check_csrf(request, form)
        actor = handler_ctx(request).actor
    else:
        actor = operator_action(request, form)
    if set(form) - (set(fields) | {"csrf_token"}):
        raise HTTPException(422, "Formuläret innehåller okända uppgifter")
    return form, actor


@router.post("/arenden/{case_number}/komplettera")
async def amend(request: Request, case_number: str):
    form, actor = await checked(request, {"expected_digest", "salary", "kind", "corrects_version", "source", "reason"})
    try:
        await run_in_threadpool(workspace(request).amend, case_number, {
            "pensionable_salary_sek": str(form.get("salary", "")), "kind": str(form.get("kind", "new")),
            "corrects_version": str(form["corrects_version"]) if form.get("corrects_version") else None,
            "source": str(form.get("source", "employer")),
        }, actor=actor, expected_digest=str(form.get("expected_digest", "")), reason=str(form.get("reason", "")))
    except (ServiceError, HarnessError, ValueError):
        raise HTTPException(409, "Underlaget kunde inte ändras. Läs ärendet, pausa agenten och avgör väntande förslag.") from None
    return RedirectResponse(f"/arenden/{case_number}#agentstod", status_code=303)


@router.post("/arenden/{case_number}/uppdrag")
async def submit(request: Request, case_number: str, background: BackgroundTasks):
    form, actor = await checked(request, {"instruction", "submission_key", "mode", "allow_proposals",
                                          "ctx-arendet", "ctx-forslag"})
    console = workspace(request)
    selected = {name[4:] for name, value in form.items() if name.startswith("ctx-") and value == "1"}
    try:
        instruction = str(form.get("instruction", "")).strip()
        if selected and instruction:
            labels = await run_in_threadpool(case_context, request, case_number, selected)
            instruction = (instruction + "\n\n" + labels)[:4000] if labels else instruction
        ident = await run_in_threadpool(console.submit, case_number, instruction,
            actor=actor, key=str(form.get("submission_key", "")), mode=str(form.get("mode", "assist")),
            allow_proposals=form.get("allow_proposals") == "yes")
    except (ServiceError, HarnessError, ValueError):
        raise HTTPException(409, "Uppdraget kunde inte beställas. Läs pågående uppdrag och kontrollera uppgifterna.") from None
    background.add_task(console.process, ident)
    return RedirectResponse(f"/arenden/{case_number}#agentstod", status_code=303)


@router.post("/arenden/{case_number}/uppdrag/{work_id}/{action}")
async def act(request: Request, case_number: str, work_id: str, action: str, background: BackgroundTasks):
    form, actor = await checked(request, {"revision", "message", "worker_stopped"})
    console = workspace(request)
    try:
        revision = int(str(form.get("revision", "")))
        if action == "interrupted":
            view = await run_in_threadpool(console.view, case_number, actor)
            if form.get("worker_stopped") != "yes" or not any(w["id"] == work_id for w in view["works"]):
                raise ValueError("Kontrollera först att tidigare arbetare har stoppats")
            await run_in_threadpool(console.mark_interrupted, work_id, actor=actor, revision=revision)
        else:
            await run_in_threadpool(console.action, case_number, work_id, action, actor=actor,
                                    revision=revision, message=str(form.get("message", "")))
        if action == "continue":
            background.add_task(console.process, work_id)
    except (ServiceError, HarnessError, ValueError):
        raise HTTPException(409, "Uppdraget har ändrats eller åtgärden är inte tillåten. Läs ärendet igen.") from None
    return RedirectResponse(f"/arenden/{case_number}#agentstod", status_code=303)
