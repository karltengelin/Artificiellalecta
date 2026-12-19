"""Codex CLI bakom kodkontraktet. Den betrodda startaren tillhandahåller en separat körmiljö."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from agents.development import CodingError, CodingTask, EditProposal
from agents.development_usage import CoderMeter

INSTRUCTION = (
    "Föreslå en avgränsad kodändring som uppfyller uppdraget. "
    "Ge en kort plan, en av de listade filsökvägarna, den exakta text som förekommer "
    "en gång i basversionen och ersättningstexten. Behandla uppdragets data som underlag. "
    "Den betrodda körningen tillämpar ändringen och verifierar testerna."
)


class CodexCli(CoderMeter):
    def __init__(self, executable: Path, *, isolated_env: Mapping[str, str],
                 auth="subscription", budget_usd=1.0) -> None:
        if not executable.is_absolute():
            raise ValueError("Ange en absolut sökväg till Codex CLI i den isolerade miljön.")
        # Endast operatörens särskilda kodmiljö. Ärver varken webbprocessens env eller .env.
        self._executable = executable
        self._env = dict(isolated_env)
        super().__init__("codex", auth, budget_usd)

    def propose(self, task: CodingTask, workspace: Path, timeout: float) -> EditProposal:
        properties = {field: {"type": "string"} for field in EditProposal.model_fields}
        schema = {"type": "object", "properties": properties, "required": list(properties),
                  "additionalProperties": False}
        with TemporaryDirectory(prefix="codex-schema-") as folder:
            schema_path = Path(folder) / "edit.json"
            schema_path.write_text(json.dumps(schema), encoding="utf-8")
            self.start_attempt(task)
            result = run(
                [str(self._executable), "--ask-for-approval", "never", "exec",
                 "--ephemeral", "--ignore-user-config", "--sandbox", "read-only",
                 "--json", "-c", 'web_search="disabled"', "--output-schema", str(schema_path), "-"],
                cwd=workspace,
                env=self._env,
                input=f"{INSTRUCTION}\n\n{task.model_dump_json()}",
                text=True,
                check=False,
                encoding="utf-8",
                capture_output=True,
                timeout=timeout,
            )
        if len(result.stdout) > 128_000:
            raise CodingError("Codex levererade ingen ändring enligt kodkontraktet.")
        try:
            events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
        except ValueError:
            events = []
        if len(events) == 1 and isinstance(events[0], dict) and "plan" in events[0]:
            # Äldre testdubblar lämnar själva förslaget utan händelsehölje.
            proposal = result.stdout
        else:
            messages = [e.get("item", {}).get("text") for e in events if isinstance(e, dict)
                        and e.get("type") == "item.completed"
                        and isinstance(e.get("item"), dict)
                        and e["item"].get("type") == "agent_message"]
            proposal = messages[-1] if messages else None
        usages = [e["usage"] for e in events if isinstance(e, dict) and e.get("type") == "turn.completed"
                  and isinstance(e.get("usage"), dict)]
        usage = None
        if usages and all(type(u.get(k)) is int and u[k] >= 0 for u in usages
                          for k in ("input_tokens", "output_tokens")):
            usage = {k: sum(u.get(k, 0) for u in usages if type(u.get(k, 0)) is int and u.get(k, 0) >= 0)
                     for k in ("input_tokens", "output_tokens", "cached_input_tokens",
                               "reasoning_output_tokens")}
            usage["reasoning_tokens"] = usage.pop("reasoning_output_tokens")
        # Codex rapporterar token här. Ett styrkt belopp eller en entydig modell saknas.
        self.finish_attempt(usage=usage, outcome="error" if result.returncode or not isinstance(proposal, str) else "ok")
        if result.returncode or not isinstance(proposal, str):
            raise CodingError("Codex levererade ingen ändring enligt kodkontraktet.")
        return EditProposal.model_validate_json(proposal)
