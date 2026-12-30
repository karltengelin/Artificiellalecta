"""Kör dagens leverans, standardflödet enbart som torrkörning och ärendearbetaren.

Avsedd för en gemensam schemalagd uppgift enligt B-064. Arbetaren körs även om
standardflödet stoppas. Leveransen skriver filer och arbetaren kan skriva ärenden.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class SequenceBusy(RuntimeError):
    """En annan sekvens håller låset."""


@contextmanager
def sequence_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SequenceBusy from None
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def run_child(command: list[str]) -> tuple[int, str]:
    # Rå stdout/stderr får aldrig hamna i driftloggen.
    env = {**os.environ, "PYTHONUTF8": "1"}
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=1800, env=env, check=False)
        return result.returncode, result.stdout
    except subprocess.TimeoutExpired:
        return 124, ""
    except OSError:
        return 127, ""


def safe_result(stage: str, code: int, output: str) -> dict:
    """Ta bara med fasta statusvärden och strikt validerade tal och identifierare."""
    result = {"exit_code": code, "status": "fel" if code else "ok"}
    if code:
        result["error_step"] = "okänt steg"
        if stage == "arbetare" and code == 1:
            lines = set(output.splitlines())
            messages = {
                "Ärendearbetaren stoppades vid köbearbetning. Kontrollera schema och uppdragsstatus.": "köbearbetning",
                "Ärendearbetaren stoppades vid uppföljning. Kontrollera schema och uppdragsstatus.": "uppföljning",
            }
            for message, label in messages.items():
                if message in lines:
                    result["error_step"] = label
                    break
        return result
    if "Standardflödet är pausat" in output:
        result["status"] = "pausat"
        return result
    if stage == "leverans":
        match = re.search(r"Motpartskalendern (\d{4}-\d{2}-\d{2}): levererat lönefiler (\d+), bankfiler (\d+)\.", output)
        if match:
            result.update(day=match[1], salary_files=int(match[2]), bank_files=int(match[3]))
        else:
            result["status"] = "okänt"
    elif stage == "torrkörning":
        match = re.search(r"Standardflöde (SF-\d{8}-\d{6}) \(torrkörning, "
                          r"(standard-flow-v\d+@[0-9a-f]{12}), affärsdag (\d{4}-\d{2}-\d{2})\):", output)
        if match:
            result.update(run_id=match[1], policy=match[2], day=match[3])
            for label, key in (
                ("lönefiler mottagna", "salary_files"), ("avvisade filer", "rejected_files"),
                ("automatiskt godkända", "approved_files"), ("väntar på handläggare", "waiting"),
                ("konflikter", "conflicts"), ("fakturor", "invoices"), ("bankhändelser", "bank_events"),
                ("påminnelser nya", "new_reminders"), ("eskalerade", "escalated"), ("stängda", "closed"),
            ):
                value = re.search(re.escape(label) + r" (\d{1,9})(?:,| |\.)", output)
                if value:
                    result[key] = int(value[1])
            month = re.search(r"månadsstängning (\d{4}-\d{2} (?:pågår|blockerad|redo))", output)
            if month:
                result["month_close"] = month[1]
        else:
            result["status"] = "okänt"
    elif stage == "arbetare":
        match = re.search(r"Behandlade köposter: (\d+)\.", output)
        if match:
            result["queue_items"] = int(match[1])
        else:
            result["status"] = "okänt"
    return result


def run_sequence(root: Path, database: str, execute=run_child) -> int:
    if database not in ("demo", "svc_test", "lakebase"):
        raise ValueError("Ogiltig databas")
    commands = [
        ("leverans", "scripts/simulation/deliver_counterparty_files.py", []),
        ("torrkörning", "scripts/operations/run_standard_flow.py", ["--once", "--dry-run"]),
        ("arbetare", "scripts/agents/run_case_worker.py", ["--once"]),
    ]
    with sequence_lock(root / "drift" / "sf10-sequence.lock"):
        run_dir = root / "logs" / "sf10" / uuid.uuid4().hex
        run_dir.mkdir(parents=True)
        failed = False
        delivery_failed = False
        for stage, script, flags in commands:
            started = datetime.now().astimezone().isoformat(timespec="seconds")
            if stage == "torrkörning" and delivery_failed:
                result = {"status": "överhoppad", "exit_code": None}
            else:
                command = [sys.executable, str(root / script), "--db", database, *flags]
                code, output = execute(command)
                result = safe_result(stage, code, output)
            if result["status"] not in ("ok", "pausat"):
                failed = True
                if stage == "leverans":
                    delivery_failed = True
            record = {"stage": stage, "started": started,
                      "finished": datetime.now().astimezone().isoformat(timespec="seconds"), **result}
            (run_dir / f"{stage}.json").write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
        return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, choices=("demo", "svc_test", "lakebase"))
    args = parser.parse_args()
    try:
        code = run_sequence(ROOT, args.db)
    except SequenceBusy:
        print("Sekvensen körs redan. Inget nytt varv startades.", flush=True)
        return 75
    except Exception:  # noqa: BLE001 – råa fel kan innehålla skyddade uppgifter
        print("Sekvensen stoppades. Kontrollera lokalt driftläge.", flush=True)
        return 1
    print(f"Sekvens avslutad med kod {code}. Se separata stegloggar.", flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
