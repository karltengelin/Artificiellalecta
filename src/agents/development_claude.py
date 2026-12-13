"""Claude Code CLI bakom kodkontraktet (B-060). Den betrodda fabriken tillhandahåller körmiljön.

Anropet är icke-interaktivt (`claude -p`) med JSON-kuvert och schema för utdata. Kodaren får
uppgiftens källfiler i `CodingTask.files` och körs därför utan några verktyg alls: ingen
filläsning, inget skal, inga MCP-servrar och ingen sessionslagring. Flaggorna är kontrollerade
mot `claude --help` för version 2.1.81. Kuvertets fält verifieras med den korta körningen
som kräver operatörens OK (D7).

Kostnadstaket (D7) gäller per ärende: adaptern skapas för en körning och för varje anrop
vidare det som återstår av taket till CLI:ts `--max-budget-usd`. När taket är nått
stoppas körningen innan ett nytt anrop startas.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from pathlib import Path
from subprocess import run
from typing import Any, Literal

from agents.development import CoderUsage, CodingError, CodingTask, EditProposal
from agents.development_codex import INSTRUCTION

MAX_OUTPUT = 128_000
NO_MCP = json.dumps({"mcpServers": {}})


def edit_schema() -> str:
    properties = {field: {"type": "string"} for field in EditProposal.model_fields}
    return json.dumps({"type": "object", "properties": properties, "required": list(properties),
                       "additionalProperties": False})


class ClaudeCli:
    def __init__(self, executable: Path, *, isolated_env: Mapping[str, str],
                 auth: Literal["subscription", "api_key"], budget_usd: float, model: str | None = None) -> None:
        if not executable.is_absolute():
            raise ValueError("Ange en absolut sökväg till Claude CLI i den isolerade miljön.")
        if not (math.isfinite(budget_usd) and budget_usd > 0):
            raise ValueError("Kostnadstaket per ärende ska vara ett positivt belopp i USD.")
        # Endast fabrikens särskilda kodmiljö. Ärver varken webbprocessens env eller .env.
        self._executable = executable
        self._env = dict(isolated_env)
        self._auth = auth
        self._model = model
        self.usage = CoderUsage(provider="claude", auth=auth, budget_usd=budget_usd,
                                estimated=auth == "subscription")

    def command(self, remaining_usd: float) -> list[str]:
        args = [str(self._executable), "-p", "--output-format", "json", "--json-schema", edit_schema(),
                "--tools", "", "--no-session-persistence", "--strict-mcp-config", "--mcp-config", NO_MCP,
                "--setting-sources", "project", "--max-budget-usd", f"{remaining_usd:.4f}"]
        if self._auth == "api_key":
            # Minimalläge: bara ANTHROPIC_API_KEY, aldrig inloggning eller nyckelring.
            args.insert(1, "--bare")
        if self._model:
            args += ["--model", self._model]
        return args

    def propose(self, task: CodingTask, workspace: Path, timeout: float) -> EditProposal:
        remaining = self.usage.budget_usd - self.usage.cost_usd
        if remaining <= 0:
            raise CodingError("Kostnadstaket för ärendet är nått.")
        result = run(
            self.command(remaining),
            check=False,
            cwd=workspace,
            env=self._env,
            input=f"{INSTRUCTION}\n\n{task.model_dump_json()}",
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=timeout,
        )
        envelope = self._envelope(result.stdout)
        if envelope is not None:
            self._record(envelope)
        if result.returncode or envelope is None or envelope.get("is_error") is not False:
            raise CodingError("Claude levererade ingen ändring enligt kodkontraktet.")
        proposal = envelope.get("structured_output")
        if isinstance(proposal, dict):
            return EditProposal.model_validate(proposal)
        if isinstance(envelope.get("result"), str):
            return EditProposal.model_validate_json(envelope["result"])
        raise CodingError("Claude levererade ingen ändring enligt kodkontraktet.")

    @staticmethod
    def _envelope(stdout: str) -> dict[str, Any] | None:
        if len(stdout) > MAX_OUTPUT:
            return None
        try:
            envelope = json.loads(stdout)
        except ValueError:
            return None
        return envelope if isinstance(envelope, dict) else None

    def _record(self, envelope: Mapping[str, Any]) -> None:
        cost = envelope.get("total_cost_usd")
        if isinstance(cost, bool) or not isinstance(cost, int | float) or not math.isfinite(cost) or cost < 0:
            # Utan kostnadsuppgift kan taket inte hållas: räkna anropet som att det tog resten.
            cost = self.usage.budget_usd - self.usage.cost_usd
        models = envelope.get("modelUsage")
        names = sorted(name for name in models if isinstance(name, str))[:4] if isinstance(models, dict) else []
        model = ", ".join(names) or self.usage.model
        self.usage = self.usage.model_copy(update={
            "calls": self.usage.calls + 1, "cost_usd": round(self.usage.cost_usd + float(cost), 6), "model": model,
        })
