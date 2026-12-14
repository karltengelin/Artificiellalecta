"""Kör ett fiktivt ändringsärende med vald kodare och lokala testdubblar för GitHub och införande.

Kodaren väljs med --coder och --auth eller DEVELOPMENT_CODER och DEVELOPMENT_CODER_AUTH i .env
(B-060). Inget har standardvärde. Kostnadstaket per ärende (D7) anges med --budget-usd eller
DEVELOPMENT_CASE_BUDGET_USD, annars 1 USD. Underlaget är det fiktiva offertfelet.

Med --db svc_test registreras ärendet i förhandsmiljöns kopia av Lakebase (B-065 AP9) i stället för i
demofilen. Miljön förseglas då som i start_preview.py: driftens adresser spärras och nycklarna byts mot
förhandsmiljöns. Lakebase skrivs aldrig. Merge och införande finns bara i demo.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from dotenv import load_dotenv

from agents.development import CodingResult, TestEvidence, run_development_case  # noqa: E402
from agents.development_coder import CoderConfigError, build_coder, choice_from
from services.change_releases import ChangeReleases  # noqa: E402
from services.change_requests import (  # noqa: E402
    DEVELOPER,
    ChangeQueueRun,
    ChangeRequestDraft,
    ChangeRequests,
    has_change_tables,
)
from services.contract import Actor  # noqa: E402
from services.db import session_factory_for  # noqa: E402
from services.development_demo import Candidate, DemoDelivery, Evidence, OutcomeUnknown  # noqa: E402
from services.errors import ConflictError  # noqa: E402
from web.config import WebConfigError, WebSettings  # noqa: E402
from web.database import demo_engine, svc_test_engine  # noqa: E402

FILE = "quote.sql"
SOURCE = "SELECT :price + :discount;\n"
DRAFT = ChangeRequestDraft(
    kind="defect", title="U3-demo · fel i fiktiv prisberäkning", affected_system="Fiktiv offert",
    need="Beräkna priset efter avdrag för rabatt i den fiktiva offerten.",
    acceptance="1000 − 200 ska ge 800. Utan rabatt ska priset vara oförändrat.",
)


def verify_quote(workspace: Path) -> TestEvidence:
    """Kör bara en ren SELECT över fiktiva tal i en egen minnesdatabas."""
    source = (workspace / FILE).read_text(encoding="utf-8")
    with closing(sqlite3.connect(":memory:")) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 16_000)
        db.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action == sqlite3.SQLITE_SELECT else sqlite3.SQLITE_DENY)
        db.set_progress_handler(lambda: 1, 1000)
        mismatches = []
        try:
            for price, discount, expected in ((1000, 200, 800), (1700, 0, 1700)):
                rows = db.execute(source, {"price": price, "discount": discount}).fetchall()
                if rows != [(expected,)]:
                    mismatches.append(f"Pris {price}, rabatt {discount}: väntade {expected}, fick {rows!r}.")
        except sqlite3.Error:
            return TestEvidence(passed=False, summary="Källfilen gav ingen tillåten SELECT-beräkning.")
    return TestEvidence(passed=not mismatches, summary=" ".join(mismatches) or "2 av 2 kontrollfall godkända.")


def stage_candidate(delivery: DemoDelivery, result: CodingResult) -> None:
    """Betrodd demokod lämnar den faktiskt testade committen till GitHub-dubbeln."""
    refs = result.review()
    attempt = result.attempts[-1]
    delivery.stage(Candidate(
        pull_request=result.case_id, base=result.base_commit, head=result.head_commit,
        diff=attempt.diff, references=refs,
        checks=(Evidence(name="kodprov", reference=refs.test_ref, passed=attempt.tests.passed,
                         summary=attempt.tests.summary),),
    ))


def request_merge(store: ChangeRequests, delivery: DemoDelivery, operator: Actor, case_id: UUID) -> None:
    item = store.get(operator, case_id)
    if item is None or item.agent_run_id is None:
        raise ConflictError("Ärendet saknar en aktiv utvecklarkörning inom operatörens mandat.")
    releases = ChangeReleases(store, delivery)
    view = releases.read(operator, case_id)
    if view.approval is None:
        raise ConflictError("Granska och godkänn kodversionen på ärendet först.")
    scope = ChangeQueueRun(actor=DEVELOPER, run_id=item.agent_run_id, requested_by=operator.id,
                           allowed_requests={case_id})
    releases.advance("merge", scope, case_id, view.approval.id)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operator-id", default="karl", help="Det lokala operatörskontot som ska se ärendet.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare-release", action="store_true", help="Lämna testad kod till den lokala GitHub-dubbeln.")
    mode.add_argument("--request-merge", type=UUID, metavar="ÄRENDE-ID",
                      help="Låt ärendets utvecklaragent begära merge av den godkända demoversionen.")
    parser.add_argument("--coder", choices=["claude", "codex"], help="Åsidosätter DEVELOPMENT_CODER.")
    parser.add_argument("--auth", choices=["subscription", "api_key"], help="Åsidosätter DEVELOPMENT_CODER_AUTH.")
    parser.add_argument("--budget-usd", type=float, help="Kostnadstak för ärendet i USD (D7).")
    parser.add_argument("--db", choices=["demo", "svc_test"], default="demo",
                        help="Demofilen (standard) eller förhandsmiljöns kopia av Lakebase.")
    args = parser.parse_args()
    if args.db == "svc_test" and (args.prepare_release or args.request_merge):
        parser.error("Merge och införande finns bara i demo. I förhandsmiljön mergas kandidaten med git.")
    load_dotenv()
    if args.db == "svc_test":
        from utils.preview_environment import PreviewError, seal_environment

        try:
            seal_environment(os.environ)
        except PreviewError as exc:
            parser.error(str(exc))
    coder = None
    if not args.request_merge:
        try:
            choice = choice_from(os.environ, coder=args.coder, auth=args.auth, budget_usd=args.budget_usd)
            # Skriptet startas av operatören själv. Ett schemalagt jobb ska bygga kodaren med api_key.
            coder = build_coder(choice, os.environ, started_by_operator=True)
        except CoderConfigError as exc:
            parser.error(str(exc))
        print(f"Kodare: {choice.label}")
    settings = WebSettings(operator_id=args.operator_id)
    try:
        engine = demo_engine(settings.demo_path) if args.db == "demo" else svc_test_engine()
    except WebConfigError as exc:
        parser.error(str(exc))
    try:
        if not has_change_tables(session_factory_for(engine)):
            print("Förhandsmiljöns kopia saknar ändringsärendenas tabeller. Kör "
                  "scripts/migrations/migrate_change_requests.py --forhandsmiljo --apply.", file=sys.stderr)
            return 1
        store = ChangeRequests(session_factory_for(engine))
        operator = Actor.human(settings.operator_id)
        delivery = DemoDelivery(settings.demo_path)
        if args.request_merge:
            try:
                request_merge(store, delivery, operator, args.request_merge)
            except (ConflictError, OutcomeUnknown) as exc:
                print(exc, file=sys.stderr)
                return 1
            print(f"Mergat i demo · /central/utveckling/{args.request_merge}")
            return 0
        case_id = uuid4()
        store.create(operator, case_id, DRAFT)
        scope = ChangeQueueRun(actor=DEVELOPER, run_id=uuid4(), requested_by=settings.operator_id,
                               allowed_requests={case_id})
        (queued,) = store.list_new(scope)
        result = run_development_case(store, scope, queued.id, coder=coder,
                                      files={FILE: SOURCE}, verify=verify_quote)
        item = store.get(operator, case_id)
        if args.prepare_release and item.status == "waiting_review":
            stage_candidate(delivery, result)
        print(f"Ändringsärende /central/utveckling/{case_id}")
        print(f"Körning {scope.run_id} · {result.outcome} · {item.status}")
        if result.coder is not None:
            usage = result.coder
            kind = "beräknad" if usage.estimated else "debiterad"
            print(f"Modell {usage.model or 'okänd'} · {usage.calls} anrop · {kind} kostnad "
                  f"{usage.cost_usd:.4f} av {usage.budget_usd:.2f} USD")
        return int(item.status != "waiting_review")
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
