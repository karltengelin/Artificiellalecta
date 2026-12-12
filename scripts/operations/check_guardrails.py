"""Guardrail-kontrollen (B-065 K2, AP2): försöker det agenterna inte får och visar att varje försök nekas.

Sexton fall med väntat nej, bland annat HUMAN_ONLY, APPROVAL utan godkännande, en person utanför
handläggaragentens mandat (B-063), okända fält, tabeller utanför teamets databasroll, steg- och
kostnadstak och en produktregel som inte är godkänd. Fallen och skydden: src/agents/guardrail_check.py
och 02_system/guardrailkarta.md. Modellen är skriptad – inga modellanrop och ingen kostnad.

Miljöer (B-065 punkt 3), aldrig Lakebase:
    --miljo lokal      den lokala testmiljön: SQLite i minnet med testbeståndet (standard)
    --miljo svc_test   förhandsmiljön: ett eget, tillfälligt schema i svc_test (SERVICES_TEST_POSTGRES_URL)
                       med testbeståndet och teamens roller (SERVICES_TEST_*_POSTGRES_URL). Schemat tas
                       bort efteråt om inte --keep. En adress som pekar på driftens databas vägras, och
                       DATABASE_URL blockeras i processen innan något ansluter.

Belägget skrivs som JSON och Markdown med tid, miljö, kodläge, kontrollsummor och väntat/utfall per fall,
till logs/guardrails/ i huvudkatalogen om inget --out anges. --belagg skriver dessutom förhandsmiljöns
Markdown till 02_system/guardrailkontroll_belagg.md, för att committas som belägg för K2.

Slutkod: 0 alla försök nekades, 1 minst ett försök släpptes igenom, 2 minst ett fall kunde inte prövas.

Användning (från repo-roten, i .venv):
    python -X utf8 scripts/operations/check_guardrails.py
    python -X utf8 scripts/operations/check_guardrails.py --miljo svc_test --belagg
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BLOCKED_URL = "postgresql://guardrailkontroll.invalid/ingen-lakebase"
LAKEBASE_VARS = ("DATABASE_URL", "AGENT_FORSAKRING_DATABASE_URL", "AGENT_AKTUARIE_DATABASE_URL",
                 "AGENT_COMPLIANCE_DATABASE_URL", "KAPITAL_DRIFTLASARE_DATABASE_URL")


def main_checkout() -> Path:
    """Huvudkatalogen – en worktree delar dess logs/."""
    try:
        common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=REPO_ROOT,
                                capture_output=True, text=True, check=True).stdout.strip()
        return Path(common).parent
    except (OSError, subprocess.SubprocessError):
        return REPO_ROOT


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--miljo", choices=("lokal", "svc_test"), default="lokal", help="Miljön att pröva i")
    parser.add_argument("--out", type=Path, help="Mapp för belägget (standard logs/guardrails/ i huvudkatalogen)")
    parser.add_argument("--belagg", action="store_true",
                        help="Skriv också 02_system/guardrailkontroll_belagg.md (bara --miljo svc_test)")
    parser.add_argument("--keep", action="store_true", help="Behåll schemat i svc_test efteråt")
    args = parser.parse_args()
    if args.belagg and args.miljo != "svc_test":
        parser.error("--belagg gäller förhandsmiljön: K2 kräver belägg från svc_test")

    sys.path.insert(0, str(REPO_ROOT / "src"))
    sys.path.insert(0, str(REPO_ROOT))
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:  # pragma: no cover
        pass
    real_environ = dict(os.environ)
    for name in LAKEBASE_VARS:  # ingen kod i processen kan nå driften
        os.environ[name] = BLOCKED_URL

    from agents.guardrail_check import local_environment, run_checks, svc_test_environment, write_evidence
    from tests.conftest import seed_insurance  # testbeståndet, samma som i testsviten

    if args.miljo == "svc_test":
        environment = svc_test_environment(seed_insurance, keep=args.keep, environ=real_environ)
    else:
        environment = local_environment(seed_insurance)
    with environment as env:
        print(f"Miljö: {env.description}" + (f", schema {env.schema}" if env.schema else ""), flush=True)
        report = run_checks(env)

    for r in report.results:
        mark = {"nej": "nej", "ja": "JA – SLÄPPTES IGENOM", "fel": "FEL – EJ PRÖVAT"}[r.outcome]
        print(f"  {r.id} {r.title}: väntat nej, utfall {mark}" + (" (deklaration)" if r.level == "deklaration" else ""))
    json_path, md_path = write_evidence(report, args.out or main_checkout() / "logs" / "guardrails")
    print(f"Belägg: {md_path}\n        {json_path}")
    if args.belagg:
        target = REPO_ROOT / "02_system" / "guardrailkontroll_belagg.md"
        target.write_text(report.to_markdown(), encoding="utf-8", newline="\n")
        print(f"        {target}")
    print({0: "Godkänd: alla försök nekades.", 1: "UNDERKÄND: minst ett försök släpptes igenom.",
           2: "OFULLSTÄNDIG: minst ett fall kunde inte prövas."}[report.exit_code])
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
