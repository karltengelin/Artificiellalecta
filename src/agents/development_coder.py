"""Fabriken som väljer kodare och bygger dess isolerade miljö (B-060 §2–§4, B-065 D7).

`DEVELOPMENT_CODER` (`claude` eller `codex`) och `DEVELOPMENT_CODER_AUTH` (`subscription`
eller `api_key`) har inget standardvärde. Saknas ett av dem avbryts körningen, så att ingen
körning går på fel betalväg. Miljön styr betalvägen:

- `subscription`: barnprocessen får aldrig någon leverantörsnyckel. CLI:t använder en egen
  profilmapp för utvecklingskörningar utanför repot, där operatören har loggat in en gång.
  Körningen ska startas av operatören själv, inte av ett schemalagt eller obevakat jobb.
- `api_key`: `ANTHROPIC_API_KEY_UTVECKLING` respektive `OPENAI_API_KEY_UTVECKLING` läggs
  bara i barnprocessens miljö. Saknas nyckeln avbryts körningen utan att falla tillbaka
  på licensen.

Barnprocessen ärver bara en kort lista systemvariabler, aldrig `.env` eller webbens miljö.
"""

from __future__ import annotations

import math
import re
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from agents.development import Coder
from agents.development_claude import ClaudeCli
from agents.development_codex import CodexCli

CODERS = ("claude", "codex")
AUTHS = ("subscription", "api_key")
DEFAULT_BUDGET_USD = 1.0
MAX_BUDGET_USD = 10.0
# Bara det CLI:t behöver för att starta på Windows och hitta användarens profil.
SYSTEM_VARIABLES = ("SystemRoot", "WINDIR", "SystemDrive", "COMSPEC", "PATHEXT", "PATH", "TEMP", "TMP",
                    "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "HOME", "APPDATA", "LOCALAPPDATA", "LANG")
_SECRET = re.compile(r"API_KEY|TOKEN|SECRET|PASSWORD|AUTH|CREDENTIAL|DATABASE_URL", re.IGNORECASE)
_KEYS = {"claude": "ANTHROPIC_API_KEY", "codex": "OPENAI_API_KEY"}
_EXECUTABLES = {"claude": "DEVELOPMENT_CLAUDE_EXECUTABLE", "codex": "DEVELOPMENT_CODEX_EXECUTABLE"}
_PROFILES = {"claude": ("DEVELOPMENT_CLAUDE_CONFIG_DIR", "CLAUDE_CONFIG_DIR", "claude-utveckling"),
             "codex": ("DEVELOPMENT_CODEX_HOME", "CODEX_HOME", "codex-utveckling")}


class CoderConfigError(ValueError):
    """Valet av kodare eller dess miljö är ofullständigt. Ingenting har körts."""


@dataclass(frozen=True)
class CoderChoice:
    coder: Literal["claude", "codex"]
    auth: Literal["subscription", "api_key"]
    budget_usd: float = DEFAULT_BUDGET_USD

    @property
    def label(self) -> str:
        auth = "licens" if self.auth == "subscription" else "API-nyckel"
        return f"{self.coder.capitalize()} · {auth} · tak {self.budget_usd:.2f} USD per ärende"


def choice_from(environ: Mapping[str, str], *, coder: str | None = None, auth: str | None = None,
                budget_usd: float | None = None) -> CoderChoice:
    """Flaggor åsidosätter `.env` för en körning. Inget har ett tyst standardvärde utom taket."""
    coder = coder or environ.get("DEVELOPMENT_CODER", "").strip()
    auth = auth or environ.get("DEVELOPMENT_CODER_AUTH", "").strip()
    if coder not in CODERS:
        raise CoderConfigError("Ange kodare med --coder eller DEVELOPMENT_CODER: claude eller codex.")
    if auth not in AUTHS:
        raise CoderConfigError("Ange betalväg med --auth eller DEVELOPMENT_CODER_AUTH: subscription eller api_key.")
    if budget_usd is None:
        raw = environ.get("DEVELOPMENT_CASE_BUDGET_USD", "").strip()
        try:
            budget_usd = float(raw) if raw else DEFAULT_BUDGET_USD
        except ValueError:
            raise CoderConfigError("DEVELOPMENT_CASE_BUDGET_USD ska vara ett belopp i USD.") from None
    if not (math.isfinite(budget_usd) and 0 < budget_usd <= MAX_BUDGET_USD):
        raise CoderConfigError(f"Kostnadstaket per ärende ska vara över 0 och högst {MAX_BUDGET_USD:.0f} USD.")
    return CoderChoice(coder, auth, budget_usd)  # type: ignore[arg-type]


def profile_dir(choice: CoderChoice, environ: Mapping[str, str]) -> Path:
    setting, _, folder = _PROFILES[choice.coder]
    configured = environ.get(setting, "").strip()
    return Path(configured) if configured else Path.home() / ".artificiellalecta" / folder


def login_command(choice: CoderChoice, environ: Mapping[str, str]) -> str:
    _, variable, _ = _PROFILES[choice.coder]
    login = "claude auth login" if choice.coder == "claude" else "codex login"
    return f'$env:{variable}="{profile_dir(choice, environ)}"; {login}'


def isolated_env(choice: CoderChoice, environ: Mapping[str, str]) -> dict[str, str]:
    env = {name: environ[name] for name in SYSTEM_VARIABLES if environ.get(name)}
    _, variable, _ = _PROFILES[choice.coder]
    profile = profile_dir(choice, environ)
    if not profile.is_absolute():
        raise CoderConfigError("Profilmappen för utvecklingskörningar ska vara en absolut sökväg.")
    env[variable] = str(profile)
    if choice.auth == "api_key":
        source = f"{_KEYS[choice.coder]}_UTVECKLING"
        key = environ.get(source, "").strip()
        if not key:
            raise CoderConfigError(f"{source} saknas i .env. Körningen faller aldrig tillbaka på licensen.")
        env[_KEYS[choice.coder]] = key
        if choice.coder == "codex":
            env["CODEX_API_KEY"] = key
    elif not profile.is_dir():
        raise CoderConfigError(
            f"Profilmappen {profile} saknas. Logga in en gång för utvecklingskörningar: "
            f"{login_command(choice, environ)}")
    leaked = sorted(name for name in env if _SECRET.search(name)
                    and not (choice.auth == "api_key" and name in (_KEYS[choice.coder], "CODEX_API_KEY")))
    if leaked:
        raise CoderConfigError(f"Kodarens miljö får inte innehålla {', '.join(leaked)}.")
    return env


def executable(choice: CoderChoice, environ: Mapping[str, str]) -> Path:
    configured = environ.get(_EXECUTABLES[choice.coder], "").strip()
    found = configured or shutil.which(choice.coder, path=environ.get("PATH")) or ""
    path = Path(found)
    if not found or not path.is_absolute() or not path.is_file():
        raise CoderConfigError(
            f"Hittar inte {choice.coder} CLI. Ange absolut sökväg i {_EXECUTABLES[choice.coder]}.")
    return path


def build_coder(choice: CoderChoice, environ: Mapping[str, str], *, started_by_operator: bool) -> Coder:
    """Bygger kodaren för en körning. Licensläget kräver att operatören själv startar den."""
    if choice.auth == "subscription" and not started_by_operator:
        raise CoderConfigError("Licensläget kräver att operatören själv startar körningen. Använd api_key.")
    env = isolated_env(choice, environ)
    program = executable(choice, environ)
    if choice.coder == "claude":
        model = environ.get("DEVELOPMENT_CLAUDE_MODEL", "").strip() or None
        return ClaudeCli(program, isolated_env=env, auth=choice.auth, budget_usd=choice.budget_usd, model=model)
    return CodexCli(program, isolated_env=env, auth=choice.auth, budget_usd=choice.budget_usd)
