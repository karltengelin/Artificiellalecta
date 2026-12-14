"""Startar förhandsmiljön (B-065 AP9): bolagets webb ur en worktree mot kopian av Lakebase i `svc_test`.

Förhandsmiljön körs alltid i en worktree, aldrig i huvudkatalogen (drift). Utan `--worktree` startas koden i den
checkout som skriptet ligger i. Webben får port 8766, en miljönotis med kopians ursprung och koden som körs, och en
förseglad miljö: driftens databasadresser spärras och AI- och GitHub-nycklarna byts mot förhandsmiljöns egna
(`FORHANDSMILJO_<namn>` i `.env`, se `.env.example`). Inga jobb eller scheman startas – bara webben.

Skriptet ansluter bara till `svc_test`, för att kontrollera att kopian finns. Servern körs i förgrunden; Ctrl+C
stoppar den.

    python -X utf8 scripts/preview/start_preview.py
    python -X utf8 scripts/preview/start_preview.py --worktree C:/Claude/Artificiellalecta/.claude/worktrees/<namn>
    python -X utf8 scripts/preview/start_preview.py --kontroll     # visa vad som skulle startas
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))


def python_for(worktree: Path) -> Path:
    """Worktreens .venv, annars huvudkatalogens (worktrees delar den), annars den här Pythontolken."""
    from utils.preview_environment import main_checkout

    for root in (worktree, main_checkout(worktree)):
        candidate = root / ".venv" / "Scripts" / "python.exe"
        if candidate.is_file():
            return candidate
    return Path(sys.executable)


def command_for(worktree: Path, port: int) -> list[str]:
    return [str(python_for(worktree)), "-X", "utf8", str(worktree / "scripts" / "web" / "start_ui.py"),
            "--db", "svc_test", "--port", str(port)]


def check_worktree(worktree: Path) -> None:
    from utils.preview_environment import PreviewError, is_main_checkout

    if not (worktree / "scripts" / "web" / "start_ui.py").is_file():
        raise PreviewError(f"{worktree} är ingen checkout av bolagets repo")
    if is_main_checkout(worktree):
        raise PreviewError("Förhandsmiljön körs i en worktree, inte i huvudkatalogen – ange --worktree")
    if not (worktree / "src" / "utils" / "preview_environment.py").is_file():
        raise PreviewError(f"{worktree} saknar förhandsmiljöns stöd (AP9) – ta in main i worktreen först")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--worktree", type=Path, help="Worktreen vars kod ska provas (standard: skriptets checkout)")
    parser.add_argument("--port", type=int, help="Port (standard 8766)")
    parser.add_argument("--kontroll", action="store_true", help="Kontrollera och visa vad som skulle startas")
    args = parser.parse_args()

    from dotenv import load_dotenv

    from utils.preview_environment import (
        PORT,
        PreviewError,
        code_info,
        notice_for,
        port_in_use,
        seal_environment,
    )

    worktree = (args.worktree or REPO_ROOT).resolve()
    port = args.port or PORT
    try:
        check_worktree(worktree)
        load_dotenv()  # .env i huvudkatalogen hittas uppåt från worktreen
        env = dict(os.environ)
        changes = seal_environment(env)
        notice = notice_for(env["SERVICES_TEST_POSTGRES_URL"], worktree)
    except PreviewError as exc:
        print(f"STOPP: {exc}", file=sys.stderr)
        return 2
    code = code_info(worktree)
    print(f"Förhandsmiljön: http://127.0.0.1:{port}")
    print(f"  Kopia:  {notice.copy_label}, återställd {notice.restored_label}, "
          f"{notice.copy.tables} tabeller och {notice.copy.rows} rader")
    print(f"  Kod:    {notice.code_label} i {code.checkout}")
    print("  Miljön: " + (", ".join(f"{name} {what}" for name, what in sorted(changes.items())) or "redan förseglad"))
    from models.change_request import CHANGE_TABLES
    from utils.preview_environment import missing_tables

    missing = missing_tables(env["SERVICES_TEST_POSTGRES_URL"], tuple(t.name for t in CHANGE_TABLES))
    print("  Utveckling: " + (f"{', '.join(missing)} saknas – utvecklingsytan visas inte. Kör "
                              "scripts/migrations/migrate_change_requests.py --forhandsmiljo --apply"
                              if missing else "ändringsärendenas tabeller finns"))
    if args.kontroll:
        print("  Kommando: " + " ".join(command_for(worktree, port)))
        return 0
    if port_in_use(port):
        print(f"STOPP: port {port} används redan – stäng den servern först", file=sys.stderr)
        return 2
    try:
        return subprocess.run(command_for(worktree, port), cwd=worktree, env=env, check=False).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
